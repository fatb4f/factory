# Law-first Review Desk

The shared reader opens on the Sequela Matrix. Choose a schedule, expand a unit
and an alternative, then open a linked passage. Closing the passage preserves
the selected unit. Collections Browser retains search, filters, related records
and embedded PDF viewing. Older `review-desk/1` packs show an explicit gap
and remain browsable. No role-specific case representation is generated.

## Local walkthrough

Use Python 3.12 with `scripts/requirements-ivac-regulatory.txt`, CUE 0.16.1 and
Node 22.5 or later. From this directory run

```sh
npm run offline
```

Open `dist/Review-Desk.html` in a browser. It contains only the invented case
and public Gazette text. Switch snapshots to browse the initial 2021 publication.
The 48 Schedule I leaves and 12 Schedule II titles are source navigation only.
The directory does not infer class boundaries, injury ratings, incorporation
of other regimes, current law or case applicability.

## Input and authority

The trusted caller supplies `scripts/ivac_review_desk.py::project` with a
`#DeskReview`, independent `Scope` (including the digest of the exact authorized
input and allowed link IDs), and original, page-text and legal-source bindings
as in `ivac_workbench.verify`. Construct the scope from an authorized snapshot
manifest. Never derive permissions from a submitted document. Only the public
test fixture constructs a scope from its own input. A review is a single
snapshot projection. A supplement receives a new identity and retains its
predecessor. The caller must independently authorize disclosure of the complete
result, including statements, actor references and explanations.

The adapter validates CUE, verifies citations, uses the existing generated
workbench rows and joins ordered links to passages through Factory analytics IR,
Ibis and DuckDB. The test generates and round-trips the desk edge transport
through JSON Schema and Pydantic in a temporary directory. Use exact Decimal
values for rates. Serialize decimals as strings for browser display.

Each assessed path consumes an independently authored regulatory qualification.
All required criteria must have checked support for that path. Unresolved
contradictions, missing evidence and missing professional or legal selections
prevent a candidate. Reported classes remain documentary statements.
A separate explicit selection exercises arithmetic under an invented fixture
rule only. No real monetary policy is admitted. A candidate cannot trigger an
award or change a decision.

## Verification and release

From the repository root run `python scripts/test_ivac_review_desk.py` in the
IVAC integration environment. From this directory run

```sh
npm run build
node gp/build.mjs gp.example.test https://owner.example.test dist/gateway.mjs
node gp/check.mjs dist/gateway.mjs
npm run offline
# Optional browser check with Playwright available to Node
CHROMIUM=/usr/bin/chromium node tests/browser.cjs
```

The app baseline comes from the recovered owner Site source at revision
`cb333ec681826eca7287fcd166064b53e00f071f` in the separate #256 worktree.
The GP gateway is provisional. The host must enforce authenticated identity
headers and the selected snapshot grant. The browser and Worker check pack
shape and references, not the truth or provenance of imported results.
Keep private records, packs, bindings and credentials outside Git. Production
parity (#257), authorized case assembly, reviewed applicability and monetary
rules are separate release requirements. No hosting manifest is included.
