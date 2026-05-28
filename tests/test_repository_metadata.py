from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_license_file_exists():
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")

    assert "MIT License" in license_text
    assert "Lang7910" in license_text


def test_readme_contains_third_party_disclaimer():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "This project is not an official Siemens Plant Simulation product" in readme
    assert "https://x.com/Lang0197" in readme
