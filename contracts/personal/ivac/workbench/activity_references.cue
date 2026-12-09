package ivacworkbench

// General comparators for eliciting a functional history. Only Annex I
// examples carry unit IDs. Other schemes retain their own scope and cannot
// create a new evidence edge or select a class by topic similarity.
publishedActivityReferences: #ActivityReferences & {
	sources: {
		regulation: {
			title: "LégisQuébec · Règlement d’application de la LAPVIC, P-9.2.1, r. 1"
			url:   "https://www.legisquebec.gouv.qc.ca/fr/document/rc/P-9.2.1%2C%20r.%201"
		}
		grips: {
			title: "Gazette officielle du Québec · Décret 1266-2021, 29 septembre 2021, annexe I"
			url:   "https://www.publicationsduquebec.gouv.qc.ca/fileadmin/gazette/pdf_encrypte/gaz_entiere/2139-F.pdf#page=234"
		}
		supervision: {
			title: "Gazette officielle du Québec · Décret 1266-2021, 29 septembre 2021, annexe VIII"
			url:   "https://www.publicationsduquebec.gouv.qc.ca/fileadmin/gazette/pdf_encrypte/gaz_entiere/2139-F.pdf#page=323"
		}
		macHand: {
			title: "Université McGill · MacHAND Performance Assessment, forme courte franco-canadienne, 2024"
			url:   "https://www.mcgill.ca/spot/files/spot/mpa-sf_fr_nov_8_2024_final_0.pdf#page=11"
		}
		caregiving: {
			title: "Gouvernement du Québec · Reconnaître les personnes proches aidantes"
			url:   "https://www.quebec.ca/famille-et-soutien-aux-personnes/personne-proche-aidante/reconnaitre-personnes-proches-aidantes"
		}
		judgment: {
			title: "Agence du revenu du Canada · Fonctions mentales et crédit d’impôt pour personnes handicapées"
			url:   "https://www.canada.ca/fr/agence-revenu/services/impot/particuliers/segments/deductions-credits-impot-personnes-handicapees/credit-impot-personnes-handicapees/admissible-ciph/fonctions-mentales.html"
		}
		iadl: {
			title: "Vancouver Coastal Health · Échelle des activités instrumentales de Lawton et Brody"
			url:   "https://www.vch.ca/sites/default/files/import/documents/ReAct-Lawton-Brody-IADL-Scale.pdf#page=1"
		}
		pembQol: {
			title: "PEmb-QoL · Questionnaire français sur la qualité de vie après une embolie pulmonaire"
			url:   "https://static-content.springer.com/esm/art%3A10.1186%2Fs12955-014-0174-4/MediaObjects/12955_2014_174_MOESM1_ESM.pdf#page=3"
		}
		adaptation: {
			title: "IVAC · Directive 3.2 sur la réadaptation physique"
			url:   "https://www.ivac.qc.ca/a-propos/Documents/3-2-aide-financiere-readaptation-physique.pdf#page=6"
		}
		moving: {
			title: "IVAC · Directive 3.3 sur la réinsertion sociale"
			url:   "https://www.ivac.qc.ca/a-propos/Documents/3-3-aide-financiere-reinsertion-sociale.pdf#page=2"
		}
	}
	examples: {
		manualGrips: {
			sourceID: "grips"
			locator:  "Annexe I, unités 14.1 et 14.2, tableau A, p. 5914–5915"
			topic:    "hand"
			scope:    "annex-I"
			example:  "Décrire séparément pour chaque main la prise d’un trombone, la tenue d’un stylo, le maniement d’une clé et le guidage d’un tournevis. Préciser toute compensation."
			units: ["14.1", "14.2"]
			use: "reference-only"
		}
		manualPrecision: {
			sourceID: "macHand"
			locator:  "Épreuves 4 et 5, PDF p. 11–12"
			topic:    "hand"
			scope:    "external"
			example:  "Ramasser de petites pièces une à une, les garder dans la main et manipuler des boutons de tailles différentes."
			units: []
			use: "reference-only"
		}
		planning: {
			sourceID: "regulation"
			locator:  "Annexe I, unité 1, classes 3 et 4, exemples cognitifs"
			topic:    "routine"
			scope:    "annex-I"
			example:  "Distinguer une décision complexe de la planification des repas, de l’entretien ou des achats. Décrire quand une aide peut se justifier et quand elle devient nécessaire."
			units: ["1"]
			use: "reference-only"
		}
		schedule: {
			sourceID: "supervision"
			locator:  "Annexe VIII, grille pour adultes, § 3.4, orientation temporelle, p. 6003"
			topic:    "routine"
			scope:    "home-assistance"
			example:  "Suivre le déroulement de la journée et se présenter à un rendez-vous à l’heure prévue."
			units: []
			use: "reference-only"
		}
		accompaniment: {
			sourceID: "caregiving"
			locator:  "Type de soutien, soutien émotionnel ou moral"
			topic:    "routine"
			scope:    "external"
			example:  "Préciser si un proche accompagne la personne aux rendez-vous ou l’aide à examiner une décision importante."
			units: []
			use: "reference-only"
		}
		familiarPlaces: {
			sourceID: "supervision"
			locator:  "Annexe VIII, grille pour adultes, § 3.4, orientation spatiale, p. 6003"
			topic:    "orientation"
			scope:    "home-assistance"
			example:  "Retrouver son chemin dans son quartier ou se repérer dans son domicile."
			units: []
			use: "reference-only"
		}
		financialJudgment: {
			sourceID: "supervision"
			locator:  "Annexe VIII, grille pour adultes, § 3.4, contact avec la réalité, p. 6003"
			topic:    "finance"
			scope:    "home-assistance"
			example:  "Évaluer les conséquences d’une décision financière et choisir à temps une solution sûre."
			units: []
			use: "reference-only"
		}
		exploitationRisk: {
			sourceID: "judgment"
			locator:  "Fonctions mentales nécessaires aux activités de la vie courante, jugement"
			topic:    "finance"
			scope:    "external"
			example:  "Repérer une situation où une autre personne pourrait profiter de sa vulnérabilité."
			units: []
			use: "reference-only"
		}
		transactions: {
			sourceID: "iadl"
			locator:  "Rubrique Ability to handle finances"
			topic:    "finance"
			scope:    "external"
			example:  "Distinguer les petits achats autonomes des opérations bancaires ou des engagements importants qui exigent une aide."
			units: []
			use: "reference-only"
		}
		medicationManagement: {
			sourceID: "iadl"
			locator:  "Rubrique Responsibility for own medication"
			topic:    "meds"
			scope:    "external"
			example:  "Distinguer une prise autonome à la bonne heure, des doses préparées à l’avance par un tiers et le besoin de rappels."
			units: []
			use: "reference-only"
		}
		medicationHelp: {
			sourceID: "caregiving"
			locator:  "Type de soutien, soins"
			topic:    "meds"
			scope:    "external"
			example:  "Décrire la participation d’un proche à la prise des médicaments ou aux soins."
			units: []
			use: "reference-only"
		}
		impulseControl: {
			sourceID: "supervision"
			locator:  "Annexe VIII, grille pour adultes, § 3.4, contrôle de soi, p. 6003"
			topic:    "safety"
			scope:    "home-assistance"
			example:  "Pouvoir interrompre un geste impulsif pour éviter un danger pour soi ou pour autrui."
			units: []
			use: "reference-only"
		}
		walkingEffort: {
			sourceID: "regulation"
			locator:  "Annexe I, unité 20, critères respiratoires de marche, classes 3 et 5"
			topic:    "breath"
			scope:    "annex-I"
			example:  "Décrire un essoufflement persistant en montée ou un arrêt imposé par le souffle sur terrain plat. Préciser l’allure et la distance habituelles."
			units: ["20"]
			use: "reference-only"
		}
		pulmonaryTasks: {
			sourceID: "pembQol"
			locator:  "Questions 4.f à 4.m et 5.a à 5.d, PDF p. 3"
			topic:    "breath"
			scope:    "external"
			example:  "Comparer un étage à plusieurs, le port des courses, les trajets à pied, la toilette et l’habillage. Relever les activités écourtées ou plus exigeantes au cours des quatre dernières semaines."
			units: []
			use: "reference-only"
		}
		temporaryScope: {
			sourceID: "regulation"
			locator:  "Article 28, premier alinéa et paragraphes 1° et 2°"
			topic:    "breath"
			scope:    "annex-II"
			example:  "L’évaluation temporaire vise les atteintes liées à l’infraction en l’absence de séquelles permanentes ouvrant droit à la somme forfaitaire. Seule la cote la plus élevée de chaque titre est retenue."
			units: []
			use: "reference-only"
		}
		pulmonaryComplications: {
			ratings: {
				textDigest: "sha256:bb4b3f8a0e2a531b3e8061cf9642c8b8462327934cf64a8e16c6a58eb087b862"
				offsets: ["907627", "908155"]
			}
			sourceID: "regulation"
			locator:  "Annexe II, titre XII, Complications, entrées pulmonaires et article 28, par. 2°"
			topic:    "breath"
			scope:    "annex-II"
			example:  "L’embolie et l’insuffisance pulmonaires figurent sous un même titre. Leurs cotes ne se cumulent pas et les tâches quotidiennes ne reçoivent pas de points distincts."
			units: []
			use: "reference-only"
		}
		adaptedHome: {
			sourceID: "regulation"
			locator:  "Articles 123 et 124 et article 125, par. 2°"
			topic:    "housing"
			scope:    "relocation"
			example:  "Préciser quelles limitations physiques ou psychiques liées à l’atteinte rendent nécessaire le départ du domicile principal vers un logement mieux adapté."
			units: []
			use: "reference-only"
		}
		homeAccess: {
			sourceID: "adaptation"
			locator:  "Directive 3.2, § 4.1 et 4.2, p. 6"
			topic:    "housing"
			scope:    "relocation"
			example:  "En cas d’atteinte physique grave et permanente, documenter l’autonomie à l’entrée et à la sortie du logement. Si l’adaptation ne convient pas, un déménagement peut être autorisé sous conditions."
			units: []
			use: "reference-only"
		}
		movingAuthorization: {
			sourceID: "moving"
			locator:  "Directive 3.3, § 2 et 3.1.1, p. 1–2"
			topic:    "housing"
			scope:    "relocation"
			example:  "Documenter la nécessité du déménagement et le lien avec l’atteinte. Vérifier l’autorisation préalable et les justificatifs exigés pour les frais."
			units: []
			use: "reference-only"
		}
	}
}
