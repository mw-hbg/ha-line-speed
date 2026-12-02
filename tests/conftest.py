"""Test fixtures (real Home Assistant via pytest-homeassistant-custom-component)."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Iterator

import pytest
from aiohttp import web
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.line_speed.const import DEFAULT_OPTIONS, DOMAIN

BLOCK = b"\0" * 65536


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


async def setup_integration(hass: HomeAssistant, **options) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Line Speed", unique_id=DOMAIN, data={}, options={**DEFAULT_OPTIONS, **options}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


class FakeServer:
    """A tiny Speedtest.net-like server on 127.0.0.1 in its own thread."""

    def __init__(self) -> None:
        self.uploaded = 0
        self.encodings: list[str] = []
        self.fail = False
        self.port = 0
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._runner: web.AppRunner | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/speedtest/upload.php"

    def server_list(self) -> list[dict]:
        return [{"id": "1", "url": self.url, "name": "Testtown", "country": "DE", "sponsor": "Test", "distance": 5}]

    async def _latency(self, request: web.Request) -> web.Response:
        if self.fail:
            raise web.HTTPServiceUnavailable
        return web.Response(text="test=test")

    async def _download(self, request: web.Request) -> web.StreamResponse:
        self.encodings.append(request.headers.get("Accept-Encoding", ""))
        response = web.StreamResponse()
        response.content_length = 64 * len(BLOCK)
        await response.prepare(request)
        for _ in range(64):
            await response.write(BLOCK)
        return response

    async def _upload(self, request: web.Request) -> web.Response:
        size = 0
        async for chunk in request.content.iter_any():
            size += len(chunk)
        self.uploaded += size
        return web.Response(text=f"size={size}")

    async def _servers(self, request: web.Request) -> web.Response:
        return web.json_response(self.server_list())

    async def _start(self) -> None:
        app = web.Application(client_max_size=1024**3)
        app.router.add_get("/speedtest/latency.txt", self._latency)
        app.router.add_get("/speedtest/random4000x4000.jpg", self._download)
        app.router.add_post("/speedtest/upload.php", self._upload)
        app.router.add_get("/servers", self._servers)
        self._runner = web.AppRunner(app, shutdown_timeout=0.2, handler_cancellation=True)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]  # noqa: SLF001

    def _run(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._start())
        self._ready.set()
        self._loop.run_forever()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(5)

    def stop(self) -> None:
        if self._runner is not None:
            asyncio.run_coroutine_threadsafe(self._runner.cleanup(), self._loop).result(5)
        self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread is not None:
            self._thread.join(5)
        self._loop.close()


@pytest.fixture
def fake_server(socket_enabled) -> Iterator[FakeServer]:
    server = FakeServer()
    server.start()
    yield server
    server.stop()
