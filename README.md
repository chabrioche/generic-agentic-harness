<div align="center">

# Generic Agentic Harness

**Coding agents that ask before they act.**

[![CI](https://img.shields.io/github/actions/workflow/status/chabrioche/generic-agentic-harness/ci.yml?branch=main&style=flat-square&label=CI&labelColor=24292f)](https://github.com/chabrioche/generic-agentic-harness/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-0969da?style=flat-square&labelColor=24292f)](LICENSE)
![Works with Claude Code, OpenCode and GitHub Copilot](https://img.shields.io/badge/works_with-Claude_Code_%7C_OpenCode_%7C_GitHub_Copilot-0969da?style=flat-square&labelColor=24292f)

</div>

Coding agents are fast, and it is easy to approve choices you did not really think about.
This harness keeps [the engineer in control](https://github.com/chabrioche/lets-talk-about-engineering-stuff/discussions/2):

- **You decide** who writes the plan and who does the work, before any file changes.
- **You see the cost** of each option, in agent calls.
- **You get a real review** if you want one: another agent checks every build and every fix.

See [how it works](docs/development/agents/specs/harness-flow.svg) in one diagram.

It also comes with [three skills](skills), for memory between sessions, technical diagrams and office
documents. Their authors are in the [credits](THIRD_PARTY_NOTICES.md).

## Install

**Claude Code**, in your project folder:

```sh
claude plugin install agentic-harness --marketplace chabrioche/generic-agentic-harness --scope project
```

**GitHub Copilot CLI**, for all your projects:

```sh
copilot plugin marketplace add chabrioche/generic-agentic-harness
copilot plugin install agentic-harness@chabrioche
```

**OpenCode**, in the `opencode.json` of your project:

```json
{ "plugin": ["agentic-harness@git+https://github.com/chabrioche/generic-agentic-harness.git"] }
```

**VS Code**: run `Chat: Install Plugin from Source` and enter the address of this repository.

Then start a new session. See how to [update, remove and share it](CONTRIBUTING.md#plugin).

## License

[MIT](LICENSE), except `tools-for-documentation` (Apache 2.0). See the
[credits](THIRD_PARTY_NOTICES.md) and [how to contribute](CONTRIBUTING.md).
