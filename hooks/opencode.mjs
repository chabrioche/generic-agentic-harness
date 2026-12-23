// OpenCode plugin: adds the agents, the skills and the rules of AGENTS.md to the configuration.
import { readdirSync, readFileSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..")

function readAgent(file) {
  const text = readFileSync(path.join(root, "agents", file), "utf8").replaceAll("\r\n", "\n")
  const [, header, prompt] = text.match(/^---\n(.*?)\n---\n(.*)$/s)
  return { description: header.match(/^description: (.*)$/m)[1], mode: "subagent", prompt: prompt.trim() }
}

export const AgenticHarness = async () => ({
  config: async (config) => {
    config.instructions = [...(config.instructions ?? []), path.join(root, "AGENTS.md")]
    config.skills = { ...config.skills, paths: [...(config.skills?.paths ?? []), path.join(root, "skills")] }
    // The Orchestrator calls the Builder and the Analyzer, which call the Helper: this needs three levels.
    config.subagent_depth = Math.max(config.subagent_depth ?? 0, 3)
    config.agent ??= {}
    for (const file of readdirSync(path.join(root, "agents"))) {
      if (!file.endsWith(".md")) continue
      const name = file.slice(0, -".md".length)
      // The user's own settings, such as a model, win.
      config.agent[name] = { ...readAgent(file), ...config.agent[name] }
    }
  },
})
