package awareness

import "time"

#Text:      string & !=""
#Interface: string & =~"^if-[1-9][0-9]*$"
#Address: {
	family:  4 | 6
	id:      string & =~"^ip[46]-[1-9][0-9]*$"
	id:      =~"^ip\(family)-"
	prefix?: int & >=0
	if family == 4 {prefix?: <=32}
	if family == 6 {prefix?: <=128}
}
#Route: {
	destination: "default" | #Address
	table:       #Text
	interface?:  #Interface
	gateway?:    #Address
	source?:     #Address
	type?:       #Text
	protocol?:   #Text
	scope?:      #Text
	metric?:     uint
	nexthops?: [...{
		interface?: #Interface
		gateway?:   #Address
		weight?:    uint
	}]
}
#Selector: "all" | #Address
#Rule: {
	priority?:             uint
	from:                  #Selector
	to:                    #Selector
	table?:                #Text
	action?:               #Text
	input?:                #Interface
	output?:               #Interface
	mark?:                 #Text
	mask?:                 #Text
	suppressPrefixLength?: uint
	invert?:               bool
	otherSelectors?: [...string]
}
#Resolver: {
	servers: [...#Address]
	search: [...string & =~"^domain-[1-9][0-9]*$"]
	routingDomains?: [...string & =~"^domain-[1-9][0-9]*$"]
	current?:      #Address
	defaultRoute?: bool
	fallback?: [...#Address]
	dnssec?:     #Text
	dnsOverTLS?: #Text
	mode?:       #Text
}

#Values: {
	host: {kernel: #Text, arch: #Text, privileged: bool}
	distribution: #Text
	model:        #Text
	vendor:       #Text
	environment:  #Text
	tool:         bool
	service: {installed: bool, running: bool, active: #Text, load: #Text, configuration?: #Text}
	linkInventory: [...#Interface]
	link: {type: #Text, state: #Text, mtu: uint, kind?: #Text, mac?: string & =~"^mac-[1-9][0-9]*$"}
	driver:    #Text
	wireless:  bool
	carrier:   bool
	speedMbps: uint
	duplex:    "full" | "half"
	counters: {rxBytes: uint, txBytes: uint, rxPackets: uint, txPackets: uint}
	addresses: [...#Address]
	routes: [...#Route]
	rules: [...#Rule]
	networkd: {state: #Text, configured: bool, operational: #Text}
	networkManager: #Text
	stationState:   #Text
	ssid:           string & =~"^ssid-[1-9][0-9]*$"
	bssid:          string & =~"^mac-[1-9][0-9]*$"
	security:       #Text
	signalDBm:      int
	wifiModes: [...#Text]
	wifiCiphers: [...#Text]
	tunnel: {detected: false} | {detected: true, kind: #Text, txBytes?: uint, rxBytes?: uint}
	dns:              #Resolver
	resolvConfOwner:  "systemd-resolved" | "NetworkManager" | "other"
	associationOwner: "iwd" | "NetworkManager"
	ipOwner:          "systemd-networkd" | "NetworkManager"
}

#Sources: {
	host:             "runtime"
	distribution:     "osRelease"
	model:            "model"
	vendor:           "vendor"
	environment:      "environment"
	tool:             "tools"
	service:          =~"^service-"
	linkInventory:    "links"
	link:             "links"
	driver:           "driver"
	wireless:         "phy"
	carrier:          "carrier"
	speedMbps:        "speed"
	duplex:           "duplex"
	counters:         "links"
	addresses:        "addresses"
	routes:           "routes4" | "routes6"
	rules:            "rules4" | "rules6"
	networkd:         "networkd"
	networkManager:   "nm"
	stationState:     "station"
	ssid:             "station"
	bssid:            "station"
	security:         "station"
	signalDBm:        "station"
	wifiModes:        "adapter"
	wifiCiphers:      "adapter"
	tunnel:           "links"
	dns:              "resolved" | "resolvConf"
	resolvConfOwner:  "resolvConf"
	associationOwner: "ownership"
	ipOwner:          "ownership"
}

#Observation: {
	kind: or([for name, _ in #Values {name}])
	subject: "host" | #Interface | =~"^(tool|service):[a-zA-Z0-9_-]+$"
	probe:   #ProbeID & #Sources[kind]
	at:      time.Time
	status:  "known" | "unknown" | "unsupported" | "failed"
	evidence?: [...#ProbeID]
	if kind == "associationOwner" {
		subject: #Interface
		evidence!: ["station", "nm"] | ["nm", "station"]
	}
	if kind == "ipOwner" {
		subject: #Interface
		evidence!: ["networkd", "nm"] | ["nm", "networkd"]
	}
	if status == "known" {
		value!:  #Values[kind]
		reason?: _|_
	}
	if status != "known" {
		value?:  _|_
		reason!: "missing-tool" | "not-running" | "permission-denied" | "timeout" |
			"command-error" | "unreadable" | "invalid-output" | "unavailable" |
			"not-exposed" | "not-applicable" | "insufficient-evidence" |
			"conflicting-evidence" | "service-status-unavailable"
	}
}

#Baseline: {
	version:      "network-awareness.baseline/v1"
	probeVersion: manifest.version
	profile:      manifest.profile
	collectedAt:  time.Time
	observations: [#Observation, ...#Observation]
}
