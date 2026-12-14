"""Check the built adapter against the maintained client, without installing the wheel."""

import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def verify(folder: Path):
    wheels = list(folder.glob("plant_simulation_mcp-*.whl"))
    if len(wheels) != 1:
        raise ValueError("Use an output folder with exactly one Plant Simulation MCP wheel")
    with ZipFile(wheels[0]) as archive:
        if archive.testzip():
            raise ValueError("Damaged wheel")
        for name in archive.namelist():
            if name.endswith((".key", ".spp", ".psobj", ".simtalk", ".jsonl")) or ".psfm/" in name:
                raise ValueError(f"Unexpected project asset: {name}")
        for source in (ROOT / "skills/agentsocket-inspect/scripts").glob("*.py"):
            if archive.read("ps_mcp/_client/" + source.name) != source.read_bytes():
                raise ValueError(f"Different client content: {source.name}")
        for name in ("live.py", "operations.py", "server.py", "tools/agentsocket.py"):
            if archive.read("ps_mcp/" + name) != (ROOT / "ps_mcp" / name).read_bytes():
                raise ValueError(f"Different adapter content: {name}")
    print("Verified MCP adapter and client sources in", wheels[0].name)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
