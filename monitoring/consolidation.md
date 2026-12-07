# Monitoring catalog and consolidation

## Authority and scope

The [catalog contract](../contracts/architecture/monitoring-catalog.cue) owns
navigation, inventory coverage and lifecycle review constraints. The constrained
[root instance](../monitoring.cue) reads [registry.cue](../registry.cue) directly.
The generated [index](README.md) and [JSON](catalog.json) are projections.

Factory is the root; Monitoring is its navigation branch; OSS Landscapes is one
leaf alongside the other monitors. A leaf may refer to several research topics,
source repositories and reports without becoming a separate scheduler or
changing an existing domain's semantic ownership.

The catalog covers every registered task by mapping it to a monitoring leaf or
giving an explicit exclusion reason. Its task configurations are evaluated from
the registry each time. An enabled registry entry, a hosted automation's enabled
state, a completed run and a synchronized Page are four different observations.
Current hosted execution is deliberately unobserved in the public projection.

Both Cyber leaves share daily observation and a Monday TTP evidence review. OSS Landscapes uses one weekly upstream-monitor
task. Each [scope registration](oss-landscapes/schedule.json) contributes to
the task through the [CUE instance](../landscape-schedule.cue). The public
registration folders are task inputs. The project home stays at the repository
root. Follow the [intake procedure](../oss-landscapes/AGENTS.md#monitoring-integration)
for new reviews. The Python OSS profile, analytics taxonomy and compendium have
separate tracker acceptance criteria; the research instructions do not complete
those implementations.

## Surface inventory

Account inventory belongs in a private, source-anchored snapshot. Record surface
kind, canonical identity, observed title, parent identity where supported,
revision, access and audience, source locator, acquisition time, enumeration
method, cursor exhaustion, errors and unread branches. Keep source identities
separate from logical catalog IDs; matching display names are not identity.

Use separate coverage records for ChatGPT Projects, Spaces, Pages, conversations,
automations, repository objects and issues. A complete repository task inventory
does not establish complete account or conversation coverage. Search results,
sidebar entries and prior chat recollections are bounded discovery evidence.

[ChatGPT Projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)
and [Space Pages](https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt)
are distinct surfaces. Pages can nest; that capability does not establish
nested Projects, a cross-Project merge API or complete chat enumeration. Moving
content requires checking
[sharing and inherited access](https://help.openai.com/en/articles/20001544-chatgpt-space-sharing-data-and-controls).
Project deletion is irreversible. Record current tool capability and exact
operation receipts separately from the desired navigation.

Private identities, conversation contents, Page bindings, account automation
configuration and receipts stay outside this public repository. Do not copy
private data into catalog strings, test fixtures or generated outputs.

## Reconciliation procedure

1. Read current main, the catalog, registry and relevant narrow contracts.
2. Exhaust the available listings; preserve coverage gaps and blocked surfaces.
3. Compare candidate duplicates by content, unique requirements, source lineage,
   links, comments, history and unresolved work. Age, matching titles or a paused
   schedule alone cannot establish obsolescence.
4. Select a canonical destination and create a reviewable disposition with
   evidence. Preserve source references and distinct facts. A proposal remains
   a proposal until a supported operation succeeds.
5. Before an archive or deletion, establish complete coverage for the affected
   scope, verified supersession, retained content, a destination, and applicable
   authorization. CUE records these declarations; the executor must verify the
   referenced evidence and any access-change preview independently.
6. Apply only the separately authorized operation using supported native tools.
   Preserve histories and immutable repository run bundles. Reversible archival
   is preferable when it meets the user's goal.
7. Read back the destination and retained history before advancing migration
   state. An accepted request, timeout or partial result is not completion.
   Keep original operation identities when checking uncertain outcomes.

Catalog lifecycle records concern logical repository leaves and use public
repository evidence. Private native-resource moves need their own private
records. There is no lifecycle executor in this catalog. The existing
[Spaces R0 adapter](../spaces/README.md) still produces reviewed
offline previews/plans only; native supervised organization is a separate
authorized workflow.

## Implementation and validation

`python3 scripts/project_monitoring_catalog.py` evaluates CUE, verifies referenced
repository paths, and deterministically generates JSON and Markdown.
`--check` detects drift without writing. Python renders the validated result;
it does not maintain another domain schema.

`python3 monitoring/tests/check_catalog.py` checks valid declarations and
adversarial inputs: wrong hierarchy, identity collisions, dangling task or
destination references, wrong task authority/procedure, unmapped/excluded
overlap, incomplete enumeration, invented observed execution and unsupported
destructive dispositions. Synthetic evidence URLs demonstrate shape validation,
not authentication or authorization.

`scripts/validate-contracts.sh` includes this gate and validates the OSS landscape
and shared Python-stack CUE packages. Preserve the intentionally tested
`.agents/workers/upstream-monitor/AGENTS.md` compatibility pointer and all
historical run directories.

