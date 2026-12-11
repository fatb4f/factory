"""Normalize kernel and service readouts into the baseline transport values."""

from collections import defaultdict
import ipaddress
import json
import re
import shlex

from probes import Unavailable

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
NM_UNESCAPE = re.compile(r"\\([:\\])")
NM_FIELD = r"((?:\\[:\\]|[^:\\])+)"
NM_DEVICE = re.compile(":".join((NM_FIELD,) * 3))
TUNNELS = {"tun", "wireguard", "xfrm", "ipip", "sit", "gre", "gretap", "ip6gre",
           "ip6gretap", "ip6tnl", "vti", "vti6", "vxlan", "geneve", "erspan", "l2tpeth"}


def present(value):
    if value is None or value == "":
        raise Unavailable("unknown", "not-exposed")
    return value


class Aliases:
    """Keep stable per-snapshot references without persisting a reverse map."""

    def __init__(self):
        self.ids = defaultdict(dict)

    def get(self, kind, raw):
        entries = self.ids[kind]
        return entries.setdefault(raw, f"{kind}-{len(entries) + 1}")

    def interface(self, name):
        return self.get("if", name)

    def address(self, raw):
        address, slash, prefix = raw.partition("/")
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        result = {"family": ip.version, "id": self.get(f"ip{ip.version}", str(ip))}
        if slash:
            length = int(prefix)
            if not 0 <= length <= ip.max_prefixlen:
                raise ValueError("invalid prefix length")
            result["prefix"] = length
        return result


def assignment(text, delimiter="="):
    return dict(line.split(delimiter, 1) for line in text.splitlines()
                if delimiter in line and not line.startswith("#"))


def distribution(text):
    fields = assignment(text)
    return " ".join(shlex.split(present(fields.get("ID"))))


def service(text):
    fields = assignment(text)
    active = fields["ActiveState"]
    load = fields["LoadState"]
    value = {"installed": load != "not-found", "running": active == "active",
             "active": active, "load": load}
    if fields.get("UnitFileState"):
        value["configuration"] = fields["UnitFileState"]
    present(active)
    present(load)
    return value


def records(value):
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError("expected a list of objects")
    return value


def route_rows(text, aliases):
    output = []
    for row in records(json.loads(text)):
        destination = row["dst"]
        item = {
            "destination": "default" if destination == "default" else aliases.address(destination),
            "table": str(row.get("table", "main")),
        }
        item.update({key: row[key] for key in ("metric", "protocol", "scope", "type") if key in row})
        for src, dst in (("gateway", "gateway"), ("prefsrc", "source")):
            if src in row:
                item[dst] = aliases.address(row[src])
        if "dev" in row:
            item["interface"] = aliases.interface(row["dev"])
        if "nexthops" in row:
            item["nexthops"] = []
            for hop in records(row["nexthops"]):
                next_hop = {key: hop[key] for key in ("weight",) if key in hop}
                if "dev" in hop:
                    next_hop["interface"] = aliases.interface(hop["dev"])
                if "gateway" in hop:
                    next_hop["gateway"] = aliases.address(hop["gateway"])
                item["nexthops"].append(next_hop)
        output.append(item)
    return output


def rule_rows(text, aliases):
    output = []
    handled = {"src", "dst", "table", "iif", "oif", "priority", "action", "fwmark", "fwmask",
               "suppress_prefixlength", "not"}
    other_selectors = {"uidrange", "ipproto", "sport", "dport", "goto", "l3mdev",
                       "tos", "dsfield", "protocol", "tun_id"}
    for row in records(json.loads(text)):
        item = {}
        for src, dst in (("src", "from"), ("dst", "to")):
            value = row.get(src, "all")
            item[dst] = "all" if value == "all" else aliases.address(value)
        for src, dst in (("table", "table"), ("fwmark", "mark"), ("fwmask", "mask")):
            if src in row:
                item[dst] = str(row[src])
        for src, dst in (("iif", "input"), ("oif", "output")):
            if src in row:
                item[dst] = aliases.interface(row[src])
        for src, dst in (("priority", "priority"), ("action", "action"),
                         ("suppress_prefixlength", "suppressPrefixLength"), ("not", "invert")):
            if src in row:
                item[dst] = row[src]
        if omitted := row.keys() - handled:
            item["otherSelectors"] = sorted((omitted & other_selectors) |
                                            ({"unrecognized"} if omitted - other_selectors else set()))
        output.append(item)
    return output


def link_value(row, aliases):
    value = {"type": row["link_type"], "state": row["operstate"], "mtu": row["mtu"]}
    if kind := row.get("linkinfo", {}).get("info_kind"):
        value["kind"] = kind
    if row.get("address") and row["link_type"] == "ether":
        value["mac"] = aliases.get("mac", row["address"].lower())
    return value


def counters(row):
    stats = present(row.get("stats64") or row.get("stats"))
    value = {
        "rxBytes": stats["rx"]["bytes"], "txBytes": stats["tx"]["bytes"],
        "rxPackets": stats["rx"]["packets"], "txPackets": stats["tx"]["packets"],
    }
    if any(type(count) is not int or count < 0 for count in value.values()):
        raise ValueError("invalid network counters")
    return value


def addresses(text, aliases):
    return {
        row["ifname"]: [aliases.address(f"{info['local']}/{info['prefixlen']}")
                        for info in records(row.get("addr_info", [])) if info["family"] in {"inet", "inet6"}]
        for row in records(json.loads(text))
    }


def network_manager(text):
    output = {}
    for line in text.splitlines():
        match = NM_DEVICE.fullmatch(line)
        if match is None:
            raise ValueError("invalid nmcli device status")
        name, _kind, state = (NM_UNESCAPE.sub(r"\1", value) for value in match.groups())
        output[name] = state
    return output


def networkd(text):
    return {
        row["Name"]: {"state": row["AdministrativeState"], "configured": bool(row.get("NetworkFile")),
                      "operational": row["OperationalState"]}
        for row in records(json.loads(text)["Interfaces"])
    }


def iwd_properties(text, heading):
    clean = ANSI.sub("", text)
    if heading not in clean:
        raise Unavailable("failed", "invalid-output")
    properties = {}
    for line in clean.splitlines():
        parts = re.split(r"\s{2,}", line.strip(), maxsplit=1)
        if len(parts) == 2:
            key, value = parts
            properties[key] = value
    return properties


def resolved(text, aliases):
    output = {}
    for row in records(json.loads(text)):
        name = row.get("ifname")
        domains = records(row.get("searchDomains", []))
        value = {
            "servers": [aliases.address(entry["addressString"]) for entry in records(row.get("servers", []))],
            "search": [aliases.get("domain", entry.get("name") or entry["domain"]) for entry in domains
                       if not entry.get("routeOnly")],
        }
        if any(entry.get("routeOnly") for entry in domains):
            value["routingDomains"] = [aliases.get("domain", entry.get("name") or entry["domain"])
                                       for entry in domains if entry.get("routeOnly")]
        if entry := row.get("currentServer"):
            value["current"] = aliases.address(entry["addressString"])
        if "fallbackServers" in row:
            value["fallback"] = [
                aliases.address(entry["addressString"]) for entry in records(row["fallbackServers"])
            ]
        for src, dst in (("defaultRoute", "defaultRoute"), ("dnssec", "dnssec"),
                         ("dnsOverTLS", "dnsOverTLS"), ("resolvConfMode", "mode")):
            if src in row:
                value[dst] = row[src]
        output[name] = value
    if None not in output:
        raise Unavailable("failed", "invalid-output")
    return output


def resolv_conf(text, aliases):
    options = defaultdict(list)
    for line in text.splitlines():
        parts = line.partition("#")[0].split()
        if len(parts) > 1:
            options[parts[0]].extend(parts[1:])
    return {"servers": [aliases.address(s) for s in options["nameserver"]],
            "search": [aliases.get("domain", s) for s in options["search"] or options["domain"]]}


def link_rows(text):
    rows = records(json.loads(text))
    if not all(
        isinstance(row["ifindex"], int) and isinstance(row["ifname"], str)
        and "link_type" in row for row in rows
    ):
        raise Unavailable("failed", "invalid-output")
    return rows
