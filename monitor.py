#!/usr/bin/env python3
"""BGP monitoring via Netmiko — summary, routes, and neighbor reachability."""

import io
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import redirect_stdout
from pathlib import Path

import yaml
from netmiko import ConnectHandler

DEVICES_FILE = Path(__file__).parent / "devices.yaml"

SUMMARY_CMD = "show bgp summary"
BGP_CMD = "show bgp"

# Neighbor  V  AS  MsgRcvd  MsgSent  TblVer  InQ  OutQ  Up/Down  State/PfxRcd
BGP_SUMMARY_LINE = re.compile(
    r"^(\S+)\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+(\S+)\s+(\S+)\s*$"
)


def load_devices(path: Path) -> list[dict]:
    with path.open() as fh:
        data = yaml.safe_load(fh) or {}
    return data.get("devices", [])


def device_params(entry: dict) -> dict:
    return {
        "host": entry["hostname"],
        "username": entry["username"],
        "password": entry["password"],
        "secret": entry.get("secret", ""),
        "device_type": entry.get("device_type", "cisco_ios"),
    }


def is_empty_output(output: str) -> bool:
    return not output.strip()


def parse_bgp_summary(output: str) -> list[dict]:
    neighbors = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("Neighbor") or line.startswith("BGP "):
            continue
        match = BGP_SUMMARY_LINE.match(line)
        if not match:
            continue
        neighbor, up_down, state_or_pfxrcd = match.groups()
        neighbors.append(
            {
                "neighbor": neighbor,
                "up_down": up_down,
                "state_or_pfxrcd": state_or_pfxrcd,
            }
        )
    return neighbors


def check_bgp_neighbor_state(neighbor: dict) -> str | None:
    state = neighbor["state_or_pfxrcd"]
    if state.isdigit():
        return None
    return (
        f"ALERT: BGP neighbor {neighbor['neighbor']} is in state {state!r} "
        f"(Up/Down: {neighbor['up_down']}) — session is not established"
    )


def has_best_path(output: str) -> bool:
    return "*>" in output


def ping_failed(output: str) -> bool:
    stripped = output.strip()
    if not stripped:
        return True
    if "Success rate is 0 percent" in output:
        return True
    if "!" not in output and "Success rate is 100 percent" not in output:
        return True
    return False


def monitor_device(entry: dict) -> str:
    name = entry.get("name", entry["hostname"])
    bgp_neighbors = entry.get("bgp_neighbors", [])
    buf = io.StringIO()

    with redirect_stdout(buf):
        print(f"\n{'=' * 60}")
        print(f"Device: {name} ({entry['hostname']})")
        print("=" * 60)

        try:
            with ConnectHandler(**device_params(entry)) as conn:
                conn.enable()

                print(f"\n--- {SUMMARY_CMD} ---\n")
                summary_output = conn.send_command(SUMMARY_CMD)
                print(summary_output)
                if is_empty_output(summary_output):
                    print("\n>>> ALERT: show bgp summary output is empty")
                else:
                    summary_neighbors = parse_bgp_summary(summary_output)
                    if not summary_neighbors:
                        print("\n>>> ALERT: no BGP neighbors found in summary output")
                    else:
                        print(
                            f"\n--- Parsed BGP neighbors ({len(summary_neighbors)}) ---"
                        )
                        for n in summary_neighbors:
                            print(
                                f"  Neighbor: {n['neighbor']}  |  "
                                f"Up/Down: {n['up_down']}  |  "
                                f"State/PfxRcd: {n['state_or_pfxrcd']}"
                            )
                            alert = check_bgp_neighbor_state(n)
                            if alert:
                                print(f"  >>> {alert}")

                print(f"\n--- {BGP_CMD} ---\n")
                bgp_output = conn.send_command(BGP_CMD, read_timeout=60)
                print(bgp_output)
                if not has_best_path(bgp_output):
                    print("\n>>> ALERT: no *> (best path) found in show bgp output")

                for neighbor_ip in bgp_neighbors:
                    ping_cmd = f"ping {neighbor_ip}"
                    print(f"\n--- {ping_cmd} ---\n")
                    ping_output = conn.send_command(ping_cmd)
                    print(ping_output)
                    if ping_failed(ping_output):
                        print(
                            f"\n>>> ALERT: ping to BGP neighbor {neighbor_ip} failed"
                        )

        except Exception as exc:
            print(f"ERROR: Failed to connect to {name}: {exc}")

    return buf.getvalue()


def main() -> int:
    if not DEVICES_FILE.exists():
        print(f"ERROR: {DEVICES_FILE} not found", file=sys.stderr)
        return 1

    devices = load_devices(DEVICES_FILE)
    if not devices:
        print("No devices defined in devices.yaml", file=sys.stderr)
        return 1

    print(f"Monitoring BGP on {len(devices)} device(s)...")

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(monitor_device, entry): entry for entry in devices}
        for future in as_completed(futures):
            entry = futures[future]
            try:
                print(future.result(), end="")
            except Exception as exc:
                name = entry.get("name", entry["hostname"])
                print(f"ERROR: {name} raised exception: {exc}", file=sys.stderr)

    print(f"\n{'=' * 60}")
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
