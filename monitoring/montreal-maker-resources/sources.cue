package montrealmakerresources

watch: #Watch & {
	providers: {
		lespacemaker: {
			name: "LESPACEMAKER"
			kind: "makerspace"
			sources: [
				{url: "https://www.lespacemaker.com/fr/calendriers/", kind: "calendar", authority: "organizer"},
				{url: "https://www.lespacemaker.com/en/", kind: "announcements", authority: "organizer"},
				{url: "https://www.lespacemaker.com/fr/visites-des-ateliers/", kind: "access", authority: "organizer"},
				{url: "https://www.lespacemaker.com/fr/abonnement/", kind: "access", authority: "organizer"},
				{url: "https://www.lespacemaker.com/fr/reparathon/", kind: "announcements", authority: "organizer"},
			]
		}
		foulab: {
			name: "Foulab"
			kind: "hackerspace"
			sources: [
				{url: "https://foulab.org/", kind: "announcements", authority: "organizer"},
				{url: "https://foulab.org/calendar/", kind: "calendar", authority: "organizer"},
				{url: "https://foulab.org/location/", kind: "access", authority: "organizer"},
			]
		}
		"repair-cafe-montreal": {
			name: "Repair Café Montréal"
			kind: "repair-network"
			sources: [{url: "https://www.repaircafemtl.com/agenda", kind: "calendar", authority: "organizer"}]
		}
		"benny-fab": {
			name: "Benny Fab"
			kind: "library-fab-lab"
			sources: [{url: "https://montreal.ca/lieux/benny-fab", kind: "calendar", authority: "municipality"}]
		}
		"fabricatheque-du-sud-ouest": {
			name: "Fabricathèque du Sud-Ouest"
			kind: "library-fab-lab"
			sources: [{url: "https://montreal.ca/lieux/fabricatheque-du-sud-ouest", kind: "calendar", authority: "municipality"}]
		}
		"les-affutes": {
			name: "Les Affûtés"
			kind: "workshop-provider"
			sources: [{url: "https://www.les-affutes.ca/", kind: "announcements", authority: "organizer"}]
		}
	}
}
