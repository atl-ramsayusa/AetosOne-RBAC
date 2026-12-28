"""A start that takes longer than AetosOne's five-minute undo.

One integration waiting for an offline device holds the started event back for
minutes, while AetosOne has long been answering requests. The proxy has to open
then, and a move that was undone must not be tried again on every start.
"""

import asyncio
import socket
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.http import config as core_http
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.aetosone_rbac import (
    ISSUE_MOVE_UNDONE,
    async_setup_entry,
    async_unload_entry,
    http_config,
)
from custom_components.aetosone_rbac.const import (
    CONF_BIND_ADDRESS,
    CONF_MANAGE_HTTP,
    CONF_PROXY_PORT,
    CONF_UPSTREAM_HOST,
    CONF_UPSTREAM_PORT,
    DATA_PREVIOUS_HTTP,
    DATA_RBAC,
    DOMAIN,
)
from testsupport.ha_test import MockConfigEntry

MODULE = "custom_components.aetosone_rbac"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _entry(hass: HomeAssistant, upstream_port: int) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROXY_PORT: _free_port(),
            CONF_BIND_ADDRESS: "127.0.0.1",
            CONF_UPSTREAM_HOST: "127.0.0.1",
            CONF_UPSTREAM_PORT: upstream_port,
            CONF_MANAGE_HTTP: True,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def _serve(port: int) -> asyncio.Server:
    """Answer 200 to everything, as AetosOne does while it is starting."""

    async def _answer(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.readuntil(b"\r\n\r\n")
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n")
        writer.write(b"Connection: close\r\n\r\n{}")
        await writer.drain()
        writer.close()

    return await asyncio.start_server(_answer, "127.0.0.1", port)


async def _wait_for(condition: Any) -> None:
    async with asyncio.timeout(10):
        while not condition():
            await asyncio.sleep(0.02)


@pytest.fixture(name="starting")
async def starting_fixture(hass: HomeAssistant, socket_enabled: None) -> HomeAssistant:
    """Return an instance that is still starting."""
    for domain in ("http", "websocket_api"):
        await async_setup_component(hass, domain, {"http": {}})
    await hass.async_block_till_done()
    hass.set_state(CoreState.not_running)
    return hass


async def test_the_move_is_confirmed_before_the_start_has_finished(
    starting: HomeAssistant,
) -> None:
    """It opens once AetosOne answers, and not before."""
    hass = starting
    upstream = _free_port()
    entry = _entry(hass, upstream)
    with (
        patch(f"{MODULE}.http_config.is_aligned", return_value=True),
        patch(f"{MODULE}.http_config.async_promote", AsyncMock()) as promote,
        patch(f"{MODULE}.SERVING_POLL_SECONDS", 0.02),
    ):
        assert await async_setup_entry(hass, entry)
        await asyncio.sleep(0.2)
        assert hass.data[DATA_RBAC].proxy is None, "nothing to forward to yet"

        server = await _serve(upstream)
        await _wait_for(lambda: promote.called)
        proxy = hass.data[DATA_RBAC].proxy
        assert proxy is not None
        assert not hass.is_running

        hass.set_state(CoreState.running)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await hass.async_block_till_done()
        assert hass.data[DATA_RBAC].proxy is proxy, "one listener, not two"
        assert promote.call_count == 1

    await async_unload_entry(hass, entry)
    server.close()


async def test_unloading_while_waiting_leaves_nothing_behind(
    starting: HomeAssistant,
) -> None:
    """The wait ends with the entry, so it cannot take the port afterwards."""
    hass = starting
    upstream = _free_port()
    entry = _entry(hass, upstream)
    with (
        patch(f"{MODULE}.http_config.is_aligned", return_value=True),
        patch(f"{MODULE}.SERVING_POLL_SECONDS", 0.02),
    ):
        assert await async_setup_entry(hass, entry)
        await async_unload_entry(hass, entry)
        server = await _serve(upstream)
        await asyncio.sleep(0.3)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", entry.data[CONF_PROXY_PORT]))
    server.close()


async def _fail_a_trial(hass: HomeAssistant) -> Any:
    store = await core_http.async_get_and_load_store(hass)
    await store.async_set_pending(
        http_config.target_config(dict(store.stable or {}), 8124)
    )
    store.pending["error"] = core_http.ERROR_NOT_PROMOTED
    return store


async def test_an_undone_move_is_not_repeated_on_the_next_start(
    starting: HomeAssistant,
) -> None:
    """Otherwise every start restarts AetosOne once more, without end."""
    hass = starting
    await _fail_a_trial(hass)
    restarts: list[ServiceCall] = []
    hass.services.async_register("homeassistant", "restart", restarts.append)
    entry = _entry(hass, 8124)

    assert await async_setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert not restarts
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_MOVE_UNDONE)
    await async_unload_entry(hass, entry)

    # A person reloading it is asking for another try.
    with patch(f"{MODULE}.http_config.async_stage", AsyncMock()) as stage:
        assert await async_setup_entry(hass, entry)
        await hass.async_block_till_done()
    assert stage.called
    assert restarts
    assert not ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_MOVE_UNDONE)
    previous = entry.data[DATA_PREVIOUS_HTTP]
    assert previous.get("server_host") != ["127.0.0.1"], (
        "removing the integration would restore an unreachable address"
    )
    await async_unload_entry(hass, entry)


async def test_a_trial_that_expired_while_working_is_still_confirmed(
    starting: HomeAssistant,
) -> None:
    """The proxy answers on it, so the next start must not go back."""
    hass = starting
    store = await _fail_a_trial(hass)
    assert not await http_config.async_promote(hass), "it is not what is running"

    store._active_config_type = core_http.ActiveConfigType.PENDING
    assert await http_config.async_promote(hass)
    assert store.pending is None
    assert store.stable["server_port"] == 8124
