# Desktop settings preview

Use this public fixture to review the different destinations for Factory
guidance. The contract in [contract.cue](contract.cue) binds
`desktopSettings.compute` to the current `admission` and `domain`. Its
`preview-only` mode stays fixed across admission changes. This exercise
provides no evidence that a desktop client loaded a setting.

## Run from the repository root

Have CUE OSS 0.18.0, uv 0.13.13 and a local Python 3.11 or later on PATH.
The script has no third-party dependencies. Its adjacent uv script lock keeps
this workflow independent of workspace membership and the IVAC environment.

```sh
uv run --locked --offline --no-python-downloads --no-config compute/activate_desktop.py
```

The command prints a fresh temporary directory after validation and rendering
succeed. It disables the CUE registry and uses one JSON snapshot for all native
exports. Review the nine files there. No output path comes from a client setting.
Discard the directory after review. Do not install the examples over existing files.

| Contract fragment | What to review |
| --- | --- |
| [Instructions](desktop-instructions.cue) | `chatgpt-account.md` and `chatgpt-project.md` are distinct hosted text fields. `codex-personal.md` and `codex-repository.md` are snippets for the selected machine and the checkout. Check for an applicable `AGENTS.override.md` before interpreting either. |
| [Configuration and worktrees](desktop-configuration.cue) | `codex-user.toml` exercises user defaults including a sample review model. `codex-project.toml` exercises a trusted project override. Check actual model availability and configuration precedence separately. Inspect app-generated setup under the project's `.codex/`. The worktree directory belongs to the repository host. Verify the root, retention and cleanup controls in the app. |
| [Reviews](desktop-reviews.cue) | `review-plugin.md` targets **Review with Codex**. `review-rules.md` is a section for the applicable repository `AGENTS.md`. Review delivery, the local model and hosted GitHub triggers are separate controls. |
| [Domain contract](contract.cue) | `desktop-settings.json` records scopes, symbolic paths, proposed snippets and verification steps. `undocumented` means the cited docs do not establish the backing store or synchronization behavior. |

## Verify the projection

Inspect any selection directly with [CUE export](https://cuelang.org/docs/reference/command/cue-help-export/).

```sh
cue export ./compute -e desktopSettings --out json
cue export ./compute -e desktopSettings.instructions.codex.preview.value --out text
cue export ./compute -e desktopSettings.configuration.user.preview.value --out toml
```

For a repeatability check, keep the first directory, run the same command
again and compare both complete trees. The example uses a shell variable for
each printed path.

```sh
first=$(uv run --locked --offline --no-python-downloads --no-config compute/activate_desktop.py) &&
second=$(uv run --locked --offline --no-python-downloads --no-config compute/activate_desktop.py) &&
git diff --no-index --exit-code -- "$first" "$second"
```

Exit 0 means byte agreement. Exit 1 from Git reports a difference, including
removed artifacts or missing fields that CUE could supply during unification.
Keep a reviewed first directory to detect changed intent on later runs.
Run `python -m pytest -q compute/tests` with pytest 8.4.2 and the admission
baseline available. The tests parse TOML independently, check scope and
destination constraints and compare exports with the current package.

## Source boundaries

- [ChatGPT instructions](https://help.openai.com/en/articles/8096356-chatgpt-custom-instructions)
  and [hosted projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)
  describe account and project scope.
- [Desktop personalization](https://learn.chatgpt.com/docs/reference/settings),
  [instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
  and [configuration layers](https://learn.chatgpt.com/docs/config-file/config-basic)
  describe machine and repository guidance. `$CODEX_HOME` defaults to `~/.codex`.
- [Local environments](https://learn.chatgpt.com/docs/environments/local-environment)
  and [worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)
  describe project setup and managed directories.
- [Developer settings](https://learn.chatgpt.com/docs/developer-settings),
  [code review](https://learn.chatgpt.com/docs/code-review) and
  [GitHub reviews](https://learn.chatgpt.com/docs/third-party/github)
  distinguish the review surfaces. UI labels may vary by client version.
