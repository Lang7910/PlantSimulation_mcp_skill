from pathlib import Path

from ps_mcp.tools import docs


def test_docs_roots_use_plantsim_docs_dir(monkeypatch, tmp_path):
    docs_root = tmp_path / "plant-docs"
    v24_markdown = docs_root / "plant-simulation-docs-24-vsmlibenu" / "markdown"
    v24_markdown.mkdir(parents=True)
    guide = v24_markdown / "execute.md"
    guide.write_text("# Execute\n\nExecuteSimTalk runs SimTalk code.", encoding="utf-8")

    monkeypatch.setenv("PLANTSIM_DOCS_DIR", str(docs_root))

    roots = docs.get_doc_roots()
    paths = list(docs._iter_markdown("24"))

    assert roots["24"] == v24_markdown
    assert paths == [guide]


def test_docs_roots_fall_back_to_repo_docs(monkeypatch):
    monkeypatch.delenv("PLANTSIM_DOCS_DIR", raising=False)

    roots = docs.get_doc_roots()

    assert roots["16"] == Path(docs.ROOT) / "docs" / "plant-simulation-docs-16-plantsimulationenu" / "markdown"
    assert roots["24"] == Path(docs.ROOT) / "docs" / "plant-simulation-docs-24-vsmlibenu" / "markdown"
