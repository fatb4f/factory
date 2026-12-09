# ChatGPT Spaces integration

Factory owns the source, template definition, and copy policy. A ChatGPT Space
Page is a downstream representation. R0 generates a Markdown preview and a
reviewable JSON handoff from a pinned GitHub commit. It can compare a proposed
projection against Page observations, but has no Spaces write transport,
automatic template registration, or scheduled job.

## Authority and layout

| Path | Responsibility |
| --- | --- |
| [CUE contract](contract.cue) | Source, template, destination, copy policy, evidence and wire schemas |
| [Factory registry](../registry.cue) | Discovers the project and its agent instructions. No task is registered |
| [Generated types](generated/) | JSON Schema and Pydantic models, derived from CUE |
| [Python adapters](adapters.py) | Pinned local Git reads, literal Markdown projection, three-way plan |
| [Xonsh commands](../scripts/spaces.xsh) | Generate, validate, discover, preview, reconcile and test |
| [Agent procedure](AGENTS.md) | Read-only probes, content admission and reviewed handoff |
| [Capability evidence](docs/capabilities.md) | What was observed, documented, exposed, or remains unverified |
| [Roadmap](docs/roadmap.md) | R0 checks and qualification gates for remote work |

Spaces has one top-level home containing its canonical CUE contract, root agent
procedure, implementation, generated types and qualification fixtures.
`registry.cue` retains the stable `projects.chatgpt-spaces` identity and discovers
a thin [.agents dispatcher](.agents/AGENTS.md) that points to the root procedure.
The shared Xonsh scripts remain command entrypoints. Existing
[Engineering POCs](../projects/engineering-pocs/) and the
[semantic runtime generator](../scripts/generate_semantic_runtime_types.py)
retain their own current locations and authority.

## Run it

Use Python 3.15.3, Git, and CUE v0.18.0 (matching Factory CI). From the checkout:

```sh
python3 python-stack/project_to_toml.py check spaces
uv sync --locked --project spaces --python 3.15.3
. spaces/.venv/bin/activate

xonsh --no-rc -D SHELL_TYPE=none scripts/spaces.xsh discover \
  --probe spaces/fixtures/probe.json
xonsh --no-rc -D SHELL_TYPE=none scripts/spaces.xsh validate \
  spaces/fixtures/projection.json
xonsh --no-rc -D SHELL_TYPE=none scripts/spaces.xsh project \
  spaces/fixtures/projection.json --checkout .
xonsh --no-rc -D SHELL_TYPE=none scripts/validate-chatgpt-spaces.xsh
```

The preview fixture refers to a historical Factory commit. Use a checkout that
contains the exact object, or substitute a separately reviewed full commit SHA
and matching paths. The adapter checks the clone's declared GitHub origin and
reads committed, regular UTF-8 Git blobs only. It never fetches, reads the
working tree for content, executes source files, or resolves a moving ref.

To track a GitHub URL, record its `owner/repo` and intended paths, then resolve
the trusted ref to a full SHA outside this tool on each run. The immutable
GitHub links in the handoff identify what was read. Don’t feed an arbitrary URL
to a transport or treat linking it in Space as enabling updates.

## Review a plan

An unbound preview is suitable for reviewing a template or a new page layout.
For an existing Page, bind exact `spaceId` and `pageId` and set
`policy.admitCopyToTarget` only after checking source and destination audiences.
That flag permits planning, not delivery.

Provide two `#PageState` JSON documents with
`apiVersion: "factory.chatgpt-spaces.page-state/v1"`, the exact target object, an
opaque nonempty `revision`, and a `managed` array of `{id, digest}` records.
The baseline is the last **readback-confirmed** managed state. The observation
must come from a fresh read with a known logical section-to-block mapping.
Each digest is `sha256:` plus SHA-256 of the exact UTF-8 managed Markdown text
(including the fence, without a trailing newline after the closing fence).
Do not use connector block hashes as these logical digests. For first binding,
manually verify the exact managed blocks before recording a baseline. There is
no automatic bootstrap or migration of managed IDs.

```sh
xonsh --no-rc -D SHELL_TYPE=none scripts/spaces.xsh reconcile projection.json \
  --checkout /path/to/verified/clone --baseline baseline.json --observed observed.json
```

| Observation | Decision |
| --- | --- |
| Observed digest matches desired | Unchanged for that section, even if the source SHA advanced |
| Observed matches baseline and desired differs | Propose a replacement for that section |
| Both differ from observed, or the managed ID sets differ | Block the entire batch |
| Target mismatch, invalid input, unavailable source | Error. No write or baseline advancement |

Successful plans and previews exit 0. A conflict emits a plan with no
replacements and exits 1. Errors exit 2. Plans never apply themselves. They
carry a revision and expected digests as review evidence, not a connector CAS.
Human headings in previews are scaffolding only. Reconciliation never proposes
replacing those headings, titles, comments, non-managed content, or templates.
If you change template structure or native block mappings, review the change
as a migration rather than forcing the plan.

After changing CUE, run `xonsh --no-rc -D SHELL_TYPE=none scripts/spaces.xsh generate`
and commit both generated outputs. CUE is always evaluated before reading a
wire document. JSON Schema and Pydantic are useful projections, not substitutes
for CUE-specific constraints such as distinct section IDs and safe paths.
