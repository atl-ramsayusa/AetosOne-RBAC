"""Aetos One RBAC for AetosOne."""

import asyncio
import logging
from pathlib import Path
from typing import Any

import aiohttp
from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import DOMAIN as HA_DOMAIN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    entity_registry as er,
)
from homeassistant.helpers import (
    floor_registry as fr,
)
from homeassistant.helpers import (
    issue_registry as ir,
)
from homeassistant.helpers import (
    label_registry as lr,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import control, discovery, http_config, websocket_api
from .catalog import Catalog
from .const import (
    CONF_BIND_ADDRESS,
    CONF_MANAGE_HTTP,
    CONF_PROXY_PORT,
    CONF_RESTORE_ON_REMOVAL,
    CONF_UPSTREAM_HOST,
    CONF_UPSTREAM_PORT,
    DATA_FORCE_RESTORE,
    DATA_PREVIOUS_HTTP,
    DATA_RBAC,
    DATA_STATIC_PATH_REGISTERED,
    DEFAULT_BIND_ADDRESS,
    DEFAULT_PROXY_PORT,
    DEFAULT_RESTORE_ON_REMOVAL,
    DEFAULT_UPSTREAM_HOST,
    DEFAULT_UPSTREAM_PORT,
    DOMAIN,
    PAGE_URL,
    PANEL_URL_PATH,
    STATIC_URL_PATH,
)
from .dashboards import DashboardEntities
from .decide import Decider
from .denylog import DenyLog
from .filters import REGISTRY
from .mobile_webhooks import async_guard as async_guard_webhooks
from .models import RbacData
from .policy import Evaluator
from .proxy import RbacProxy
from .record import Recorder
from .remote_ui import async_watch as async_watch_remote_ui
from .store import RbacStore
from .util import async_upstream_is_loopback_only

_LOGGER = logging.getLogger(__name__)

# A role naming an area or a label desugars to concrete entity ids when it is
# compiled, so anything that changes those relationships invalidates it.
# Spelled out rather than imported: the constant lives in
# `homeassistant.const` on current builds and in
# `homeassistant.components.homeassistant.const` on 2026.8, while the
# service itself has been called this throughout.
SERVICE_RESTART = "restart"

# How often to ask whether AetosOne has begun serving while it starts.
SERVING_POLL_SECONDS = 1

ISSUE_MOVE_UNDONE = "move_undone"

REGISTRY_EVENTS = (
    er.EVENT_ENTITY_REGISTRY_UPDATED,
    dr.EVENT_DEVICE_REGISTRY_UPDATED,
    ar.EVENT_AREA_REGISTRY_UPDATED,
    lr.EVENT_LABEL_REGISTRY_UPDATED,
    fr.EVENT_FLOOR_REGISTRY_UPDATED,
)


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the page, also while roles are off.

    AetosOne Core ships this integration and sets it up on every start, so that
    a new system has the RBAC tab without adding anything.
    """
    control.async_register(hass)
    await _async_serve_page(hass)
    if hass.config.recovery_mode:
        await _async_serve_in_recovery_mode(hass)
    return True


async def _async_serve_in_recovery_mode(hass: HomeAssistant) -> None:
    """Keep AetosOne reachable when it starts in recovery mode.

    Recovery mode sets up no config entries, but does keep the network settings.
    AetosOne would answer on its own machine only, with nothing in front of it,
    exactly when somebody needs the page to repair it. So the proxy is started
    here, with the same roles.
    """
    for entry in hass.config_entries.async_entries(DOMAIN):
        config = {**entry.data, **entry.options}
        upstream_port = config.get(CONF_UPSTREAM_PORT, DEFAULT_UPSTREAM_PORT)
        # Never from here into a restart: only when the move has been made.
        if entry.disabled_by is not None or not http_config.is_aligned(
            hass, upstream_port
        ):
            continue
        try:
            await async_setup_entry(hass, entry)
        except HomeAssistantError:
            _LOGGER.exception("Could not serve AetosOne in recovery mode")


@callback
def _take_new_name(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Give an entry made under the old name the new one.

    The title is stored with the entry, so a new one does not reach it by
    itself. One the owner chose is left alone.
    """
    if entry.title == "AetosOne RBAC":
        hass.config_entries.async_update_entry(entry, title="Aetos One RBAC")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Set up the RBAC proxy and its admin panel."""
    _take_new_name(hass, entry)

    # The options flow writes to `options`; reading only `data` meant a changed
    # port was accepted, redisplayed, and silently ignored.
    config = {**entry.data, **entry.options}

    _refuse_tls(hass)

    store = RbacStore(hass)
    await store.async_load()

    catalog = Catalog(hass)
    catalog.rebuild()

    dashboard_entities = DashboardEntities(hass)
    evaluator = Evaluator(hass, store, dashboard_entities.entities_for)
    denylog = DenyLog(hass)
    recorder = Recorder()
    decider = Decider(hass, catalog, REGISTRY, recorder)

    data = RbacData(
        store=store,
        catalog=catalog,
        evaluator=evaluator,
        decider=decider,
        denylog=denylog,
        recorder=recorder,
    )
    hass.data[DATA_RBAC] = data

    store.async_add_listener(evaluator.invalidate)
    for event_type in REGISTRY_EVENTS:
        data.unsubscribes.append(
            hass.bus.async_listen(event_type, evaluator.invalidate)
        )
    # Integrations register websocket commands lazily as they are set up.
    data.unsubscribes.append(hass.bus.async_listen("component_loaded", catalog.rebuild))
    # `component_loaded` fires as a component is imported, which is before some
    # of them register their HTTP views -- the `ios` component that `mobile_app`
    # pulls in registers `/api/ios/config` late enough that the rebuild above
    # can miss it. A route the catalogue never captured falls through to the
    # admin default, and a non-admin's companion app, which fetches that path
    # on every launch, is refused it and hangs after login. Rebuilding once
    # more when AetosOne has finished starting captures whatever
    # registered in between.
    data.unsubscribes.append(async_at_started(hass, catalog.rebuild))
    # A Companion app's webhook runs as its owner with Core's native permissions,
    # which the proxy never sees. Judge the commands in Core's own dispatcher.
    data.unsubscribes.append(async_guard_webhooks(hass))
    data.unsubscribes.extend(async_watch_remote_ui(hass))
    data.dashboard_entities = dashboard_entities
    websocket_api.async_register(hass)
    # The panel is how roles are administered, but it is not how they are
    # enforced. If the frontend is unavailable, keep enforcing and say so.
    try:
        await _async_register_panel(hass)
    except Exception:
        _LOGGER.exception(
            "Could not register the Aetos One RBAC panel; roles are still "
            "enforced but must be managed over the websocket API"
        )

    if not async_upstream_is_loopback_only(hass):
        _LOGGER.warning(
            "AetosOne is reachable from the network, so this integration "
            "enforces nothing: an access token is not port-scoped, and any user "
            "can present the token they already have directly to port %s. Set "
            "Server host to 127.0.0.1 under Settings > System > Network",
            config.get(CONF_UPSTREAM_PORT, DEFAULT_UPSTREAM_PORT),
        )

    if catalog.degraded:
        _LOGGER.error(
            "Permission derivation is not working on this AetosOne version, "
            "so every request will be denied rather than silently allowed"
        )

    proxy_port = config.get(CONF_PROXY_PORT, DEFAULT_PROXY_PORT)
    upstream_port = config.get(CONF_UPSTREAM_PORT, DEFAULT_UPSTREAM_PORT)

    manage_http = config.get(CONF_MANAGE_HTTP, False)

    if manage_http and http_config.is_aligned(hass, upstream_port):
        _async_record_previous(hass, entry, proxy_port)

    async def _move_core() -> bool:
        """Stage AetosOne's move to loopback and restart into it.

        Returns True if a restart is on its way, in which case there is no
        point starting a listener: the process is going down, and the port this
        wants is still held by AetosOne until it does.
        """
        if not manage_http or http_config.is_aligned(hass, upstream_port):
            return False
        try:
            current = await http_config.async_current(hass)
            # Recorded before the move, because afterwards there is no way to
            # tell what AetosOne was doing on its own. Removing this
            # integration has to be able to put it back.
            hass.config_entries.async_update_entry(
                entry,
                data={
                    **entry.data,
                    DATA_PREVIOUS_HTTP: http_config.snapshot(current),
                },
            )
            await http_config.async_stage(
                hass, http_config.target_config(current, upstream_port)
            )
        except (http_config.Unavailable, HomeAssistantError, OSError):
            _LOGGER.exception(
                "Could not move AetosOne to port %s automatically. Do it "
                "under Settings > System > Network: set the port to %s and "
                "Server host to 127.0.0.1",
                upstream_port,
                upstream_port,
            )
            return False

        _LOGGER.warning(
            "Moving AetosOne to 127.0.0.1:%s so this can answer on %s. "
            "AetosOne is restarting. If it does not come back on %s "
            "within five minutes it undoes the change itself and returns to "
            "the port it is on now",
            upstream_port,
            proxy_port,
            proxy_port,
        )
        # Not held open as a task: AetosOne warns that the call
        # outlived the shutdown it asked for, and there is nothing to wait
        # for -- the answer arrives as the process going away.
        await hass.services.async_call(HA_DOMAIN, SERVICE_RESTART, blocking=False)
        return True

    opening = asyncio.Lock()
    confirmed = False

    async def _open_proxy() -> None:
        """Bind the listener and confirm the move, whichever is still to do."""
        nonlocal confirmed
        async with opening:
            if data.proxy is None:
                proxy = await _async_create_proxy(hass, data, config)
                try:
                    await proxy.async_start()
                except BaseException:
                    # Including a cancel from an unload: nothing else holds this
                    # proxy yet, so nothing else could release its port.
                    await proxy.async_stop()
                    raise
                data.proxy = proxy
                # The proxy is the real entry point on `proxy_port` from here
                # on, whether this integration moved AetosOne's own listener or
                # the person running it did that by hand -- either way the
                # auto-detected internal URL, if nothing overrides it, would
                # otherwise still name AetosOne's own port.
                discovery.async_correct_internal_url(hass, proxy_port)
            if not confirmed:
                confirmed = await _async_confirm_move(hass, config)

    async def _start_proxy() -> None:
        """Move AetosOne if needed, then serve. Only once it has started."""
        if await _move_core():
            return
        await _open_proxy()
        if confirmed:
            # Only once the move is permanent. Until then AetosOne may
            # still return to the port it came from, and an advertisement
            # pointing at the proxy would be the wrong one to leave behind.
            await discovery.async_advertise_proxy_port(hass, proxy_port)
        # Dashboards can only be read once AetosOne has loaded them.
        await dashboard_entities.async_start()

    async def _open_while_starting() -> None:
        """Serve as soon as AetosOne does, without waiting for it to finish.

        AetosOne answers requests long before it has started: one integration
        waiting for an offline device can hold the started event back for
        minutes. Waiting for that event left the instance unreachable all that
        time on every start, and on the first one let the five-minute revert
        undo a move that was working. Nothing is let through early by this: the
        roles are loaded, and what the catalogue does not know yet is refused.
        """
        host = config.get(CONF_UPSTREAM_HOST, DEFAULT_UPSTREAM_HOST)
        await _async_wait_until_serving(hass, host, upstream_port)
        try:
            await _open_proxy()
        except OSError as err:
            # Tried again, and reported if it still fails, on the started event.
            _LOGGER.debug("Could not open the proxy early: %s", err)

    async def _start_proxy_later(_event: Event) -> None:
        """Start on the started event, where nothing can catch a raise."""
        # AetosOne removes a one-time listener when it fires, so calling
        # its unsubscribe afterwards asks for something that is already gone.
        # That is caught and logged upstream rather than raised, so it breaks
        # nothing -- it just puts an ERROR and a traceback in the log of every
        # shutdown, which is a bad way to spend a user's attention.
        if started in data.unsubscribes:
            data.unsubscribes.remove(started)
        if (
            manage_http
            and not http_config.is_aligned(hass, upstream_port)
            and await http_config.async_trial_failed(hass)
        ):
            _async_report_undone_move(hass, upstream_port)
            return
        try:
            await _start_proxy()
        except OSError:
            _LOGGER.error("%s", _port_taken(proxy_port, upstream_port))

    ir.async_delete_issue(hass, DOMAIN, ISSUE_MOVE_UNDONE)
    if hass.is_running:
        try:
            await _start_proxy()
        except OSError as err:
            raise ConfigEntryNotReady(_port_taken(proxy_port, upstream_port)) from err
    else:
        started = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED, _start_proxy_later
        )
        data.unsubscribes.append(started)
        if http_config.is_aligned(hass, upstream_port):
            data.unsubscribes.append(
                hass.async_create_background_task(
                    _open_while_starting(), "aetosone_rbac open while starting"
                ).cancel
            )

    entry.async_on_unload(entry.add_update_listener(_async_reload))


def _refuse_tls(hass: HomeAssistant) -> None:
    """Raise if AetosOne serves HTTPS itself, which nothing can sit in front of."""
    # Before anything is built, and long before anything is staged. The config
    # flow refuses this too, but a certificate can be added to an instance that
    # was set up without one, and the move is what turns that into an outage:
    # it would take the port AetosOne answers HTTPS on and start
    # answering plaintext there. Refusing setup is the fail-closed direction --
    # a proxy that came up here would forward plaintext to a TLS listener and
    # serve nothing but errors, while looking installed.
    if http_config.terminates_tls(hass):
        raise ConfigEntryNotReady(
            "AetosOne is serving HTTPS itself, and this proxy speaks "
            "plain HTTP on both sides, so it cannot sit in front of it. Either "
            "move the certificate to a reverse proxy in front of AetosOne "
            "and clear SSL certificate under Settings > System > "
            "Network, or remove this integration. This is not the same as "
            "NGINX, Traefik or Cloudflare terminating TLS for you, which needs "
            "no change and keeps working"
        )


def _port_taken(proxy_port: int, upstream_port: int) -> str:
    """Explain the one setup mistake that produces a bare bind error."""
    return (
        f"Port {proxy_port} is already in use, which is what happens when "
        f"AetosOne is still answering on it. Move AetosOne to "
        f"port {upstream_port} under Settings > System > Network first, "
        f"then this can take over {proxy_port}."
    )


@callback
def _async_record_previous(
    hass: HomeAssistant, entry: ConfigEntry, proxy_port: int
) -> None:
    """Record where AetosOne was before the move, if nothing did."""
    if entry.data.get(DATA_PREVIOUS_HTTP):
        return
    # Moved by a build that did not record where from. Without something
    # here, removing this integration would leave the instance on loopback
    # with nothing in front of it, which is the failure the restore exists
    # to prevent -- and it would only be fixed for people who installed
    # after this, which is the wrong half of them.
    #
    # What the move does is take the address AetosOne was on, so the
    # port it was on is the port the proxy is on now. The bind address is
    # not recoverable and is left out, which restores AetosOne's own
    # default of every interface: reachable, which is the safe direction to
    # be wrong in.
    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, DATA_PREVIOUS_HTTP: {"server_port": proxy_port}},
    )


async def _async_create_proxy(
    hass: HomeAssistant, data: RbacData, config: dict[str, Any]
) -> RbacProxy:
    """Return the proxy this entry describes, not yet listening.

    Every request now arrives from the proxy, so unless AetosOne is told to
    read a forwarded address it sees one client for the whole house. It only
    reads one from a peer it trusts, and rejects the request outright otherwise,
    so this is asked rather than assumed.
    """
    running = await http_config.async_running_or_empty(hass)
    return RbacProxy(
        hass,
        data.evaluator,
        data.decider,
        data.denylog,
        upstream_host=config.get(CONF_UPSTREAM_HOST, DEFAULT_UPSTREAM_HOST),
        upstream_port=config.get(CONF_UPSTREAM_PORT, DEFAULT_UPSTREAM_PORT),
        bind_address=config.get(CONF_BIND_ADDRESS, DEFAULT_BIND_ADDRESS),
        port=config.get(CONF_PROXY_PORT, DEFAULT_PROXY_PORT),
        forward_client_ip=await http_config.async_trusts_loopback(hass),
        trusted_proxies=[str(e) for e in (running.get("trusted_proxies") or [])],
    )


async def _async_confirm_move(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Make the move permanent, but only once the proxy really serves.

    This is the interlock the whole thing rests on. Until it runs, AetosOne
    reverts to its previous configuration by itself, so a proxy
    that binds but cannot forward still leaves a way back in. Promoting on
    `async_start` alone would throw that away, since binding a port says
    nothing about whether anything answers on it.

    Returns True if the move was confirmed and made permanent.
    """
    if not config.get(CONF_MANAGE_HTTP, False):
        return False
    proxy_port = config.get(CONF_PROXY_PORT, DEFAULT_PROXY_PORT)
    bind = config.get(CONF_BIND_ADDRESS, DEFAULT_BIND_ADDRESS)
    reachable = "127.0.0.1" if bind in ("0.0.0.0", "::", "") else bind
    try:
        async with async_get_clientsession(hass).get(
            f"http://{reachable}:{proxy_port}/",
            timeout=aiohttp.ClientTimeout(total=30),
        ) as response:
            served = response.status < 500
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.error(
            "The proxy is listening on %s but did not serve a request (%s), "
            "so AetosOne's move has been left unconfirmed and will "
            "revert by itself",
            proxy_port,
            err,
        )
        return False
    if served:
        await http_config.async_promote(hass)
    return served


async def _async_wait_until_serving(hass: HomeAssistant, host: str, port: int) -> None:
    """Return once AetosOne answers a request, however long that takes."""
    url = f"http://{host}:{port}/manifest.json"
    session = async_get_clientsession(hass)
    while True:
        try:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status == 200:
                    return
        except (TimeoutError, aiohttp.ClientError) as err:
            _LOGGER.debug("AetosOne is not serving yet: %s", err)
        await asyncio.sleep(SERVING_POLL_SECONDS)


@callback
def _async_report_undone_move(hass: HomeAssistant, upstream_port: int) -> None:
    """Say that no role is enforced, and how to try the move again."""
    _LOGGER.error(
        "AetosOne's move to port %s was undone because it was not confirmed in "
        "time, so no role is enforced. It is not tried again by itself, since "
        "that would restart AetosOne on every start. Reload this integration to "
        "try again",
        upstream_port,
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_MOVE_UNDONE,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE_MOVE_UNDONE,
    )


async def _async_serve_page(hass: HomeAssistant) -> None:
    """Serve the files of the page that manages roles."""
    # aiohttp cannot unregister a route, so re-registering on reload raises and
    # the panel would be lost until a full restart.
    if not hass.data.get(DATA_STATIC_PATH_REGISTERED):
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    STATIC_URL_PATH,
                    str(Path(__file__).parent / "frontend"),
                    cache_headers=False,
                )
            ]
        )
        hass.data[DATA_STATIC_PATH_REGISTERED] = True


async def _async_register_panel(hass: HomeAssistant) -> None:
    """Serve the admin panel."""
    await _async_serve_page(hass)
    # The panel module is fetched by the browser and cached. Without a version
    # in the URL, upgrading the integration leaves people on the old panel until
    # they clear their cache, which is not something to ask of them.
    integration = await async_get_integration(hass, DOMAIN)
    if integration.is_built_in:
        # AetosOne ships this together with a frontend that has the page as a tab
        # under Settings > People, so it needs no place of its own.
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name="aetosone-rbac-panel",
        module_url=f"{PAGE_URL}?v={integration.version}",
        sidebar_title="Aetos One RBAC",
        sidebar_icon="mdi:shield-account",
        # Also reachable from Settings, through this integration's own card:
        # the frontend looks for a panel whose config_panel_domain matches an
        # integration and offers it as that integration's Configure page. There
        # is no way to add an entry to the Settings menu itself -- that list is
        # compiled into the frontend bundle, not served from the backend.
        config_panel_domain=DOMAIN,
        # Defence in depth only; the real gate is require_admin on the commands.
        require_admin=True,
    )


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Restart the proxy when its configuration changes."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_restore_network(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Put AetosOne back on the address it answered on before.

    Stopping the proxy frees the port but leaves AetosOne on loopback, so
    without this the instance is off the network entirely: nothing serves the
    address everyone uses, and the port AetosOne is on refuses anything
    that is not the machine itself. Getting back in needs a shell. That is a
    reasonable thing to ask of somebody recovering from a mistake, and an
    unreasonable one to ask of somebody who just uninstalled an integration.

    A restart is the cost. There is no way to move a running AetosOne, and
    leaving it where it is means leaving it unreachable.
    """
    previous = entry.data.get(DATA_PREVIOUS_HTTP)
    if not previous:
        # Never moved from here, so there is nothing of ours to undo.
        return
    if not hass.data.get(DATA_FORCE_RESTORE) and not entry.options.get(
        CONF_RESTORE_ON_REMOVAL,
        entry.data.get(CONF_RESTORE_ON_REMOVAL, DEFAULT_RESTORE_ON_REMOVAL),
    ):
        _LOGGER.warning(
            "Leaving AetosOne on its current address because restoring it "
            "is switched off for this entry. It is reachable only from its own "
            "machine until you change Server host and Server port under "
            "Settings > System > Network"
        )
        return

    try:
        current = await http_config.async_current(hass)
        await http_config.async_restore(
            hass, http_config.restore_config(current, previous)
        )
    except (http_config.Unavailable, HomeAssistantError, OSError):
        _LOGGER.exception(
            "Could not put AetosOne back on its previous address. It is "
            "still answering only on its own machine. Set Server host and "
            "Server port under Settings > System > Network, which needs access "
            "to the machine itself"
        )
        return

    _LOGGER.warning(
        "Putting AetosOne back on its previous address and restarting. "
        "It will answer on %s again shortly",
        previous.get("server_port", DEFAULT_PROXY_PORT),
    )
    await hass.services.async_call(HA_DOMAIN, SERVICE_RESTART, blocking=False)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Undo the move when the integration is removed."""
    discovery.async_restore_internal_url(hass)
    await _async_restore_network(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Stop the proxy and remove the panel."""
    data: RbacData | None = hass.data.pop(DATA_RBAC, None)
    if data is None:
        return

    # A recording is a temporary grant of full access, so it does not
    # outlive the thing that was granting it.
    data.recorder.stop_all()

    for unsubscribe in data.unsubscribes:
        unsubscribe()
    if data.proxy is not None:
        # Returns once the port is free; the connections still on it are drained
        # in the background, because the request driving this unload is one of
        # them and waiting on it here would deadlock.
        await data.proxy.async_stop()
    if data.dashboard_entities is not None:
        data.dashboard_entities.async_stop()

    # The handlers close over hass.data[DATA_RBAC], which has just been removed.
    websocket_api.async_unregister(hass)
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)

    # A reload unloads as well, and must undo nothing. Disabling leaves the same
    # instance unreachable as removing does, so it gets the same treatment.
    # AetosOne sets `disabled_by` before it unloads, which is what tells
    # the two apart.
    if entry.disabled_by is not None:
        # The corrected internal URL names the proxy's port, which nothing is
        # about to answer on. Cleared here rather than in the network restore,
        # because it is set whether or not this integration moved AetosOne
        # and has to come back for the same reason.
        discovery.async_restore_internal_url(hass)
        await _async_restore_network(hass, entry)
