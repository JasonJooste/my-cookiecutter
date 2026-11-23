"""Start the new project as a git repo (scripts/mounts.py keeps its local config in .git/info/exclude)
with the doc-check hooks on, and make the vision SRS and SDD from the guided templates."""
import datetime
import pathlib
import subprocess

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
