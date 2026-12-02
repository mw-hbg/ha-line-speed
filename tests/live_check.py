"""One real test against Speedtest.net (used by the "Live check" workflow, not by pytest)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

# Load the measurement module alone – it does not need Home Assistant.
PATH = Path(__file__).parent.parent / "custom_components" / "line_speed" / "speedtest.py"
spec = importlib.util.spec_from_file_location("speedtest", PATH)
speedtest = importlib.util.module_from_spec(spec)
sys.modules["speedtest"] = speedtest
spec.loader.exec_module(speedtest)


def main() -> int:
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    servers = speedtest.list_servers_blocking(10)
    print(f"{len(servers)} servers, nearest: {servers[0].label} – {servers[0].url}")
    for test in ("ping", "download", "upload", "all"):
        result = speedtest.run_test_blocking(test, None, duration, lambda phase: print(f"  phase: {phase}"))
        print(
            f"{test}: server {result.server.label} | ping {result.ping} ms | jitter {result.jitter} ms"
            f" | download {result.download} Mbit/s | upload {result.upload} Mbit/s"
        )
        if test in ("all", "ping") and not result.ping:
            return 1
        if test in ("all", "download") and not result.download:
            return 1
        if test in ("all", "upload") and not result.upload:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
