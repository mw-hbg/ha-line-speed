"""The measurement itself – plain asyncio + aiohttp, no Home Assistant imports.

A test runs in its own thread with its own event loop (see runtime.py), so the
transfer of many megabytes never slows down the event loop of Home Assistant.

Servers come from the public server list of Speedtest.net. The endpoints used on
a server are the same as those of the long-standing `speedtest-cli`:

* latency:  GET  <base>/latency.txt
* download: GET  <base>/random4000x4000.jpg   (about 30 MB, fetched again and again)
* upload:   POST <base>/upload.php            (body "content1=…")

Download and upload use several parallel connections for a fixed time. The first
seconds (warm-up, TCP slow start) are not counted.
"""

from __future__ import annotations

import asyncio
import os
import re
import statistics
import threading
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass
from typing import Any

import aiohttp

SERVERS_URL = "https://www.speedtest.net/api/js/servers"
USER_AGENT = "Mozilla/5.0 (compatible; LineSpeed; +https://github.com/mw-hbg/ha-line-speed)"

PING_COUNT = 10
PROBE_COUNT = 3
CANDIDATES = 5
WARMUP = 2.0
DOWNLOAD_CONNECTIONS = 8
UPLOAD_CONNECTIONS = 6
UPLOAD_SIZE = 8 * 1024 * 1024  # largest body of one upload request
UPLOAD_START = 256 * 1024  # first body; doubled while a request takes less than UPLOAD_GROW_BELOW
UPLOAD_GROW_BELOW = 0.5
UPLOAD_CHUNK = 256 * 1024
MAX_ERRORS = 3


class SpeedtestError(Exception):
    """A test failed. `reason` is a short key (translated in the UI), the text is for the log."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class Server:
    """One Speedtest.net server."""

    id: str
    url: str
    name: str = ""
    country: str = ""
    sponsor: str = ""
    distance: float | None = None

    @property
    def base(self) -> str:
        """Folder of the server's test files, e.g. http://host:8080/speedtest."""
        return self.url.rsplit("/", 1)[0]

    @property
    def label(self) -> str:
        place = ", ".join(part for part in (self.name, self.country) if part)
        text = f"{self.sponsor} – {place}" if self.sponsor else place or self.url
        if self.distance is not None:
            text += f" ({round(self.distance)} km)"
        return text

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Server:
        distance = data.get("distance")
        return cls(
            id=str(data["id"]),
            url=str(data["url"]),
            name=str(data.get("name") or ""),
            country=str(data.get("country") or ""),
            sponsor=str(data.get("sponsor") or ""),
            distance=float(distance) if distance not in (None, "") else None,
        )

    def attributes(self) -> dict[str, Any]:
        """Attributes for the sensors."""
        return {
            "server_id": self.id,
            "server_name": self.name,
            "server_country": self.country,
            "server_sponsor": self.sponsor,
        }


def new_session() -> aiohttp.ClientSession:
    return aiohttp.ClientSession(
        # identity + no automatic decompression: count the bytes that really crossed the line
        # (a compressed test file would otherwise count many times its size).
        headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache", "Accept-Encoding": "identity"},
        auto_decompress=False,
        timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=15),
        connector=aiohttp.TCPConnector(limit=0, ttl_dns_cache=300),
    )


def _nonce() -> str:
    return f"{time.time_ns()}"


async def fetch_servers(session: aiohttp.ClientSession, limit: int = 10, url: str | None = None) -> list[Server]:
    """Nearest servers according to Speedtest.net (it locates the caller by its IP address)."""
    try:
        async with session.get(url or SERVERS_URL, params={"engine": "js", "limit": str(limit)}) as response:
            response.raise_for_status()
            data = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise SpeedtestError("server_list", f"server list not available: {err!r}") from err
    servers = []
    for item in data if isinstance(data, list) else []:
        try:
            if not str(item.get("url", "")).startswith(("http://", "https://")):
                continue
            servers.append(Server.from_dict(item))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    if not servers:
        raise SpeedtestError("server_list", "server list is empty")
    return servers


async def latency_samples(
    session: aiohttp.ClientSession, server: Server, count: int, stop: threading.Event | None = None
) -> list[float]:
    """Round-trip times in ms of small HTTP requests (the first one opens the connection and is not counted)."""
    samples: list[float] = []
    errors = 0
    for index in range(count + 1):
        if stop is not None and stop.is_set():
            break
        start = time.perf_counter()
        try:
            async with session.get(f"{server.base}/latency.txt", params={"x": _nonce()}) as response:
                response.raise_for_status()
                await response.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            errors += 1
            if errors >= MAX_ERRORS:
                raise SpeedtestError("unreachable", f"{server.label}: {err!r}") from err
            continue
        if index:
            samples.append((time.perf_counter() - start) * 1000)
    if not samples:
        raise SpeedtestError("unreachable", f"{server.label}: no answer")
    return samples


def ping_jitter(samples: list[float]) -> tuple[float, float]:
    """Ping = median, jitter = mean difference between consecutive samples (both ms)."""
    ping = statistics.median(samples)
    if len(samples) < 2:
        return ping, 0.0
    jitter = statistics.fmean(abs(b - a) for a, b in zip(samples, samples[1:], strict=False))
    return ping, jitter


async def best_server(
    session: aiohttp.ClientSession, servers: list[Server], stop: threading.Event | None = None
) -> Server:
    """The server with the lowest latency among the nearest few."""
    best: tuple[float, Server] | None = None
    for server in servers[:CANDIDATES]:
        try:
            samples = await latency_samples(session, server, PROBE_COUNT, stop)
        except SpeedtestError:
            continue
        value = min(samples)
        if best is None or value < best[0]:
            best = (value, server)
    if best is None:
        raise SpeedtestError("unreachable", "none of the nearest servers answers")
    return best[1]


async def _timed_transfer(
    worker: Callable[[list[int], float], Any],
    connections: int,
    duration: float,
    warmup: float,
    stop: threading.Event | None,
) -> float:
    """Run `connections` workers for warm-up + duration; returns Mbit/s of the measured part."""
    counter = [0]
    errors: list[BaseException] = []
    start = time.perf_counter()
    deadline = start + warmup + duration

    async def guarded() -> None:
        try:
            await worker(counter, deadline)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 – kept for the error message
            errors.append(err)

    tasks = [asyncio.create_task(guarded()) for _ in range(connections)]
    try:
        mark: tuple[float, int] | None = None
        while (now := time.perf_counter()) < deadline:
            if stop is not None and stop.is_set():
                raise SpeedtestError("stopped", "test stopped")
            if mark is None and now - start >= warmup:
                mark = (now, counter[0])
            if all(task.done() for task in tasks):
                break
            await asyncio.sleep(min(0.1, deadline - now))
        end = (time.perf_counter(), counter[0])
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    if mark is None or end[0] - mark[0] < 0.5 or end[1] <= mark[1]:
        detail = repr(errors[0]) if errors else "no data"
        raise SpeedtestError("transfer", f"transfer failed: {detail}")
    return (end[1] - mark[1]) * 8 / (end[0] - mark[0]) / 1_000_000


async def measure_download(
    session: aiohttp.ClientSession,
    server: Server,
    duration: float,
    *,
    connections: int | None = None,
    warmup: float | None = None,
    stop: threading.Event | None = None,
) -> float:
    """Download speed in Mbit/s."""
    connections = connections or DOWNLOAD_CONNECTIONS
    warmup = WARMUP if warmup is None else warmup

    async def worker(counter: list[int], deadline: float) -> None:
        errors = 0
        while time.perf_counter() < deadline:
            try:
                async with session.get(f"{server.base}/random4000x4000.jpg", params={"x": _nonce()}) as response:
                    response.raise_for_status()
                    while chunk := await response.content.readany():
                        counter[0] += len(chunk)
                        if time.perf_counter() >= deadline:
                            return
            except (aiohttp.ClientError, TimeoutError):
                errors += 1
                if errors >= MAX_ERRORS:
                    raise

    return await _timed_transfer(worker, connections, duration, warmup, stop)


_PAYLOAD = os.urandom(UPLOAD_CHUNK)
_SIZE_ANSWER = re.compile(rb"size=(\d+)")


async def measure_upload(
    session: aiohttp.ClientSession,
    server: Server,
    duration: float,
    *,
    connections: int | None = None,
    warmup: float | None = None,
    stop: threading.Event | None = None,
    size: int | None = None,
) -> float:
    """Upload speed in Mbit/s.

    Only finished requests count, with the size the server confirms ("size=…"),
    so bytes that are only buffered on this side never count. The body grows from
    256 KB while requests are quick, so slow and fast lines both get several
    finished requests in the measuring time.
    """
    connections = connections or UPLOAD_CONNECTIONS
    warmup = WARMUP if warmup is None else warmup
    largest = size or UPLOAD_SIZE
    prefix = b"content1="

    async def body(length: int) -> AsyncIterator[bytes]:
        yield prefix
        left = length
        while left > 0:
            chunk = _PAYLOAD[: min(UPLOAD_CHUNK, left)]
            left -= len(chunk)
            yield chunk

    async def worker(counter: list[int], deadline: float) -> None:
        errors = 0
        length = min(UPLOAD_START, largest)
        while time.perf_counter() < deadline:
            started = time.perf_counter()
            try:
                async with session.post(
                    server.url,
                    params={"x": _nonce()},
                    data=body(length),
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Content-Length": str(len(prefix) + length),
                    },
                ) as response:
                    response.raise_for_status()
                    answer = await response.read()
            except (aiohttp.ClientError, TimeoutError):
                if time.perf_counter() >= deadline:
                    return
                errors += 1
                if errors >= MAX_ERRORS:
                    raise
                continue
            sent = len(prefix) + length
            match = _SIZE_ANSWER.search(answer)
            counter[0] += min(int(match.group(1)), sent) if match else sent
            if time.perf_counter() - started < UPLOAD_GROW_BELOW:
                length = min(length * 2, largest)

    return await _timed_transfer(worker, connections, duration, warmup, stop)


@dataclass
class Result:
    """Values of one test; None = not measured in this test."""

    server: Server
    ping: float | None = None
    jitter: float | None = None
    download: float | None = None
    upload: float | None = None


async def run_test(
    test: str,
    server: Server | None,
    duration: float,
    on_phase: Callable[[str], None],
    stop: threading.Event | None = None,
) -> Result:
    """Run one test: "all", "ping", "download" or "upload". `server` None = choose automatically."""
    async with new_session() as session:
        if server is None:
            on_phase("server")
            server = await best_server(session, await fetch_servers(session), stop)
        result = Result(server=server)
        if test in ("all", "ping"):
            on_phase("ping")
            result.ping, result.jitter = ping_jitter(await latency_samples(session, server, PING_COUNT, stop))
        if test in ("all", "download"):
            on_phase("download")
            result.download = await measure_download(session, server, duration, stop=stop)
        if test in ("all", "upload"):
            on_phase("upload")
            result.upload = await measure_upload(session, server, duration, stop=stop)
        return result


def run_test_blocking(
    test: str,
    server: Server | None,
    duration: float,
    on_phase: Callable[[str], None],
    stop: threading.Event | None = None,
) -> Result:
    """Entry point for the worker thread: own event loop, so Home Assistant's loop stays free."""
    return asyncio.run(run_test(test, server, duration, on_phase, stop))


def list_servers_blocking(limit: int = 10) -> list[Server]:
    """Nearest servers (for the options), in a worker thread."""

    async def run() -> list[Server]:
        async with new_session() as session:
            return await fetch_servers(session, limit)

    return asyncio.run(run())
