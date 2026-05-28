"""
Local Plant Simulation documentation lookup tools.
"""

from pathlib import Path
from mcp.server.fastmcp import FastMCP
from .common import fail, ok


ROOT = Path(__file__).resolve().parents[2]
DOC_ROOTS = {
    "16": ROOT / "docs" / "plant-simulation-docs-16-plantsimulationenu" / "markdown",
    "24": ROOT / "docs" / "plant-simulation-docs-24-vsmlibenu" / "markdown",
}


def _iter_markdown(version: str):
    roots = [DOC_ROOTS[version]] if version in DOC_ROOTS else DOC_ROOTS.values()
    for root in roots:
        if root.exists():
            yield from root.rglob("*.md")


def _snippet(text: str, term: str, size: int = 360) -> str:
    lower = text.lower()
    index = lower.find(term.lower())
    if index < 0:
        return text[:size].strip()
    start = max(0, index - size // 2)
    end = min(len(text), index + size // 2)
    return text[start:end].replace("\n", " ").strip()


def register_tools(mcp: FastMCP):
    """Register local docs search/read tools."""

    @mcp.tool()
    def search_plant_simulation_docs(query: str, version: str = "all", limit: int = 8) -> dict:
        """
        搜索本地 Plant Simulation 16/24 帮助文档。

        Args:
            query: 搜索关键词，如 "ExecuteSimTalk"、"InternalClassType"、"DataTable"
            version: "16"、"24" 或 "all"
            limit: 最大返回条数
        """
        if not query:
            return fail("必须提供 query")

        terms = [term.lower() for term in query.split() if term.strip()]
        results = []
        for path in _iter_markdown(version):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            lower = text.lower()
            if all(term in lower for term in terms):
                title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.stem)
                doc_version = "24" if "docs-24" in str(path) else "16"
                results.append({
                    "version": doc_version,
                    "title": title,
                    "path": str(path),
                    "snippet": _snippet(text, query.split()[0]),
                })
                if len(results) >= limit:
                    break
        return ok(query=query, version=version, count=len(results), results=results)

    @mcp.tool()
    def read_plant_simulation_doc(path: str, max_chars: int = 6000) -> dict:
        """
        读取 search_plant_simulation_docs 返回的文档文件。
        """
        doc_path = Path(path)
        try:
            resolved = doc_path.resolve()
        except Exception as e:
            return fail(str(e))

        allowed = [root.resolve() for root in DOC_ROOTS.values() if root.exists()]
        if not any(str(resolved).startswith(str(root)) for root in allowed):
            return fail("只能读取 docs 目录下的 Plant Simulation Markdown 文档")
        if not resolved.exists() or resolved.suffix.lower() != ".md":
            return fail(f"文档不存在: {path}")

        text = resolved.read_text(encoding="utf-8", errors="ignore")
        return ok(path=str(resolved), content=text[:max_chars], truncated=len(text) > max_chars)
