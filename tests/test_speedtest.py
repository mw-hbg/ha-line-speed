"""The measurement against a local fake server."""

from __future__ import annotations

import asyncio
import threading

import pytest

from custom_components.line_speed import speedtest
from custom_components.line_speed.speedtest import Server, SpeedtestError

from .conftest import FakeServer


def _run(coro_factory):
    async def runner():
        async with speedtest.new_session() as session:
            return await coro_factory(session)

    return asyncio.run(runner())


def test_server_from_list_and_label(fake_server: FakeServer):
    servers = _run(lambda s: speedtest.fetch_servers(s, url=f"http://127.0.0.1:{fake_server.port}/servers"))
    assert servers[0].id == "1"
    assert servers[0].base == f"http://127.0.0.1:{fake_server.port}/speedtest"
    assert servers[0].label == "Test – Testtown, DE (5 km)"
    assert Server.from_dict(servers[0].as_dict()) == servers[0]


def test_ping_and_jitter(fake_server: FakeServer):
    server = Server.from_dict(fake_server.server_list()[0])
    samples = _run(lambda s: speedtest.latency_samples(s, server, 5))
    assert len(samples) == 5
    ping, jitter = speedtest.ping_jitter(samples)
    assert ping > 0
    assert jitter >= 0
    assert speedtest.ping_jitter([10.0, 12.0, 11.0]) == (11.0, 1.5)


def test_download_and_upload(fake_server: FakeServer):
    server = Server.from_dict(fake_server.server_list()[0])
    down = _run(lambda s: speedtest.measure_download(s, server, 0.8, connections=2, warmup=0.2))
    up = _run(lambda s: speedtest.measure_upload(s, server, 0.8, connections=2, warmup=0.2, size=1024 * 1024))
    assert down > 1
    assert up > 1
    assert fake_server.uploaded > 0
    # compressed test files would count many times their size
    assert set(fake_server.encodings) == {"identity"}


def test_run_test_all_with_automatic_server(fake_server: FakeServer, monkeypatch):
    monkeypatch.setattr(speedtest, "SERVERS_URL", f"http://127.0.0.1:{fake_server.port}/servers")
    monkeypatch.setattr(speedtest, "WARMUP", 0.2)
    phases = []
    result = speedtest.run_test_blocking("all", None, 0.6, phases.append)
    assert phases == ["server", "ping", "download", "upload"]
    assert result.server.id == "1"
    assert result.ping and result.download and result.upload


def test_single_test_measures_only_its_value(fake_server: FakeServer, monkeypatch):
    monkeypatch.setattr(speedtest, "WARMUP", 0.2)
    server = Server.from_dict(fake_server.server_list()[0])
    result = speedtest.run_test_blocking("ping", server, 0.6, lambda _p: None)
    assert result.ping is not None
    assert result.download is None
    assert result.upload is None


def test_unreachable_server(fake_server: FakeServer):
    fake_server.fail = True
    server = Server.from_dict(fake_server.server_list()[0])
    with pytest.raises(SpeedtestError) as err:
        speedtest.run_test_blocking("ping", server, 0.6, lambda _p: None)
    assert err.value.reason == "unreachable"


def test_stop_ends_transfer(fake_server: FakeServer):
    server = Server.from_dict(fake_server.server_list()[0])
    stop = threading.Event()
    stop.set()
    with pytest.raises(SpeedtestError) as err:
        _run(lambda s: speedtest.measure_download(s, server, 5, connections=1, warmup=0.1, stop=stop))
    assert err.value.reason == "stopped"
