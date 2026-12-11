import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REF_RE = re.compile(r"`((?:references|scripts)/[^`\s]+\.\w+)`")


def test_skill_reference_files_exist():
    missing = []
    for skill_md in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        for rel in REF_RE.findall(text):
            if not (skill_md.parent / rel).exists():
                missing.append(f"{skill_md.parent.name}: {rel}")
    assert not missing, missing


def test_template_files_referenced_by_skills_exist():
    missing = []
    for skill_md in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        for rel in re.findall(r"`(templates/[^`\s]+\.\w+)`", text):
            if not (ROOT / rel).exists():
                missing.append(f"{skill_md.parent.name}: {rel}")
    assert not missing, missing


def test_simtalk_health_script_reports_on_minimal_snapshot(tmp_path):
    import importlib.util

    script = ROOT / "skills" / "simtalk-engineering" / "scripts" / "simtalk_health.py"
    spec = importlib.util.spec_from_file_location("simtalk_health", script)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    snap = tmp_path / "demo.psfm"
    (snap / "Models" / "Model").mkdir(parents=True)
    (snap / "Models" / "Model" / "_01RB010.yaml").write_text("Name: _01RB010\n", encoding="utf-8")
    cond = "a.Empty and not a.EntranceLocked and not a.Failed"
    body = "\n".join(
        [
            " param o : object",
            f" waituntil {cond}",
            f" if {cond.replace('a.', 'b.')}",
            '     print "debug"',
            " end",
            f" if {cond.replace('a.', 'c.')}",
            " end",
            " switch o.Name",
            ' case "_01RB010"',
            ' case "_99XX999"',
            " end",
            " var r := z_uniform(1, 0, 1)",
            " o.v_Part = o",
            " if o.Empty and",
            " o.v_Part = o",
            " end",
            " if o.v_Part = o",
            " end",
        ]
    )
    (snap / "Models" / "Model" / "m_test.yaml").write_text(
        "InternalClassType: Method\nName: m_test\nProgram: |+1\n" + body + "\nUUID: x\n", encoding="utf-8"
    )
    (snap / "Models" / "Model" / "m_secret.yaml").write_text("Program: [$,abc]\n", encoding="utf-8")
    (snap / "Models" / "Model" / "Line.yaml").write_text(
        "InternalClassType: Line\nName: Line\n$CustomAttributes:\n-\n Name: OnExit\n ID: 1\n DataType: method\n"
        " Value: |+1\n  @.Stopped := True\n-\n Name: v_Ready\n ID: 2\n DataType: boolean\n Value: false\n"
        "-\n Name: OnInherited\n ID: 3\n $DataType: method\n",
        encoding="utf-8",
    )

    methods, encrypted = module.extract_methods(snap)
    assert encrypted == 1
    assert sorted(m.path for m in methods) == ["Models/Model/Line.OnExit", "Models/Model/m_test"]
    methods = [m for m in methods if m.path == "Models/Model/m_test"]
    results = module.analyse(methods, module.collect_object_names(snap), 150)
    _, fragments, _, prints, _, stale, compare_stmts = results
    assert fragments["x.empty and not x.entrancelocked and not x.failed"] == 3
    assert len(prints) == 1
    assert [label for _, _, label in stale] == ["_99XX999"]
    assert methods[0].stats["randoms"] == 1
    assert [text for _, _, text in compare_stmts] == ["o.v_Part = o"]
