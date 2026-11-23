"""Drop MLflow if the project won't train models. Start the new project as a git repo
(scripts/mounts.py keeps its local config in .git/info/exclude) with the doc-check hooks on, and make the vision SRS and SDD from the guided templates."""
import datetime
import pathlib
import re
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
    target.write_text(text)

print("Next: cd {{ cookiecutter.project_slug }} && make apt && make mounts && make")
