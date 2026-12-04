# Capability evidence and boundaries

Verified on 2026-12-04 UTC. Keep product documentation, native capability
exposure, current-account observations and Factory integration qualification
separate. `discover` joins CUE evidence with an optional, redacted read probe.
It does not contact Spaces or convert a probe result into permission to write.

| Level | Findings |
| --- | --- |
| Observed in this ChatGPT Work session | List Spaces returned an accessible item with a root Page ID. The metadata-only Page read succeeded. Template search succeeded with zero returned items. No content or account identifiers were retained in Git. |
| Documented by OpenAI | Page creation, nesting, editing, collaboration and template-based creation. Eligible Pages and Slides can update from connected apps. GitHub permits live reads, and supported Work tasks can respond to GitHub PR activity. |
| Exposed by ChatGPT Work, not mutation-tested | Native Page create/edit operations, save-as-template and copy-template operations, automation attachment, and Dot coordinator assignment. Availability and access may vary by account, workspace or runtime. |
| Unverified for Factory | External Python/CI authentication or a supported Spaces write API, unattended writes, private repo access from a scheduled runner, a verified GitHub PR-to-Page delivery, direct-push or arbitrary path events, canonical native block round trips, and stable native template migration. |

A successful GitHub webhook does not qualify downstream Page access. A
successful Space read does not qualify editing, scheduling, or template
creation. Connecting GitHub does not create a synchronized repository index.
Sharing a Page can make copied material visible to readers who lack access to
the original GitHub repository. A native template copy is distinct from the
version-controlled definition and does not establish an update link to it.

No external API URL, auth mechanism, private service credentials, or
undocumented native endpoint is assumed. The Git adapter trusts the
operator-selected clone and SHA. Matching the configured `origin` is an
identity check, not signature verification or proof of GitHub branch ancestry.

## Sources

- [Getting started with Space](https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt)
- [Space sharing and inherited permissions](https://help.openai.com/en/articles/20001544-chatgpt-space-sharing-data-and-controls)
- [ChatGPT release notes for connected-app updates and PR webhooks](https://help.openai.com/en/articles/6825453-chatgpt-release-notes)
- [GitHub connector behavior and permissions](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt)
- [CUE and JSON Schema](https://cuelang.org/docs/concept/how-cue-works-with-json-schema/)
