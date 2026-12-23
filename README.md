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

## Install

For Claude Code, run this command in your project folder, then start a new session:

```sh
claude plugin install agentic-harness --marketplace chabrioche/generic-agentic-harness --scope project
```

It changes only `.claude/settings.json` in your project. To remove the harness:

```sh
claude plugin uninstall agentic-harness@chabrioche --scope project
```

See [updates, teams and limits](CONTRIBUTING.md#claude-code-plugin).

## Skills

| Skill | Use it for | Author |
| --- | --- | --- |
| [`methods-for-memory`](skills/methods-for-memory/SKILL.md) | Plans and decisions kept between sessions | [chabrioche](https://github.com/chabrioche) |
| [`tools-for-diagrams`](skills/tools-for-diagrams/SKILL.md) | Software and hardware diagrams | [Cathryn Lavery](https://github.com/cathrynlavery/diagram-design), adapted by chabrioche |
| [`tools-for-documentation`](skills/tools-for-documentation/SKILL.md) | Word, PowerPoint, Excel and PDF files | [Anthropic](https://github.com/anthropics/skills), adapted by chabrioche |

## License

[MIT](LICENSE), except `tools-for-documentation` (Apache 2.0). See the
[credits](THIRD_PARTY_NOTICES.md) and [how to contribute](CONTRIBUTING.md).
