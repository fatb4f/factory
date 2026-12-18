# Network Awareness Pre-R0

Pre-R0 takes a one-shot, read-only inventory from the current Linux network
namespace. Run it as an ordinary user on the Arch Chromebook. CUE defines the
snapshot, allowed probes, and acceptance cases. Profile A is the reference
collector and uses Python's standard library with tools already on the host.

```sh
cd network-awareness
cue vet -c=false .
python3 -B -m unittest -v
mkdir -p local
python3 -B baseline.py --output local/baseline.json
cue vet -c -d '#Baseline' . local/baseline.json
```

The output path must be new. Omit `--output` for stdout. Python 3.9+ and a CUE
CLI compatible with the repository module are required. Missing optional
tools and services appear in the snapshot. Keep the snapshot under the ignored
`local/` directory. It aliases interface names, IPs, MACs, SSIDs and DNS domains
within each capture, retaining address families, prefix lengths and relationships.
Aliases have no persistent reverse map. The snapshot still contains hardware,
service, routing, signal and counter metadata.

## Capability matrix

| Area | Sources | What to expect |
| --- | --- | --- |
| Host and permissions | Python runtime, os-release, DMI sysfs, systemd-detect-virt | Distribution, kernel, architecture, platform, effective root status and probe-level access outcomes |
| Interfaces and wired links | iproute2, sysfs | Device types, driver, MTU, link/carrier state, Ethernet speed and duplex when exposed |
| Wi-Fi | iwd station and adapter status via iwctl | Current association, security, signal and advertised adapter modes or ciphers if exposed |
| Service and interface ownership | systemctl, networkctl, nmcli, iwd | Unit availability, runtime and enablement, plus separate association and IP management inferences |
| IP and routing | iproute2 | IPv4/IPv6 addresses, all visible route tables, multipath next hops and common routing-policy fields |
| DNS | systemd-resolved status, resolv.conf | Global and per-link resolver evidence, local resolver file and owner when identifiable |
| Tunnels and traffic | iproute2 | Recognized tunnel link kinds, route-to-link references and cumulative RX/TX bytes and packets |

## Observation semantics

- `known` means the probe returned a usable value, including an empty list or
  false. `unknown` means available evidence was inconclusive or omitted the field.
- `unsupported` means the required tool, service or interface capability was
  unavailable. `failed` means an attempted probe failed, timed out or produced
  unusable output. Each record identifies the source and the observation time.
- The collector infers roles from per-link evidence. An active unit by itself
  does not establish ownership. A NetworkManager device marked externally
  connected does not establish NetworkManager ownership. Competing evidence is
  recorded as unknown.
- Kernel and daemon reads are sequential. Links and associations may change
  during collection. Recognized tunnel devices and cumulative counters provide
  limited evidence of VPN activity. Policy selectors outside the normalized
  subset retain the selector category and omit the raw contents.
- Allowlisted subprocesses have bounded timeouts and closed stdin. The service
  probes check the acquired D-Bus names before querying, so absent daemons are
  skipped. This check and the query are separate operations. The CUE CLI loads
  and vets the data with registry access disabled.

## Tiers and R0 entry

| Stage | Function | Operation |
| --- | --- | --- |
| Pre-R0 | Inventory and explain what the host exposed | One-shot unprivileged CLI with a local, CUE-validated JSON file |
| Proposed R0 | Normalize and compare observations across captures and adapters | On-demand read-only capture, offline comparison and conformance tests |
| Later evaluation | Evaluate change detection and operational health | Define collection cadence, retention and privacy controls before any unattended execution |

R0 can build on Profile A by freezing versioned fixtures for connected and
disconnected Wi-Fi, external and managing NetworkManager devices, split DNS,
tunnels, and denied probes. Confirm the R0 field requirements for Wi-Fi
capabilities, DNS, routing-policy selectors and VPN signals. Validate fixture
and host snapshots against the same CUE contract.

Evaluate Profile B (pyroute2 and D-Bus) and Profile C (Nispor and iwdrs) behind
the same observation boundary in separate environments. Compare statuses,
normalized values, role evidence, and alias relationships while allowing
capture times, input ordering, and source provenance to differ. Before selecting
a generator, measure whether Python/Pydantic and Rust projections preserve CUE
unions, required and forbidden fields, numeric bounds, and source restrictions
on valid and invalid fixtures. Keep CUE validation as the acceptance gate.
Pre-R0 uses JSON-shaped Python values and has no generated bindings. Measure
coverage, dependencies, latency and timeout behavior before deciding on a
migration.
