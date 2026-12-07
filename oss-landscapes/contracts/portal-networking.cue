package landscapes

import (
	"list"
	"path"
	"strings"
	"time"
)

#PortalID: "portal-networking"

// Review lenses, not claims about current support or tested interoperability.
// The registration owns the URLs. WireGuard has two distinct upstream trees.
portalScope: {
	id: #PortalID
	projects: {
		portal: {name: "PORTAL", focus: "Historical OpenWrt/Tor design and obsolete dependencies"}
		openwrt: {name: "OpenWrt", focus: "ubus, UCI, firewall and package interfaces"}
		tor: {name: "Tor", focus: "C Tor control protocol, events and SOCKS"}
		arti: {name: "Arti", focus: "Arti RPC and SOCKS, independently of C Tor"}
		wireguard: {name: "WireGuard", focus: "wg userspace tools and Linux generic netlink UAPI"}
		modemmanager: {name: "ModemManager", focus: "D-Bus object model, signals and libmm-glib"}
		pyroute2: {name: "pyroute2", focus: "Python netlink APIs, message schemas and async compatibility"}
		stem: {name: "Stem", focus: "Python Tor controller, events and supported Python versions"}
	}
}

#PortalProjectID: or([for id, _ in portalScope.projects {id}])
#PortalText: string & =~"[^[:space:]]"
#PortalEvidence: #Evidence & {
	url:        string & =~"^https://[^/[:space:]]+/[^[:space:]]+$"
	observedAt: time.Time
}
#PortalSources: [#PortalEvidence, ...#PortalEvidence]
#PortalFinding: {
	summary:  #PortalText
	evidence: #PortalSources
}

// Keep the v1 snapshot intact. A complete review must identify each project
// exactly once, with separate evidence for support, security and interface risk.
#PortalReview: {
	snapshot: #Landscape & {
		id: #PortalID
		projects: [...{
			id:         #PortalProjectID
			name:       portalScope.projects[id].name
			repository: string
			if id != "wireguard" {
				_identity: id & strings.ToLower(path.Base(repository))
			}
			if id == "wireguard" {
				_identity: "wireguard-tools" & path.Base(repository)
			}
			developments: [...{evidence: #PortalSources}]
			compatibility: #Compatibility & {rationale: #PortalText, evidence: #PortalSources}
		}]
	}
	portal: {
		version: "1.0.0"
		projects: close({for key, _ in portalScope.projects {
			(key): {
				changes: [...("maintenance" | "security" | "interfaces" | "python")] & list.UniqueItems()
				if key == "wireguard" {
					linuxRepository: string & =~"/wireguard-linux$"
				}
				maintenance: {
					#PortalFinding
					if key == "portal" {status: "historical"}
					if key != "portal" {status: "active" | "limited" | "unmaintained" | "archived" | "unknown"}
				}
				security:     #PortalFinding
				interfaces:   #PortalFinding
				pythonImpact: #PortalText
			}
		}})
	}
	if snapshot.observedAt != "" {
		_coverage: [for key, _ in portalScope.projects {
			count: 1 & len([for p in snapshot.projects if p.id == key {p}])
		}]
	}
}
