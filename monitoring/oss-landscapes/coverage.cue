@extern(embed)

package coverage

import (
	"strings"
	oss "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_oss_landscapes:ossmonitor"
)

// The directory records ARE the task inputs. No second hand-maintained list.
_records: _ @embed(glob=*/registration.json)
_records: [string]: oss.#Registration
landscapes: {
	for path, record in _records {
		(strings.TrimSuffix(path, "/registration.json")): record
	}
}
