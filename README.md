bgp_monitor

A lightweight Python tool for monitoring BGP sessions across a fleet of Cisco IOS routers. It connects to each device over SSH (via Netmiko), pulls BGP summary and route table output, pings configured BGP neighbors, and flags anything that looks wrong.

Features


Parallel device polling — checks all devices concurrently using a thread pool.
BGP summary parsing — parses show bgp summary output and reports each neighbor's Up/Down time and session state.
Neighbor state alerts — flags any BGP neighbor that isn't in an established state (i.e. State/PfxRcd isn't a numeric prefix count).
Route table sanity check — verifies show bgp output contains at least one best-path route (*>).
Reachability checks — pings each configured BGP neighbor IP and flags failures.
Simple YAML inventory — devices and their credentials/neighbors are defined in a single devices.yaml file.


Requirements


Python 3.10+
Dependencies listed in requirements.txt:

netmiko>=4.3.0
PyYAML>=6.0

Usage

Run the monitor from the project root:

bashpython monitor.py

For each device, the script prints:


Raw show bgp summary output, plus a parsed neighbor list with alerts for any non-established sessions.
Raw show bgp output, with an alert if no best-path routes are found.
Ping results for each configured BGP neighbor, with an alert on failure.


Example alert output:

ALERT: BGP neighbor 192.168.122.2 is in state 'Idle' (Up/Down: never) — session is not established

If a device is unreachable or authentication fails, the error is caught and reported per-device without stopping the rest of the run.


