# Security standards

The [Monday OSS monitor](../oss-landscapes/schedule.json) reviews these five
scopes once each. Their registration files own source URLs and request history.
This leaf groups those inputs for defensive review.

| Scope | Version to check |
| --- | --- |
| [MITRE](mitre/) | ATT&CK dataset |
| [NIST](nist/) | OSCAL model |
| [OWASP](owasp/) | ASVS edition |
| [OASIS Open](oasis-open/) | STIX JSON schemas |
| [MISP](misp/) | Format specifications |

Read public release, pending and advisory records only. Record a published
version in the release observation when available, the exact source revision
in `head_commit` when known, and evidence locators. Keep missing versions
unknown. Never infer deployment, exposure, attribution or applicability from
a release. Do not query installations, gather personal records or run probes.
