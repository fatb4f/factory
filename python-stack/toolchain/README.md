# Python Stack toolchain qualification

This slice evaluates CPython, CUE and their consumer dependency graphs on GNU/Linux x86-64. The [full modernization assessment](assessment/modern/README.md) contains the candidate lock, compatibility graph, migration trials and promotion decision. It emits a selection for review. Changing an active CI or Compute environment is a separate operation.

## Authority and dependency inventory

At Factory main `1682dfdcfb002b390dd56ce5a0559ed25560af0c` the following inputs belong to distinct owners.

| Owner or consumer | Inputs and compatibility constraints |
| --- | --- |
| [Contract validation](../../.github/workflows/contract-validation.yml) | Ubuntu 24.04, checkout v4 with full history for contracts, setup-cue v1.0.0 with CUE v0.16.1, setup-python v5 with Python 3.12. These action tags, image label and Python minor can resolve to different artifacts over time. |
| [Validation scripts](../../scripts/validate-contracts.sh) | Bash, Git including history, jq, awk, grep, GNU coreutils including sha256sum and mktemp, a writable temporary directory and Python subprocess support. The CI preparation also uses apt, pip and package indexes. |
| [IVAC](../../scripts/requirements-ivac-regulatory.txt) | Poppler's pdftotext 24.02.0 for the Gazette fixtures. Python pins are defusedxml 0.7.1, datamodel-code-generator 0.35.0, Pydantic 2.14.0, `ibis-framework[duckdb]==11.0.0`, duckdb 1.5.6, PyArrow 26.0.0 and Hypothesis 6.151.9. The qualification adapter exercises a wheel-only installation. |
| [Spaces](../../scripts/requirements-chatgpt-spaces.txt) | Pydantic 2.14.4, datamodel-code-generator 0.35.0, Black 26.10.1, isort 6.1.0 and Xonsh 0.25.0. Installed in its own environment because IVAC pins another Pydantic version. |
| [Native binding](../../runtime/native_binding.py) | The binding verifies the projection plan, CUE source digest and CPython major/minor derived from pinned API facts. Changing interpreter targets requires consumer requalification. |
| [Observatory](../../.github/workflows/observatory-validation.yml) | ubuntu-latest, full Git history, CUE v0.16.1, Python 3.12, Ibis 12.0.0, rich 15.0.0, setup-java v4 with Temurin 21 and curl to obtain Structurizr 2026.06.28. Its WAR presence check and separate rendering suite have their own qualification scope. |
| [Other workflows](../../.github/workflows) | Repository Policy, Gym and Cyber Incident Watch use ubuntu-latest, checkout v4 and setup-cue v1.0.0 with CUE v0.16.1. They also use runner utilities or Python where invoked. The watch uses upload-artifact v4. |
| [Compute](../../compute/contract.cue) | Proposed systemd user manager, s6/s6-rc, CPython, uv-prepared environments and an Xonsh adapter. These entries describe capabilities for ownership review under #326 and #340. Compute remains qualification-only at the inspected revision. |

[Python Stack](../contract.cue) supplies the shared compatibility vocabulary. The catalog in this directory proposes development-tool selection rules and composable profiles. IVAC owns extraction equivalence, consumer requirements retain their own pins, and Compute owns future lifecycle decisions subject to admission. The [upstream-monitor contract](../../contracts/workers/upstream-monitor/contract.cue) supplies the release-watch channel and source-observation schemas. Discovery is on demand. The [tracker](../../contracts/state/tracker.cue) and [issue procedure](../../.github/ISSUES/AGENTS.md) govern the implementation issues.

| State | Record |
| --- | --- |
| Declared | Catalog key, upstream, owner, policy and profile membership. A compatibility pin carries its requalification condition. |
| Observed | Timestamped upstream release observation, or a private executable inventory with lookup outcome. A failed PATH lookup leaves installation unresolved. |
| Resolved | Exact tool version, distributor, platform, archive URL and SHA-256. The CPython project identifies the stable version and Astral distributes the Linux archive. |
| Installed | Private executable path, executable digest and installation method for the extracted artifact. Keep machine paths and raw logs in the private run directory. |
| Qualified | A specific manifest, consumer requirements and locks, image and check receipts accepted against the reviewed discovery record. Qualification applies only to this profile and revision. |
| Active or retired | A consumer records its active manifest digest and prior selections under `#Selection` after activation. Replaying a previously reviewed projection reconstructs its inputs. |

## Run the matrix

Run from the repository root with Linux x86-64, Python 3.12 or later, bootstrap CUE, uv, Git and the utilities above. Provision pdftotext 24.02.0 through the existing consumer environment. Allow several GiB of private storage. Discovery and initial preparation require access to upstream release metadata, archives and the Python package index.

```sh
tools=python-stack/toolchain
run=$(mktemp -d "${TMPDIR:-/tmp}/factory-toolchain.XXXXXXXX")
revision=$(git rev-parse '1682dfdc^{commit}')
python3 "$tools/resolve.py" "$run/discovery.json"
python3 "$tools/prepare.py" "$run/discovery.json" "$run/archives"
for cell in baseline python cue combined; do
  python3 "$tools/qualify.py" "$cell" "$revision" \
    "$run/discovery.json" "$run/archives" "$run/$cell" || echo "$cell requires review"
done
python3 "$tools/inventory.py" "$run/baseline" > "$run/inventory.private.json"
```

To replay the recorded release selection, copy [the discovery record](assessment/discovery.json) to the private run directory in place of running discovery. Preparation verifies archive bytes against that record. Each cell checks out the same revision and uses uv to generate and sync separate hashed requirements locks. Keep the lockfiles with each receipt. A new online resolution can select a newer transitive release. To reproduce an existing environment, sync the retained lock using `uv pip sync --require-hashes --only-binary :all:` with the matching interpreter and wheels.

The baseline uses CPython 3.12.13 and CUE v0.16.1. The Python and CUE cells change one archive each. The combined cell changes both. An official runner can supply `--runner-inventory <reviewed-json>` with the image version, resolved action commit IDs, uv version and converter version. Action commit IDs require independent review against the hosted job record. The adapter checks the image, uv and Poppler observations. Local results report a blocked runner-provenance check.

The separate `resolve.py --development <output.json>` command resolves the latest published numeric stable releases of the development-only Python packages. On 2026-12-05 these were uv 0.13.13, Ruff 0.17.6, ty 1.2.0 and Xonsh 0.25.0. The [source distribution identities](assessment/development.json) can support a later compatibility trial. The historical matrix below isolates changes to CPython and CUE with the original consumer pins. The modernization matrix repeats each combination with a common freshly resolved dependency graph.

Each completed cell writes a manifest and a receipt. Per-check wall time includes environment preparation where applicable. Peak RSS is the maximum Linux wait4 child high-water mark in KiB, so parallel process memory and host-wide usage are outside that measurement. A skipped runner probe records zero. A setup failure before checks begin leaves an incomplete directory and requires a fresh output directory for retry.

## Measured qualification on 2026-12-05

The local runs used the main revision identified above and the [frozen release identities](assessment/discovery.json). The [matrix receipts](assessment/matrix.json) include the measured time, peak RSS and log digest for every check. Private source checkouts, raw logs and host inventory stay with the run.

| CPython | CUE | Contract suite | IVAC | Spaces |
| --- | --- | --- | --- | --- |
| 3.12.13 | v0.16.1 | Passed | Passed | Passed |
| 3.15.2 | v0.16.1 | Native binding requires its qualified CPython major/minor | No usable wheel for pinned DuckDB 1.5.6 | Pinned code generator rejects Python 3.15 |
| 3.12.13 | v0.18.0 | Upstream-monitor fixture expected an `offers.CA` diagnostic and received an unresolved disjunction | Generated row schema drifted | Generated schema and model drifted |
| 3.15.2 | v0.18.0 | Upstream-monitor diagnostic mismatch | DuckDB wheel resolution failed | Code generator rejected Python 3.15 |

The baseline took 82.2 s for contracts, 161.7 s for IVAC and 5.5 s for Spaces. Its largest measured child high-water mark was 291,028 KiB during the IVAC check. All four cells recorded hosted-runner provenance as blocked. The measured evidence therefore yields no promotion. Requalification requires consumer review of each compatibility failure and a run with reviewed hosted-runner provenance.

## Projection and review

Run `models.py <output.py>` with the consumer's pinned datamodel-code-generator and Pydantic environment to generate the manifest representation. CUE remains the validation authority. The four receipts, original requirement files, locks, runner inventories and logs stay available to the reviewer. The review record binds the source revision, discovery digest and all four receipt digests.

```sh
python3 "$tools/project.py" "$run" "$reviewed_record" > "$run/projection.json"
```

Use a review record from a trusted review process. Digest verification covers integrity and does not authenticate the reviewer. The command emits deterministic CI version inputs, archive identities for preparation and a manifest reference for Compute. It requires all checks to pass and rejects mixed inputs or changed evidence. The control to select an active version stays with the consuming workspace. Rollback uses the retained previous evidence and review record.

Ownership and follow-up are tracked in [#344](https://github.com/fatb4f/factory/issues/344), [#345](https://github.com/fatb4f/factory/issues/345), [#346](https://github.com/fatb4f/factory/issues/346) and [#347](https://github.com/fatb4f/factory/issues/347).
