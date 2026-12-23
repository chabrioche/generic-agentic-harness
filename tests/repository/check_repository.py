#!/usr/bin/env python3
"""Check that the repository is consistent: agents, skills, links, licenses and JSON files.

Usage: python3 tests/repository/check_repository.py [folder]     # no argument: this repository

Reads only the files that git tracks: run `git add` first on a new file. Needs nothing but Python and
git. Prints every problem found, then exits 1 if there is one, 0 if not.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

TOOL_FOLDERS = (".claude", ".github", ".opencode")
LINKS = {"CLAUDE.md": "AGENTS.md",
         **{f"{tool}/{name}": f"../{name}" for tool in TOOL_FOLDERS for name in ("agents", "skills")}}
FIELDS = ["description", "name"]
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SKILL_PREFIXES = ("guidelines-for-", "methods-for-", "tools-for-")
# The files a skill copies elsewhere: their links are examples.
TEMPLATES = re.compile(r"skills/[^/]+/templates/")
SYMLINK = "120000"


def tracked_files(root):
    """The files git tracks: path -> mode."""
    done = subprocess.run(["git", "-C", str(root), "ls-files", "-s", "-z"], capture_output=True, text=True,
                          encoding="utf-8", check=True)
    files = {}
    for entry in filter(None, done.stdout.split("\0")):
        details, path = entry.split("\t", 1)
        files[path] = details.split()[0]
    return files


def frontmatter(text):
    """The top-level fields between the two `---` lines, or None without a frontmatter."""
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return None
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        found = re.match(r"([^\s:#][^:]*):(.*)", line)
        if found:
            fields[found[1].strip()] = found[2].strip().strip("\"'")
        elif fields and line.strip():
            # The rest of a value written on several lines.
            last = list(fields)[-1]
            fields[last] = f"{fields[last]} {line.strip()}".strip()
    return fields


def markdown_links(text):
    """The targets of the links and images, without those shown as code."""
    text = re.sub(r"^ *(`{3,}|~{3,}).*?^ *\1[`~]* *$", "", text, flags=re.M | re.S)
    text = re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", text, flags=re.S)
    inline = re.findall(r"\]\(\s*(<[^>\n]*>|[^)\s]+)", text)
    reference = re.findall(r"^ {0,3}\[[^\]\n]+\]:\s*(\S+)", text, flags=re.M)
    return [target.strip("<>") for target in inline + reference]


class Checker:
    def __init__(self, root):
        self.root = Path(root)
        self.files = tracked_files(root)
        self.problems = []

    def problem(self, path, message):
        self.problems.append(f"{path}: {message}")

    def read(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def run(self):
        missing = [path for path in self.files if not os.path.lexists(self.root / path)]
        for path in missing:
            self.problem(path, "tracked by git, but missing from the folder")
            del self.files[path]
        self.check_links()
        self.check_agents()
        self.check_skills()
        self.check_json()
        self.check_markdown_links()
        return sorted(set(self.problems))

    def check_links(self):
        for path, target in LINKS.items():
            if self.files.get(path) != SYMLINK:
                self.problem(path, f"must be a symbolic link to {target}")
            elif os.readlink(self.root / path) != target:
                self.problem(path, f"links to {os.readlink(self.root / path)} instead of {target}")
            elif not (self.root / path).exists():
                self.problem(path, f"broken link: {target} does not exist")

    def check_format(self, path, expected_name):
        fields = frontmatter(self.read(path))
        if fields is None:
            self.problem(path, "must start with a frontmatter between two --- lines")
            return
        if sorted(fields) != FIELDS:
            self.problem(path, f"the frontmatter must hold only name and description, found: {', '.join(fields)}")
        if not fields.get("description", "x"):
            self.problem(path, "the description is empty")
        name = fields.get("name")
        if name is not None and name != expected_name:
            self.problem(path, f"the name is {name!r} instead of {expected_name!r}")
        if not NAME.fullmatch(expected_name):
            self.problem(path, "the name must hold only lowercase letters, digits and hyphens")

    def check_agents(self):
        agents = []
        for path in self.files:
            parts = PurePosixPath(path).parts
            if parts[0] == "agents":
                if len(parts) == 2 and path.endswith(".md"):
                    agents.append(path)
                    self.check_format(path, PurePosixPath(path).stem)
                elif path != "agents/.gitkeep":
                    self.problem(path, "agents/ must hold only agent files: agents/<name>.md")
            elif "agents" in parts[:-1] and parts[0] not in ("docs", "skills", "tests"):
                self.problem(path, "agents must be in agents/")
        if not agents:
            self.problem("agents", "no agent found")

    def check_skills(self):
        skills = set()
        for path in self.files:
            parts = PurePosixPath(path).parts
            if parts[0] == "skills" and len(parts) > 2:
                skills.add(parts[1])
            elif parts[0] == "skills" and path != "skills/.gitkeep":
                self.problem(path, "skills/ must hold only one folder per skill")
            if parts[-1].lower() == "skill.md" and not (parts[0] == "skills" and len(parts) == 3
                                                         and parts[-1] == "SKILL.md"):
                self.problem(path, "a skill must be at skills/<name>/SKILL.md")
        if not skills:
            self.problem("skills", "no skill found")
        authors = self.authors()
        for skill in sorted(skills):
            folder = f"skills/{skill}"
            if f"{folder}/SKILL.md" in self.files:
                self.check_format(f"{folder}/SKILL.md", skill)
            else:
                self.problem(folder, "no SKILL.md")
            if not skill.startswith(SKILL_PREFIXES):
                self.problem(folder, f"the name must start with one of: {', '.join(SKILL_PREFIXES)}")
            if f"{folder}/LICENSE.txt" not in self.files:
                self.problem(folder, "no LICENSE.txt")
            if not authors.get(skill):
                self.problem("README.md", f"the skills table must name the author of {skill}")

    def authors(self):
        """The authors in the skills table of the README: skill -> author."""
        if "README.md" not in self.files:
            return {}
        authors, column = {}, None
        for line in self.read("README.md").splitlines():
            if not line.startswith("|"):
                column = None
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if column is None:
                column = cells.index("Author") if "Author" in cells else -1
            elif 0 < column < len(cells):
                found = re.search(r"\(skills/([^/)]+)/", cells[0])
                if found:
                    authors[found[1]] = cells[column]
        return authors

    def check_json(self):
        for path, mode in self.files.items():
            if path.endswith(".json") and mode != SYMLINK:
                try:
                    json.loads(self.read(path))
                except ValueError as error:
                    self.problem(path, f"invalid JSON: {error}")

    def check_markdown_links(self):
        known = set(self.files)
        for path in self.files:
            known.update(str(parent) for parent in PurePosixPath(path).parents)
        for path, mode in self.files.items():
            if not path.endswith(".md") or mode == SYMLINK or TEMPLATES.match(path):
                continue
            for link in markdown_links(self.read(path)):
                target = unquote(link.split("#")[0].split("?")[0])
                if not target or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//", target):
                    continue
                start = "" if target.startswith("/") else os.path.dirname(path)
                # Tracked files only, so that a link to an ignored file is seen too.
                if os.path.normpath(os.path.join(start, target.lstrip("/"))).replace(os.sep, "/") not in known:
                    self.problem(path, f"broken link: {link}")


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    problems = Checker(root).run()
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s) found." if problems else "The repository is consistent.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
