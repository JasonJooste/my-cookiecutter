"""Stop before generating a combination the template doesn't support."""
import re
import sys

if "{{ cookiecutter.kind }}" == "software" and {{ cookiecutter.ml }}:
    sys.exit("ML tracking is for data projects: its runs are an output of the data pipeline. "
             "Choose kind=data, or answer no to ML.")

AGENTS = ["claude-code", "codex", "opencode", "grok-build", "antigravity", "gemini-cli", "other"]
extra = [a for a in re.split(r"[\s,]+", "{{ cookiecutter.additional_agents }}".lower()) if a]
unknown = [a for a in extra if a not in AGENTS + ["no", "none"]]
if unknown:
    sys.exit(f"Unknown agent(s) in additional_agents: {', '.join(unknown)}. "
             f"Give them comma-separated, from: {', '.join(AGENTS)}; or no.")
