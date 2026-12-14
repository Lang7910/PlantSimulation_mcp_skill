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


def test_entry_skill_routes_to_the_complete_installed_set():
    skills = ROOT / "skills"
    entry = "flowsimulation-core"
    body = (skills / entry / "SKILL.md").read_text(encoding="utf-8")
    routing = body.split("## Skill Routing", 1)[1].split("\n## ", 1)[0]
    routes = {
        name
        for row in routing.splitlines() if row.startswith("|")
        for name in re.findall(r"`([a-z][a-z0-9-]+)`", row)
    }
    discovered = {p.parent.name for p in skills.glob("*/SKILL.md")}
    assert routes == discovered - {entry}


def test_skill_docs_and_metadata_use_english_with_exact_ui_literals():
    # Preserve the menu string the bridge actually returns. Model and user data are out of scope.
    skills = ROOT / "skills"
    for skill in skills.glob("*/SKILL.md"):
        for path in skill.parent.rglob("*"):
            if path.suffix not in {".md", ".yaml"} or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8").replace("`允许修改`", "")
            assert not re.search(r"[\u4e00-\u9fff]", text), path


def test_com_reference_examples_compile_without_loading_com():
    path = ROOT / "skills/plantsim-com/references/python-2404.md"
    blocks = re.findall(r"```python\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S)
    assert blocks
    compile("\n\n".join(blocks), str(path), "exec")


def test_project_template_documents_local_assets_layout():
    template_readme = ROOT / "templates" / "project" / "README.md"
    project_config = ROOT / "templates" / "project" / "project_config.yaml"

    assert template_readme.exists()
    assert project_config.exists()

    text = template_readme.read_text(encoding="utf-8")
    assert "models/" in text
    assert "inputs/" in text
    assert ".spp" in text
