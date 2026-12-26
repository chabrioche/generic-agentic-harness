// OpenCode plugin: adds the agents, the skills and the rules of AGENTS.md to each session.
// OpenCode 2 calls setup(), OpenCode 1 calls server().
import { readdirSync, readFileSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..")

function readMarkdown(...file) {
  const text = readFileSync(path.join(root, ...file), "utf8").replaceAll("\r\n", "\n")
  const [, header, body] = text.match(/^---\n(.*?)\n---\n(.*)$/s)
  // A description is plain text, or text between double quotes.
  const description = header.match(/^description: (.*)$/m)[1]
  // The permissions of an agent are JSON, which is also valid YAML: no YAML library is needed.
  const permission = header.match(/^permission:\n((?: +.*(?:\n|$))+)/m)?.[1]
  return {
    description: description.startsWith('"') ? JSON.parse(description) : description,
    body: body.trim(),
    permission: permission ? JSON.parse(permission) : {},
  }
}

// The agent files use the names of OpenCode 1, which OpenCode 2 also reads in a file, but not from a plugin.
const ACTIONS = { bash: "shell", task: "subagent" }

const rules = (permission) =>
  Object.entries(permission).flatMap(([tool, value]) =>
    Object.entries(typeof value === "string" ? { "*": value } : value).map(([resource, effect]) => ({
      action: ACTIONS[tool] ?? tool,
      resource,
      effect,
    })),
  )

const agents = () =>
  readdirSync(path.join(root, "agents"))
    .filter((file) => file.endsWith(".md"))
    .map((file) => ({ name: file.slice(0, -".md".length), ...readMarkdown("agents", file) }))

const skills = () =>
  readdirSync(path.join(root, "skills")).map((name) => ({ name, ...readMarkdown("skills", name, "SKILL.md") }))

async function setup(ctx) {
  await ctx.agent.transform((editor) => {
    for (const { name, description, body, permission } of agents()) {
      editor.update(name, (agent) => {
        agent.mode = "subagent"
        // The user's own settings win. The model is never set here.
        agent.description ??= description
        agent.system ??= body
        // The last rule that matches wins: OpenCode adds the user's rules after these.
        agent.permissions = [...(agent.permissions ?? []), ...rules(permission)]
      })
    }
  })
  await ctx.skill.transform((editor) => {
    for (const { name, description, body } of skills()) {
      if (editor.get(name)) continue
      editor.add({ id: name, name, description, path: path.join(root, "skills", name, "SKILL.md"), content: body })
    }
  })
  const instructions = `The agents folder is ${path.join(root, "agents")}.\n\n${readFileSync(path.join(root, "AGENTS.md"), "utf8")}`
  await ctx.session.hook("context", (event) => {
    event.system.push({ type: "text", text: instructions })
  })
}

const server = async () => ({
  config: async (config) => {
    config.instructions = [...(config.instructions ?? []), path.join(root, "AGENTS.md")]
    config.skills = { ...config.skills, paths: [...(config.skills?.paths ?? []), path.join(root, "skills")] }
    // The Orchestrator calls the Builder and the Analyzer, which call the Helper: this needs three levels.
    config.subagent_depth = Math.max(config.subagent_depth ?? 0, 3)
    config.agent ??= {}
    for (const { name, description, body, permission } of agents()) {
      const own = config.agent[name]
      // The user's own settings, such as a model or the permission of one tool, win.
      config.agent[name] = {
        description,
        mode: "subagent",
        prompt: body,
        ...own,
        permission: { ...permission, ...own?.permission },
      }
    }
  },
})

export default { id: "agentic-harness", setup, server }
