"""Turn roles on and off from the page that manages them.

AetosOne Core ships this integration, and its RBAC tab under Settings > People is
the only place it shows up. Nobody adds it under Devices & services there, so the
tab needs a way to ask whether roles are on and to change that. These commands
exist from the moment AetosOne has loaded the integration, with or without a
config entry, unlike the ones in `websocket_api`.
"""

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import (
    SOURCE_SYSTEM,
    ConfigEntry,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.loader import async_get_integration

from .const import DATA_FORCE_RESTORE, DATA_RBAC, DOMAIN, PAGE_URL
from .util import async_upstream_is_loopback_only

ERR_FAILED = "failed"

ENABLE_ERRORS = {
    "tls_terminated": (
        "AetosOne holds its own HTTPS certificate. Move the certificate to a "
        "reverse proxy first, and clear it under Settings > System > Network."
    ),
    "cannot_manage": "This version of AetosOne can't be moved automatically.",
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands."""
    for handler in (handle_status, handle_enable, handle_disable):
        websocket_api.async_register_command(hass, handler)


@callback
def _entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Return the config entry, or None if roles were never turned on."""
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if entries else None


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/status"})
@websocket_api.async_response
async def handle_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Say whether roles are on, and where the page itself is served."""
    entry = _entry(hass)
    data = hass.data.get(DATA_RBAC)
    integration = await async_get_integration(hass, DOMAIN)
    connection.send_result(
        msg["id"],
        {
            "enabled": entry is not None and entry.disabled_by is None,
            # The role commands only exist while this is true.
            "loaded": data is not None,
            # Roles count only while nobody can go round the proxy.
            "enforcing": data is not None
            and data.proxy is not None
            and async_upstream_is_loopback_only(hass),
            # Still true just after roles were turned off, until the restart.
            "isolated": async_upstream_is_loopback_only(hass),
            "starting": not hass.is_running
            or (
                entry is not None and entry.state is ConfigEntryState.SETUP_IN_PROGRESS
            ),
            "error": entry.reason if entry is not None else None,
            "built_in": integration.is_built_in,
            "module_url": f"{PAGE_URL}?v={integration.version}",
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/enable"})
@websocket_api.async_response
async def handle_enable(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Turn roles on. AetosOne restarts once, into its new address."""
    if (entry := _entry(hass)) is not None:
        if entry.disabled_by is not None:
            await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
        connection.send_result(msg["id"])
        return

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SYSTEM}
    )
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        reason = str(result.get("reason"))
        connection.send_error(msg["id"], ERR_FAILED, ENABLE_ERRORS.get(reason, reason))
        return
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/disable"})
@websocket_api.async_response
async def handle_disable(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Turn roles off, and put AetosOne back on the address it had.

    The roles and who holds them stay stored, so turning this on again brings
    them back.
    """
    entry = _entry(hass)
    if entry is None:
        connection.send_result(msg["id"])
        return
    # Answered first, because removing the entry closes the proxy that this very
    # connection may run through.
    connection.send_result(msg["id"])
    hass.async_create_task(_async_turn_off(hass, entry), "aetosone_rbac turn off")


async def _async_turn_off(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the entry, which also restores the network settings.

    Removed rather than disabled: AetosOne only runs the unload of an entry that
    was loaded, so disabling one whose setup failed would leave the network as it
    is, and that is the case where somebody most needs this button to work.
    """
    # Leaving AetosOne on its own machine only makes sense for somebody who
    # removes the integration to put something else in front. From a button that
    # says "turn off", it would only lock everyone out.
    hass.data[DATA_FORCE_RESTORE] = True
    try:
        await hass.config_entries.async_remove(entry.entry_id)
    finally:
        hass.data.pop(DATA_FORCE_RESTORE, None)
