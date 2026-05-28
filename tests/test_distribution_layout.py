import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    assert match, f"{path} is missing YAML frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def test_all_skills_have_installable_frontmatter():
    skill_files = sorted((ROOT / "skills").glob("*/SKILL.md"))

    assert (ROOT / "skills" / "flowsimulation-core" / "SKILL.md") in skill_files
    assert skill_files
    for path in skill_files:
        fields = _frontmatter(path)
        assert fields.get("name") == path.parent.name
        assert fields.get("description")


def test_project_template_documents_local_assets_layout():
    template_readme = ROOT / "templates" / "project" / "README.md"
    project_config = ROOT / "templates" / "project" / "project_config.yaml"

    assert template_readme.exists()
    assert project_config.exists()

    text = template_readme.read_text(encoding="utf-8")
    assert "models/" in text
    assert "inputs/" in text
    assert ".spp" in text
