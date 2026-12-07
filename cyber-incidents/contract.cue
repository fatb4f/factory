package cyberincidents

import domain "github.com/fatb4f/factory/contracts/projects/cyber-incidents:cyberincidents"

// Canonical project entrypoint. Acquisition and incident semantics remain in
// the existing domain package; the registered watch keeps its selected profile.
#Acquisition:    domain.#Acquisition
#IncidentBundle: domain.#IncidentBundle
watchStreams:    domain.watchStreams
