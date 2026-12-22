"""Transport recovery and protocol behavior."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from samsung_mdc import commands
from samsung_mdc.connection import pack_response
from samsung_mdc.exceptions import MDCTimeoutError, NAKError

from custom_components.samsungtv_mdc.coordinator import SamsungMDCDevice


def device():
    return SamsungMDCDevice("127.0.0.1", 1, 1515, None, 0.2)


async def test_read_retry():
    d = device()
    first = AsyncMock()
    first.status.side_effect = MDCTimeoutError("timeout")
    second = AsyncMock()
    second.status.return_value = (1, 20, 0, 33)
    with patch("custom_components.samsungtv_mdc.coordinator.MDC", side_effect=[first, second]):
        d = device()
        assert await d.async_status() == (1, 20, 0, 33)
        first.close.assert_awaited_once()
        await d.async_close()


@pytest.mark.parametrize(
    "error", [ConnectionRefusedError(111, "refused"), MDCTimeoutError("timeout")]
)
async def test_failed_write_is_not_success_or_replayed(error):
    d = device()
    client = AsyncMock()
    client.power.side_effect = error
    d._client = client
    with pytest.raises(HomeAssistantError):
        await d.async_set_power(commands.POWER.POWER_STATE.ON)
    assert client.power.await_count == 1
    client.close.assert_awaited_once()


async def test_status_falls_back_to_individual_commands():
    d = device()
    client = AsyncMock()
    client.status.side_effect = NAKError(1)
    client.power.return_value = (1,)
    client.volume.return_value = (20,)
    client.mute.return_value = (0,)
    client.input_source.return_value = (33,)
    d._client = client
    assert await d.async_status() == (1, 20, 0, 33)
    assert await d.async_status() == (1, 20, 0, 33)
    assert client.status.await_count == 1


async def test_close_is_bounded_even_if_socket_hangs():
    d = device()
    d._client = AsyncMock()
    d._client.close.side_effect = OSError("disconnected")
    await d.async_close()


@pytest.mark.enable_socket
async def test_actual_mdc_tcp_roundtrip(socket_enabled):
    """Use the real MDC library against a tiny TCP display simulator."""
    received = []
    handlers = set()

    async def display(reader, writer):
        task = asyncio.current_task()
        handlers.add(task)
        try:
            while True:
                header = await reader.readexactly(4)
                payload = await reader.readexactly(header[3] + 1)
                received.append(header + payload)
                writer.write(
                    pack_response(
                        header[1],
                        header[2],
                        True,
                        bytes([1, 20, 0, 0x21, 0, 0, 0]) if header[1] == 0 else bytes([1]),
                    )
                )
                await writer.drain()
        except asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()
            await writer.wait_closed()
            handlers.discard(task)

    server = await asyncio.start_server(display, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    d = SamsungMDCDevice("127.0.0.1", 1, port, None, 1)
    try:
        status = await d.async_status()
        assert status[0] == commands.POWER.POWER_STATE.ON
        assert status[1] == 20
        await d.async_set_power(commands.POWER.POWER_STATE.ON)
        assert received[0][1] == 0
        assert received[1][1] == 0x11
    finally:
        await d.async_close()
        server.close()
        await server.wait_closed()
        if handlers:
            await asyncio.gather(*handlers)


async def test_real_mdc_client_can_be_closed_before_connecting_twice():
    """The library has no StreamWriter until open_connection succeeds."""
    d = device()
    assert d._client.writer is None
    await d.async_close()
    await d.async_close()
    assert d._client.writer is None


async def test_real_mdc_read_timeout_survives_retry_and_cleanup():
    """Keep the original timeout instead of replacing it with a close error."""
    d = device()
    with patch(
        "samsung_mdc.connection.asyncio.open_connection",
        new=AsyncMock(side_effect=TimeoutError("connect timeout")),
    ) as connect:
        with pytest.raises(MDCTimeoutError, match="Connect timeout"):
            await d.async_status()
        assert connect.await_count == 2
        assert d._client.writer is None
        await d.async_close()


async def test_cancelled_connect_keeps_cancellation_and_can_be_closed():
    """A cancelled connect also has no writer to close."""
    started = asyncio.Event()
    never_connected = asyncio.Event()

    async def open_connection(*args, **kwargs):
        started.set()
        await never_connected.wait()

    d = device()
    with patch("samsung_mdc.connection.asyncio.open_connection", side_effect=open_connection):
        task = asyncio.create_task(d.async_status())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await d.async_close()
