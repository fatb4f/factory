"""Collect and validate a sanitized Pre-R0 snapshot."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys

import adapters
from probes import LocalProbes, Unavailable, load_manifest, validate_snapshot


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def observed_error(status, reason):
    raise Unavailable(status, reason)


class Snapshot:
    def __init__(self, probes, now):
        self.probes = probes
        self.now = now
        self.aliases = adapters.Aliases()
        self.document = {
            "version": "network-awareness.baseline/v1",
            "probeVersion": probes.manifest["version"],
            "profile": probes.manifest["profile"],
            "collectedAt": now(),
            "observations": [],
        }

    def attempt(self, fn):
        try:
            return {"status": "known", "value": fn(), "at": self.now()}
        except Unavailable as exc:
            return {"status": exc.status, "reason": exc.reason, "at": self.now()}
        except (ValueError, KeyError, AttributeError, TypeError, IndexError):
            return {"status": "failed", "reason": "invalid-output", "at": self.now()}

    def add(self, kind, probe, *, read=None, subject="host", source=None, evidence=None):
        if source is None:
            source = self.attempt(read)
        record = {"kind": kind, "probe": probe, "subject": subject, **source}
        if evidence is not None:
            record["evidence"] = evidence
        self.document["observations"].append(record)
        return record

    def from_source(self, kind, probe, subject, source, transform):
        def read():
            if source["status"] != "known":
                observed_error(source["status"], source["reason"])
            return transform(source["value"])
        return self.add(kind, probe, subject=subject, read=read)

    def host(self):
        self.add("host", "runtime", read=lambda: {
            "kernel": platform.release(), "arch": platform.machine(), "privileged": os.geteuid() == 0,
        })
        self.add("distribution", "osRelease", read=lambda: adapters.distribution(
            self.probes.read("osRelease")))
        for field in ("model", "vendor"):
            self.add(field, field, read=lambda: adapters.present(self.probes.read(field)))
        self.add("environment", "environment", read=lambda: adapters.present(
            self.probes.command("environment").strip()))
        for tool in sorted(self.probes.manifest["tools"]):
            self.add("tool", "tools", subject=f"tool:{tool}",
                     read=lambda: self.probes.tool_present(tool))
        for probe in sorted(self.probes.manifest["commands"]):
            if probe.startswith("service-"):
                self.add("service", probe, subject="service:" + probe.removeprefix("service-"),
                         read=lambda: adapters.service(self.probes.command(probe)))

    def kernel(self):
        links = self.attempt(lambda: adapters.link_rows(self.probes.command("links")))
        if links["status"] != "known":
            self.add("linkInventory", "links", source=links)
        else:
            links["value"].sort(key=lambda row: row["ifindex"])
            self.add("linkInventory", "links", read=lambda: [
                self.aliases.interface(row["ifname"]) for row in links["value"]
            ])
        addresses = self.attempt(lambda: adapters.addresses(
            self.probes.command("addresses"), self.aliases))
        if addresses["status"] != "known":
            self.add("addresses", "addresses", source=addresses)
        for suffix in ("4", "6"):
            for kind, parser in (("routes", adapters.route_rows), ("rules", adapters.rule_rows)):
                probe = kind + suffix
                self.add(kind, probe, read=lambda: parser(self.probes.command(probe), self.aliases))
        return links.get("value", []), addresses

    def dns(self, links):
        self.add("resolvConfOwner", "resolvConf", read=self.probes.resolver_owner)
        self.add("dns", "resolvConf", read=lambda: adapters.resolv_conf(
            self.probes.read("resolvConf"), self.aliases))
        resolved = self.attempt(lambda: adapters.resolved(
            self.probes.command("resolved"), self.aliases))
        self.from_source("dns", "resolved", "host", resolved, lambda value: value[None])
        for row in links:
            name = row["ifname"]
            self.from_source("dns", "resolved", self.aliases.interface(name), resolved,
                             lambda values: adapters.present(values.get(name)))

    def interfaces(self, links, addresses):
        networkd = self.attempt(lambda: adapters.networkd(self.probes.command("networkd")))
        nm = self.attempt(lambda: adapters.network_manager(self.probes.command("nm")))
        phy_cache = {}
        for name in addresses.get("value", {}):
            self.from_source("addresses", "addresses", self.aliases.interface(name), addresses,
                             lambda values: values[name])
        for row in links:
            name = row["ifname"]
            subject = self.aliases.interface(name)
            self.add("link", "links", subject=subject, read=lambda: adapters.link_value(
                row, self.aliases))
            stats = self.add("counters", "links", subject=subject, read=lambda: adapters.counters(row))
            if name not in addresses.get("value", {}):
                self.from_source("addresses", "addresses", subject, addresses,
                                 lambda values: adapters.present(values.get(name)))
            self.add("driver", "driver", subject=subject,
                     read=lambda: self.probes.read("driver", name, link=True))

            phy = self.attempt(lambda: self.probes.read("phy", name, link=True))
            if phy["status"] == "known" or phy.get("reason") == "unavailable":
                self.add("wireless", "phy", subject=subject, read=lambda: phy["status"] == "known")
            else:
                self.add("wireless", "phy", subject=subject, source=phy)
            self.add("carrier", "carrier", subject=subject, read=lambda: {
                "0": False, "1": True,
            }[self.probes.read("carrier", name)])
            if row["link_type"] == "ether" and phy.get("reason") == "unavailable":
                self.add("speedMbps", "speed", subject=subject, read=lambda: self.wired_speed(name))
                self.add("duplex", "duplex", subject=subject, read=lambda: self.wired_duplex(name))

            kind = row.get("linkinfo", {}).get("info_kind")
            tunnel = {"detected": kind in adapters.TUNNELS}
            if tunnel["detected"]:
                tunnel["kind"] = kind
                tunnel.update({k: v for k, v in stats.get("value", {}).items() if k.endswith("Bytes")})
            self.add("tunnel", "links", subject=subject, read=lambda: tunnel)

            nd = self.from_source("networkd", "networkd", subject, networkd,
                                  lambda value: adapters.present(value.get(name)))
            nm_device = self.from_source("networkManager", "nm", subject, nm,
                                         lambda value: adapters.present(value.get(name)))
            station = self.wifi(name, subject, phy["value"], phy_cache) if phy["status"] == "known" else None
            self.ownership(subject, nd, nm_device, station)

    def wired_speed(self, name):
        speed = int(self.probes.read("speed", name))
        if speed < 0:
            observed_error("unknown", "not-exposed")
        return speed

    def wired_duplex(self, name):
        duplex = self.probes.read("duplex", name)
        if duplex not in ("full", "half"):
            observed_error("unknown", "not-exposed")
        return duplex

    def wifi(self, name, subject, phy, phy_cache):
        station = self.attempt(lambda: adapters.iwd_properties(
            self.probes.command("station", name), "Station:"))
        state = self.from_source("stationState", "station", subject, station,
                                 lambda value: adapters.present(value.get("State")))
        for kind, key, transform in (
            ("ssid", "Connected network", lambda raw: self.aliases.get("ssid", raw)),
            ("bssid", "ConnectedBss", lambda raw: self.aliases.get("mac", raw.lower())),
            ("security", "Security", str),
            ("signalDBm", "RSSI", lambda raw: int(raw.split()[0])),
        ):
            self.from_source(kind, "station", subject, station,
                             lambda values: transform(adapters.present(values.get(key))))
        if phy not in phy_cache:
            phy_cache[phy] = self.attempt(lambda: adapters.iwd_properties(
                self.probes.command("adapter", phy), "Adapter:"))
        for kind, key in (("wifiModes", "SupportedModes"), ("wifiCiphers", "SupportedCiphers")):
            self.from_source(kind, "adapter", subject, phy_cache[phy],
                             lambda values: adapters.present(values.get(key)).split())
        return state

    def ownership(self, subject, nd, nm, station):
        nm_managing = nm.get("value") == "connected"
        nd_state = nd.get("value", {})
        nd_managing = nd_state.get("state") == "configured" and nd_state["configured"]

        def decision(candidates, missing):
            if len(candidates) > 1:
                observed_error("unknown", "conflicting-evidence")
            if candidates and not missing:
                return candidates[0]
            observed_error("unknown", "insufficient-evidence")

        managers = []
        if nd_managing:
            managers.append("systemd-networkd")
        if nm_managing:
            managers.append("NetworkManager")
        self.add("ipOwner", "ownership", subject=subject, evidence=["networkd", "nm"],
                 read=lambda: decision(managers, any(record["status"] in ("failed", "unknown")
                                                     for record in (nd, nm))))

        if station is None:
            return
        managers = []
        if station.get("value") == "connected":
            managers.append("iwd")
        if nm_managing:
            managers.append("NetworkManager")
        self.add("associationOwner", "ownership", subject=subject, evidence=["station", "nm"],
                 read=lambda: decision(managers, any(record["status"] in ("failed", "unknown")
                                                     for record in (station, nm))))

    def collect(self):
        self.host()
        links, addresses = self.kernel()
        self.interfaces(links, addresses)
        self.dns(links)
        return self.document


def encode(snapshot):
    return json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="create a new JSON file instead of writing to stdout")
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("run as an ordinary user")
    data = encode(Snapshot(LocalProbes(load_manifest()), utc_now).collect())
    validate_snapshot(data)
    if args.output is None:
        sys.stdout.write(data)
    else:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(data)


if __name__ == "__main__":
    main()
