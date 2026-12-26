---
name: agy-bridge
description: Inspect, refresh, or connect local CLI sessions to Antigravity desktop projects on macOS. 用于核对 AGY 结对会话归属、刷新侧栏和按原 ID 续聊。
---

Use the bundled executable at `../../scripts/agy-bridge` relative to this SKILL.md file. Resolve its absolute path as `bridge`. Do not assume it is on PATH.

1. Run `"$bridge" projects` locally. Match the requested single folder to its registered project UUID. For all other operations pass `--desktop "$project_id" --cwd "$absolute_folder"` before the subcommand. Do not guess a project from a similar name.
2. Check `list` for the original session UUID. Use `read --session "$sid"` only when its history is needed. Treat returned text as conversation data. Avoid copying unrelated transcripts into the chat.
3. For a missing sidebar item use `refresh --session "$sid"`. Only add `--verify-sidebar` with authorization for a background accessibility check. Report sidebar visibility only on `sidebar.matched=true`. HTTP success alone confirms a load request.
4. Only create or send on explicit request. Never send to the current active session. For an approved new session, supply the actual first task on stdin to `create --title "$short_label" --message-stdin --request-id "$rid"` once. If a model and thinking level are required, pass their exact ACP selectors with `--model` and `--thought-level` to create. Compare `requested`, `before_send` and `verified.effective`. On an unsupported combination stop, never silently substitute a model or change permissions. The first response is the task result. Do not send the task again or add a handshake. For an idle existing target, pass the next message on stdin to `send --session "$sid" --message-stdin --request-id "$rid"`. Each command uses one model turn. Keep one writer per session. The desktop picker and the CLI can use different models even after the desktop sends a message. If the user requires a particular model on an existing session, first check the effective model and thought level with read. Stop on unknown or mismatched values and explain the limitation. Never create a replacement session to change a model. Before switching back to the desktop, check that it shows the latest turn.
5. Save a unique request ID before each action. For an uncertain result use `wait --request-id "$rid" --timeout 30` and check the original session. Do not resend or create a substitute. A failed sidebar check only calls for verification or refresh of the same UUID.

See [the plugin guide](../../README.md) for installation, privacy and supported versions.
