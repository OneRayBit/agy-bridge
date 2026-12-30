# AGY Bridge

[简体中文](README.zh-CN.md)

**Let one AI write the code and ask another to review it in Antigravity.** On macOS, Codex, Claude Code or a script with permission to run local commands can use AGY Bridge to start a review in a specific Antigravity project. Open the conversation on your desktop, add a constraint, then let your coding assistant follow up using the same session ID.

> Choose what you can share with Antigravity. The caller supplies the question and relevant snippets. The bridge does not forward your entire chat. Use one writer at a time.

## Why this exists

A review that starts in a terminal can be hard to find a week later. AGY Bridge checks the project before sending the first question and asks the desktop app to refresh its sidebar afterward. You can open the review under that project, and the caller can read the original exchange.

| When | How to use it |
| --- | --- |
| Before implementation | Ask Antigravity which assumptions in a proposed design are most likely to fail. |
| After a fix | Send the revised snippet to the same reviewer and ask it to check each earlier finding. |
| When you need to step in | Add a business rule on the desktop. Once the reply finishes, have the coding assistant read the exchange before continuing. |

## Is it safe to retry a timed-out order?

```mermaid
sequenceDiagram
    participant C as Codex
    participant A as Antigravity
    actor U as Developer
    C->>A: Start a review via Bridge in Orders. What can go wrong on retry?
    A-->>C: A lost response after a successful order could lead to a duplicate
    U->>A: Add on desktop that the server supports idempotency keys
    A-->>U: Reuse the original key on every retry
    C->>A: Read the exchange and send the patch for a check on key generation
```

Codex edits the code in this example. Antigravity reviews the supplied text. Pass the first question directly to `create` to skip a setup exchange.

Independent community plugin with no affiliation with Google. Use the bundled skill or the CLI directly. No background service, startup hook or separate account is required.

## Before installing

- Use macOS, Python 3.9+ and the native Antigravity CLI with a signed-in personal account. The scripts use the Python standard library, `sandbox-exec`, `ps` and `lsof`.
- Register a single local folder in Antigravity. Use the default data location and one running desktop instance in Applications for creation and refresh. Optional sidebar verification needs Swift and existing macOS Accessibility permission.
- Tested with Antigravity App 2.43.1 and CLI 1.6.4. The bridge relies on local desktop service methods, storage layout and CLI flags that can change. After an upgrade, check a disposable project first.
- Use idle, top-level text sessions with one writer at a time. Vertex, multi-root projects, migration and tool-driven turns are outside the tested scope.

## Install from a local copy

Download [AGY Bridge 0.2.1](https://github.com/RayMoonCue/agy-bridge/releases/tag/v0.2.1) and unzip the plugin archive. In the directory containing `plugin.json`, inspect the scripts and confirm the native executable. If discovery fails, set `AGY_BRIDGE_CLI` to the absolute path of the native binary. Discovery skips shell wrappers.

```sh
bridge="$PWD/scripts/agy-bridge"
AGY="$("$bridge" native-cli)"
"$AGY" --version
"$AGY" plugin validate --strict .
"$AGY" plugin install "$PWD"
"$AGY" plugin list --json
```

In Antigravity, select the `agy-bridge` skill and ask it to check a project or session. The plugin does not change your shell profile. To install a standalone CLI as well, run `./scripts/install-cli --prefix "$HOME/.local"`. The installer refuses to overwrite an existing entry.

## Check a session without prompting a model

Run `"$bridge" projects` and set `project_id` and `folder` from the same result. Use the absolute folder path. Pick the existing session ID from the list and set `sid` before reading.

```sh
bridge_project() {
  "$bridge" --desktop "$project_id" --cwd "$folder" "$@"
}
bridge_project list
bridge_project read --session "$sid"
bridge_project refresh --session "$sid"
```

Refresh asks the desktop to load an existing session. HTTP success confirms that the request was accepted. To check the project heading and session link, expand the project and add `--verify-sidebar` to refresh. Look for `sidebar.matched=true`. An open chat pane may still show an older turn. Check the latest message before resuming in the desktop app.

**Model selection is separate from history.** In a test, the desktop sent a turn using Helium Medium. The CLI read that answer and continued the same conversation using Neon High. Check `read` → `effective` before sending if a model or thinking level matters. Stop if it is unknown or different. An existing session’s `send` does not change these settings.

## Create or continue

Only run these commands when you intend to send a message. Give each distinct action a fresh request ID made of 1–80 letters, digits, underscores or hyphens. Save the ID before sending.

```sh
create_id="$(uuidgen)"
printf '%s' "$first_task" | bridge_project create --title "$title" --message-stdin --request-id "$create_id"
bridge_project wait --request-id "$create_id" --timeout 90
```

Creation reserves an empty session, verifies its project, submits the first task once and requests a sidebar refresh. The reply is the result of that task. Save the returned `session` as `sid`. To select a model at creation, pass both `--model` and `--thought-level` with supported client values. Compare `requested`, `before_send` and `verified.effective`. These are client settings. The bridge cannot attest to upstream routing.

For a subsequent task on that same ID, use a separate request ID.

```sh
send_id="$(uuidgen)"
printf '%s' "$next_task" | bridge_project send --session "$sid" --message-stdin --request-id "$send_id"
bridge_project wait --request-id "$send_id" --timeout 90
```

If the result is uncertain, check the original receipt and read the session before doing anything else. Never retry with a fresh ID. An identical verified request returns its saved receipt. A conflicting or unresolved request stops. If the only issue is sidebar visibility, use `refresh` on the original session.

## Data and cost

- Direct CLI listing, reading, waiting and refreshing submit no model prompts. Creation and sending each submit one user turn. The host agent may consume additional tokens when invoking the skill. See `usage` when available.
- AGY handles sign-in and sends conversation context to the selected model service. Use only trusted projects. The plugin does not send telemetry to its author.
- The bridge reads the local project and session index, uses the native CLI for chat, and contacts the running desktop over loopback for titles and loading. Local service authentication stays in memory. The optional sidebar check reads accessibility elements without clicking.
- Private receipts can include replies, session identifiers, titles and request fingerprints. They live under `$AGY_BRIDGE_STATE_DIR/requests`, defaulting to `~/.local/state/agy-bridge/requests` unless `XDG_STATE_HOME` is set. Keep this directory private. Deduplication depends on using the same receipt directory.

## Remove

Run `"$AGY" plugin uninstall agy-bridge`. If you installed the standalone copy, run `./scripts/install-cli --prefix "$HOME/.local" --uninstall` from the source directory. Both operations leave session history and receipts in place.

## Support and license

[Report a problem on GitHub](https://github.com/RayMoonCue/agy-bridge/issues). Include the app and CLI versions, the command name and a sanitized error. Keep conversation history, receipts, IDs, credentials and personal paths private.

Released under the [MIT License](LICENSE).
