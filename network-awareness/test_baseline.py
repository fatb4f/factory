"""Offline acceptance tests for the Pre-R0 contract and collector."""

import json
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

import adapters
from baseline import Snapshot, encode
from probes import LocalProbes, Unavailable, cue, load_manifest, validate_snapshot

NOW = "2026-01-01T00:00:00Z"
DEVICE = "wlan-test"
SSID = "fixture wifi"
MAC = "02:00:00:00:00:01"
ADDRESS = "192.0.2.12"
GATEWAY = "192.0.2.1"
DNS = "192.0.2.53"
DOMAIN = "example.invalid"


def manifest():
    return load_manifest()


class FixtureProbes:
    def __init__(self):
        self.manifest = manifest()
        self.responses = {
            "environment": "none",
            "links": json.dumps([{
                "ifindex": 2, "ifname": DEVICE, "link_type": "ether", "address": MAC,
                "operstate": "UP", "mtu": 1500, "stats64": {
                    "rx": {"bytes": 1, "packets": 1}, "tx": {"bytes": 2, "packets": 1},
                },
            }]),
            "addresses": json.dumps([{"ifname": DEVICE, "addr_info": [
                {"family": "inet", "local": ADDRESS, "prefixlen": 24},
            ]}]),
            "routes4": json.dumps([{"dst": "default", "dev": DEVICE, "gateway": GATEWAY}]),
            "routes6": "[]",
            "rules4": '[{"priority": 0, "src": "all", "table": "local"}]',
            "rules6": "[]",
            "networkd": json.dumps({"Interfaces": [{
                "Name": DEVICE, "AdministrativeState": "configured",
                "NetworkFile": "fixture", "OperationalState": "routable",
            }]}),
            "nm": f"{DEVICE}:wifi:unmanaged",
            "station": (
                f"Station: {DEVICE}\n State  connected\n Connected network  {SSID}\n"
                f" ConnectedBss  {MAC}\n Security  WPA3-Personal\n RSSI  -60 dBm\n"
            ),
            "adapter": "Adapter: phy0\n SupportedModes  station ap\n",
            "resolved": json.dumps([
                {"resolvConfMode": "stub"},
                {"ifname": DEVICE, "servers": [{"addressString": DNS}],
                 "searchDomains": [{"name": DOMAIN}, {"name": ".", "routeOnly": True}]},
            ]),
        }
        self.files = {"osRelease": "ID=arch", "driver": "fixture-driver", "phy": "phy0",
                      "carrier": "1", "resolvConf": f"nameserver {DNS}\nsearch {DOMAIN}"}

    def command(self, probe, argument=None):
        if probe.startswith("service-"):
            return "LoadState=loaded\nActiveState=active\nUnitFileState=enabled"
        result = self.responses[probe]
        if isinstance(result, Unavailable):
            raise result
        return result

    def read(self, probe, argument=None, link=False):
        if probe not in self.files:
            raise Unavailable("unsupported", "unavailable")
        return self.files[probe]

    def resolver_owner(self):
        return "systemd-resolved"

    def tool_present(self, tool):
        return tool != "iw"


class ContractTests(unittest.TestCase):
    def test_cue_acceptance(self):
        for fixture in json.loads(cue("export", ".", "-e", "acceptance")):
            with self.subTest(fixture=fixture["name"]):
                document = encode(fixture["document"])
                if fixture["valid"]:
                    validate_snapshot(document)
                else:
                    with self.assertRaises(SystemExit):
                        validate_snapshot(document)


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = manifest()

    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        self.probes = LocalProbes(self.spec, execute=self.runner, which=lambda name: f"/bin/{name}")

    def assert_unavailable(self, status, reason, probe, *args):
        with self.assertRaises(Unavailable) as exc:
            self.probes.command(probe, *args)
        self.assertEqual((exc.exception.status, exc.exception.reason), (status, reason))

    def test_read_only_command_allowlist(self):
        expected = {
            "environment": "systemd-detect-virt",
            "bus": "busctl --system --acquired --no-pager --no-legend list",
            "links": "ip -j -s -d link show",
            "addresses": "ip -j address show",
            "routes4": "ip -j -4 route show table all",
            "routes6": "ip -j -6 route show table all",
            "rules4": "ip -j -4 rule show",
            "rules6": "ip -j -6 rule show",
            "networkd": "networkctl --json=short --no-pager list",
            "nm": "nmcli --terse --fields DEVICE,TYPE,STATE device status",
            "station": "iwctl --dont-ask station @interface show",
            "adapter": "iwctl --dont-ask adapter @adapter show",
            "resolved": "resolvectl --json=short status",
        }
        units = {
            "iwd": "iwd", "NetworkManager": "NetworkManager", "networkd": "systemd-networkd",
            "resolved": "systemd-resolved", "wpa_supplicant": "wpa_supplicant",
            "connman": "connman", "dhcpcd": "dhcpcd", "mullvad": "mullvad-daemon",
        }
        for service, unit in units.items():
            expected[f"service-{service}"] = (
                f"systemctl show --no-pager --property=LoadState,ActiveState,UnitFileState {unit}.service"
            )
        self.assertEqual({name: entry["argv"] for name, entry in self.spec["commands"].items()},
                         {name: shlex.split(argv) for name, argv in expected.items()})
        for name, argument in (("connect", "wlan0"), ("station", "--help"),
                               ("station", "wlan0;id"), ("adapter", "../phy0"), ("links", "wlan0")):
            with self.subTest(name=name, argument=argument):
                self.assert_unavailable("unsupported", "not-applicable", name, argument)
        self.runner.assert_not_called()

    def test_missing_command(self):
        self.probes.which = lambda _: None
        self.assert_unavailable("unsupported", "missing-tool", "links")
        self.runner.assert_not_called()

    def test_timeout_and_bounded_execution(self):
        self.runner.side_effect = subprocess.TimeoutExpired("ip", 3)
        self.assert_unavailable("failed", "timeout", "links")
        args, kwargs = self.runner.call_args
        self.assertEqual(args, (["/bin/ip", "-j", "-s", "-d", "link", "show"],))
        self.assertEqual(kwargs["timeout"], self.spec["commands"]["links"]["timeoutSeconds"])
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertFalse(kwargs.get("shell", False))

    def test_permission_denied(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "Operation not permitted")
        self.assert_unavailable("failed", "permission-denied", "links")
        self.runner.side_effect = PermissionError
        self.assert_unavailable("failed", "permission-denied", "links")

    def test_unowned_or_unverifiable_bus(self):
        self.assert_unavailable("unsupported", "not-running", "station", "wlan0")
        self.runner.assert_called_once()
        self.assertEqual(self.runner.call_args.args[0][0], "/bin/busctl")
        self.runner.reset_mock()
        self.runner.side_effect = PermissionError
        self.assert_unavailable("unknown", "service-status-unavailable", "station", "wlan0")
        self.runner.assert_called_once()

    def test_resolver_link_classification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "resolv.conf"
            probes = LocalProbes({"files": {"resolvConf": str(path)}})
            with self.assertRaises(Unavailable) as exc:
                probes.resolver_owner()
            self.assertEqual(exc.exception.status, "unsupported")
            path.write_text("nameserver 192.0.2.53\n")
            self.assertEqual(probes.resolver_owner(), "other")


class SnapshotTests(unittest.TestCase):
    def collect(self, probes):
        self.snapshot = Snapshot(probes, lambda: NOW).collect()
        validate_snapshot(encode(self.snapshot))
        return self.snapshot

    def find(self, kind, probe=None):
        return next(record for record in self.snapshot["observations"]
                    if record["kind"] == kind and (probe is None or record["probe"] == probe))

    def test_deterministic_sanitized_snapshot_with_provenance(self):
        first = encode(self.collect(FixtureProbes()))
        self.assertEqual(first, encode(self.collect(FixtureProbes())))
        for identifier in (DEVICE, SSID, MAC, ADDRESS, GATEWAY, DNS, DOMAIN):
            self.assertNotIn(identifier, first)
        self.assertEqual(self.find("addresses")["subject"], "if-1")
        self.assertEqual(self.find("routes", "routes4")["value"][0]["interface"], "if-1")
        self.assertEqual(self.find("bssid")["value"], self.find("link")["value"]["mac"])
        self.assertEqual(self.find("associationOwner")["value"], "iwd")
        owner = self.find("ipOwner")
        self.assertEqual(owner["value"], "systemd-networkd")
        for probe in owner["evidence"]:
            self.assertTrue(any(record["probe"] == probe and record["subject"] == owner["subject"]
                                for record in self.snapshot["observations"]))
        for record in self.snapshot["observations"]:
            self.assertEqual(record["at"], NOW)

    def test_partial_failures_preserve_other_observations(self):
        probes = FixtureProbes()
        probes.responses.update({
            "links": Unavailable("failed", "permission-denied"),
            "routes6": Unavailable("failed", "timeout"),
            "resolved": Unavailable("unsupported", "missing-tool"),
            "rules6": "{}",
        })
        self.collect(probes)
        self.assertEqual(self.find("linkInventory")["reason"], "permission-denied")
        self.assertEqual(self.find("addresses")["value"][0]["family"], 4)
        self.assertEqual(self.find("routes", "routes4")["status"], "known")
        self.assertEqual(self.find("routes", "routes6")["reason"], "timeout")
        self.assertEqual(self.find("rules", "rules6")["reason"], "invalid-output")
        self.assertEqual(self.find("dns", "resolved")["reason"], "missing-tool")
        self.assertEqual(self.find("dns", "resolvConf")["status"], "known")

    def test_conflicting_ownership(self):
        probes = FixtureProbes()
        probes.responses["nm"] = f"{DEVICE}:wifi:connected"
        self.collect(probes)
        for kind in ("associationOwner", "ipOwner"):
            self.assertEqual(self.find(kind)["reason"], "conflicting-evidence")

    def test_nmcli_unequivocal_escaped_fields(self):
        self.assertEqual(adapters.network_manager(r"tap\:0\\test:tun:connected"),
                         {r"tap:0\test": "connected"})
        with self.assertRaises(ValueError):
            adapters.network_manager("tap:0:tun:connected")


if __name__ == "__main__":
    unittest.main()
