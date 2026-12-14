from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_ci_workflow_runs_core_checks():
    workflow = ROOT / ".github" / "workflows" / "ci.yml"

    assert workflow.exists()
    text = workflow.read_text(encoding="utf-8")
    assert 'python -m pip install -e ".[dev]"' in text
    assert "python -m pytest -q" in text
    assert "python -m compileall -q ps_mcp run_server.py" in text
    assert "test_all_skills_have_installable_frontmatter" in text
    assert "python tests/check_wheel.py dist" in text
    assert "ubuntu-latest" in text and "windows-latest" in text
