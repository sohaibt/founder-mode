import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
LINK = re.compile(r"\[[^]]+\]\(([^)]+)\)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FENCE = re.compile(r"^```")
COMMAND = re.compile(r"/founder-mode:([a-z0-9-]+)")


def markdown_outside_fences(text):
    lines, in_fence = [], False
    for line in text.splitlines():
        if FENCE.match(line.strip()):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def parse_frontmatter(text):
    if not text.startswith("---\n"):
        raise AssertionError("frontmatter must open with ---")
    rest = text[4:]
    end = rest.find("\n---\n")
    if end < 0:
        raise AssertionError("frontmatter must close with ---")
    data = {}
    for line in rest[:end].splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise AssertionError("invalid frontmatter line: %s" % line)
        key, value = line.split(":", 1)
        data[key] = value.strip()
    return data


class RepositoryTests(unittest.TestCase):
    def test_plugin_manifest(self):
        path = ROOT / ".claude-plugin" / "plugin.json"
        self.assertTrue(path.is_file())
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for field in ("name", "description", "version", "license", "homepage", "repository"):
            with self.subTest(field=field):
                value = manifest.get(field)
                self.assertIsInstance(value, str)
                self.assertTrue(value.strip())
        self.assertEqual(manifest["name"], "founder-mode")

    def test_skill_frontmatter(self):
        skills = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path.parent.name):
                data = parse_frontmatter(path.read_text(encoding="utf-8"))
                for field in ("name", "description", "argument-hint"):
                    self.assertTrue(data.get(field), field)
                self.assertEqual(data["name"], path.parent.name)

    def test_readme_commands_match_skills(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        listed = set(COMMAND.findall(readme))
        skills = {path.parent.name for path in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(listed, skills)
        self.assertEqual(len(skills), 12)
        self.assertIn("12", readme)
        mentioned = re.search(r"\b(\d+)\s+slash commands\b", readme)
        self.assertIsNotNone(mentioned)
        self.assertEqual(int(mentioned.group(1)), len(skills))

    def test_relative_markdown_links_exist(self):
        files = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *sorted(SKILLS.glob("*/SKILL.md"))]
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            text = markdown_outside_fences(path.read_text(encoding="utf-8"))
            for target in LINK.findall(text):
                if SCHEME.match(target) or target.startswith("#"):
                    continue
                clean = target.split("#", 1)[0]
                if not clean:
                    continue
                with self.subTest(document=relative, target=target):
                    self.assertTrue(path.parent.joinpath(clean).exists(), "%s -> %s" % (relative, target))

    def test_ds_store_is_untracked(self):
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        names = [name.decode() for name in tracked.split(b"\0") if name]
        self.assertFalse(any(Path(name).name == ".DS_Store" for name in names))


if __name__ == "__main__":
    unittest.main()
