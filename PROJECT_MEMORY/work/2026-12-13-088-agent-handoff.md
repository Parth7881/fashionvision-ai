# 13 December 2026 · Request 088 · Codex and Claude Code in VS Code

The owner asked whether a single request could cover planning, coding and review. The proposal uses Codex as coordinator. An authorised local process invokes [Claude Code in print mode](https://code.claude.com/docs/en/headless) for one scoped change, returns structured results and lets Codex inspect the diff and tests. Limit follow-ups, time and spend. Use an isolated copy containing only approved source, without private transcripts, secrets or real fitting data. Let only one agent edit at a time.

Local CLI binaries and both extension packages were present. Claude CLI reported no saved login from this shell. No login, generation, plugin installation, external code transfer or automation was performed. A first live call remains untested.

The [OpenAI plugin](https://github.com/openai/codex-plugin-cc) starts from Claude Code. The [community bridge](https://github.com/hex1n/cc-plugin-codex#platform-support) lists Windows writes as unsupported. Both READMEs were checked via GitHub. [Claude MCP serve](https://code.claude.com/docs/en/mcp#use-claude-code-as-an-mcp-server) exposes tools. A model-driven coding turn can be invoked separately with the CLI.

## TUMHARA KAAM

Only if proceeding, check `claude auth status --text` in the VS Code terminal. If signed out and choosing Console API billing, use `claude auth login --console` and complete the browser sign-in privately. Agree on what can go to Claude and the spending limit before a live task.
