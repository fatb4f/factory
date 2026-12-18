package awareness

import "list"

#InterfaceArgument: "@interface"
#AdapterArgument:   "@adapter"

#CommandProbe: {
	argv: [string, ...string]
	timeoutSeconds: int & >=1 & <=5
	busName?:       string
}

#Services: {
	iwd:            "iwd.service"
	NetworkManager: "NetworkManager.service"
	networkd:       "systemd-networkd.service"
	resolved:       "systemd-resolved.service"
	wpa_supplicant: "wpa_supplicant.service"
	connman:        "connman.service"
	dhcpcd:         "dhcpcd.service"
	mullvad:        "mullvad-daemon.service"
}

manifest: {
	version: "network-awareness.probes/v1"
	profile: "A"
	tools: ["python3", "cue", "ip", "iwd", "iwctl", "iw", "ethtool", "systemctl", "busctl", "networkctl", "nmcli", "resolvectl", "systemd-detect-virt"]
	commands: {
		[string]: #CommandProbe & {timeoutSeconds: 3}
		environment: argv: ["systemd-detect-virt"]
		bus: argv: ["busctl", "--system", "--acquired", "--no-pager", "--no-legend", "list"]
		links: argv: ["ip", "-j", "-s", "-d", "link", "show"]
		addresses: argv: ["ip", "-j", "address", "show"]
		routes4: argv: ["ip", "-j", "-4", "route", "show", "table", "all"]
		routes6: argv: ["ip", "-j", "-6", "route", "show", "table", "all"]
		rules4: argv: ["ip", "-j", "-4", "rule", "show"]
		rules6: argv: ["ip", "-j", "-6", "rule", "show"]
		networkd: {
			busName: "org.freedesktop.network1"
			argv: ["networkctl", "--json=short", "--no-pager", "list"]
		}
		nm: {
			busName: "org.freedesktop.NetworkManager"
			argv: ["nmcli", "--terse", "--fields", "DEVICE,TYPE,STATE", "device", "status"]
		}
		station: {
			busName: "net.connman.iwd"
			argv: ["iwctl", "--dont-ask", "station", #InterfaceArgument, "show"]
		}
		adapter: {
			busName: "net.connman.iwd"
			argv: ["iwctl", "--dont-ask", "adapter", #AdapterArgument, "show"]
		}
		resolved: {
			busName: "org.freedesktop.resolve1"
			argv: ["resolvectl", "--json=short", "status"]
		}
		for name, unit in #Services {
			"service-\(name)": argv: ["systemctl", "show", "--no-pager", "--property=LoadState,ActiveState,UnitFileState", unit]
		}
	}
	files: {
		osRelease:  "/etc/os-release"
		model:      "/sys/class/dmi/id/product_name"
		vendor:     "/sys/class/dmi/id/sys_vendor"
		driver:     "/sys/class/net/@interface/device/driver"
		phy:        "/sys/class/net/@interface/phy80211"
		carrier:    "/sys/class/net/@interface/carrier"
		speed:      "/sys/class/net/@interface/speed"
		duplex:     "/sys/class/net/@interface/duplex"
		resolvConf: "/etc/resolv.conf"
	}
}

#ProbeID: or(list.Concat([
	[for id, _ in manifest.commands {id}],
	[for id, _ in manifest.files {id}],
	["runtime", "tools", "ownership"],
]))
