"""Drop MLflow if the project won't train models, and the data pipeline if it's software. Start
the new project as a git repo (scripts/mounts.py keeps its local config in .git/info/exclude) with
the doc-check hooks on, and make the vision SRS and SDD from the guided templates."""
import datetime
import json
import pathlib
import re
import shutil
import subprocess

# Without ML, drop MLflow: scripts/ isn't rendered, so its ML-only parts are between ml:start and
# ml:end comments. The markers are removed either way.
ML = {{ cookiecutter.ml }}
if not ML:
    pathlib.Path("scripts/tracking.py").unlink()
settings = pathlib.Path("scripts/settings.py")
text = settings.read_text()
if ML:
    text = re.sub(r"^ *# ml:(start|end)\b.*\n", "", text, flags=re.M)
else:
    # A block that stood on its own, between blank lines, takes the blank lines after it too
    def drop(block):
        return "" if text[: block.start()].endswith("\n\n") else block.group(1)
    text = re.sub(r"^ *# ml:start\b.*?^ *# ml:end\n(\n*)", drop, text, flags=re.M | re.S)
settings.write_text(text)

# Software projects keep only the git hooks of scripts/, and settings.py moves into the package.
# Data projects have no package. Unrendered files are edited here; rendered ones use kind.
SOFTWARE = "{{ cookiecutter.kind }}" == "software"
SLUG = "{{ cookiecutter.project_slug }}"
if SOFTWARE:
    text = settings.read_text()
    for old, new in [
        ("from repo import BASE_DIR\n\n", "# The repo root, where settings.yaml is: this file is src/<package>/settings.py\n"
                                           "BASE_DIR = Path(__file__).resolve().parents[2]\n"),
        ("    from settings import settings", f"    from {SLUG}.settings import settings"),
        ("SETTINGS_EXAMPLE_THRESHOLD=0.9 make index", "SETTINGS_EXAMPLE_THRESHOLD=0.9 make test"),
    ]:
        assert old in text, old
        text = text.replace(old, new)
    pathlib.Path(f"src/{SLUG}/settings.py").write_text(text)
    for path in pathlib.Path("scripts").iterdir():
        if path.name != "git-hooks":
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    for path in ["data", "notebooks"]:
        shutil.rmtree(path)
    for path in [".gitattributes", "tests/conftest.py", "tests/test_build.py", "tests/test_examples.py",
                 "tests/test_mounts.py"]:
        pathlib.Path(path).unlink()
    claude = pathlib.Path(".claude/settings.json")
    config = json.loads(claude.read_text())
    data_only = ("Edit(data/", "Edit(.mounts/", "Bash(*rename_spaces.py")
    config["permissions"]["deny"] = [r for r in config["permissions"]["deny"] if not r.startswith(data_only)]
    claude.write_text(json.dumps(config, indent=2) + "\n")
else:
    shutil.rmtree("src")

subprocess.run(["git", "init", "--quiet", "--initial-branch", "main"], check=True)
subprocess.run(["make", "--quiet", "hooks"], check=True, stdout=subprocess.DEVNULL)

docs = pathlib.Path("docs")
templates = docs / "des_req_templates"
today = datetime.date.today().isoformat()
for template, target in [
    (templates / "SRS-Template" / "srs-template.md", docs / "vision_requirements.md"),
    (templates / "SDD-Template" / "sdd-template.md", docs / "vision_design.md"),
]:
    text = template.read_text()
    # The placeholders are split so cookiecutter doesn't render them when it renders this hook.
    text = text.replace("{" "{project name}}", "{{ cookiecutter.project_name }} — Vision", 1)
    text = text.replace("{" "{date_modified}}", today, 1)
    if target.name == "vision_design.md":
        # Decisions are MADR records in docs/decisions/: §4 only lists them
        section = docs.joinpath("decisions", "README.md").read_text()
        section = section.split("<!-- sdd-section-4:start -->\n")[1].split("<!-- sdd-section-4:end -->")[0]
        text = re.sub(r"^## 4\. Decisions\n.*?(?=^## 5\. )", lambda _: section + "\n", text, count=1, flags=re.M | re.S)
        assert "docs/decisions/" in text, "SDD template's §4 not found"
    target.write_text(text)

if SOFTWARE:
    print("Next: cd {{ cookiecutter.project_slug }} && make apt && make")
else:
    print("Next: cd {{ cookiecutter.project_slug }} && make apt && make mounts && make")
