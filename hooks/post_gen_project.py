"""Drop MLflow if the project won't train models, and the data pipeline if it's software. Write the
deny rules of the chosen coding agents. Start the new project as a git repo (scripts/mounts.py keeps
its local config in .git/info/exclude) with the doc-check hooks on, and make the vision SRS and SDD
from the guided templates."""
import datetime
import json
import pathlib
import re
import shutil
import subprocess

# ---- Coding agents --------------------------------------------------------------------------
# What an agent must not do in this project, as one list. write_agent_rules() writes it into each
# chosen agent's own config file, and docs/agent-setup.md says what each agent can't enforce and
# how to set up the rest by hand. An agent with no patterns for a rule can't enforce it.
# The formats change: check them against each agent's docs when changing this.
AGENT_NAMES = {
    "claude-code": "Claude Code",
    "codex": "OpenAI Codex CLI",
    "grok-build": "Grok Build (formerly Cursor)",
    "opencode": "opencode",
    "antigravity": "Antigravity CLI",
    "gemini-cli": "Gemini CLI",
    "other": "another agent",
}
# Each agent's own config, which no agent may edit (they'd lift their own rules)
AGENT_CONFIG = {"claude-code": ".claude", "codex": ".codex", "grok-build": ".grok", "opencode": "opencode.json",
                "antigravity": ".agents", "gemini-cli": ".gemini"}
# Each agent's key in COMMAND_RULES
RULE_KEY = {"claude-code": "claude", "codex": "codex", "grok-build": "grok", "opencode": "opencode",
            "antigravity": "antigravity", "gemini-cli": "gemini"}
COMMAND_RULES = [
    dict(
        what="approve changes to the documents (`make approve-docs`, `approve_docs.py`): the user approves",
        claude=["Bash(*approve-docs*)", "Bash(*approve_docs*)"],
        codex=[["make", "approve-docs"], [["python", "python3"], "scripts/git-hooks/approve_docs.py"]],
        grok=["Bash(*approve-docs*)", "Bash(*approve_docs*)"],
        opencode=["*approve-docs*", "*approve_docs*"],
        antigravity=["make approve-docs", "python3 scripts/git-hooks/approve_docs.py",
                     "python scripts/git-hooks/approve_docs.py"],
        gemini=[r".*approve[-_]docs.*"],
        copilot=[],
    ),
    dict(
        what="rename the original raw data (`scripts/rename_spaces.py --apply` or `--undo`): the user runs it",
        data_only=True,
        claude=["Bash(*rename_spaces.py*--apply*)", "Bash(*rename_spaces.py*--undo*)"],
        # Prefix rules can't see a flag, so Codex blocks the dry run too
        codex=[["python3", "scripts/rename_spaces.py"]],
        grok=["Bash(*rename_spaces.py*--apply*)", "Bash(*rename_spaces.py*--undo*)"],
        opencode=["*rename_spaces.py*--apply*", "*rename_spaces.py*--undo*"],
        # Prefix rules again, as Codex's
        antigravity=["python3 scripts/rename_spaces.py", "python scripts/rename_spaces.py"],
        gemini=[r".*rename_spaces\.py.*--(apply|undo).*"],
        copilot=[],
    ),
    dict(
        what="skip or turn off the git hooks that check the documents (`--no-verify`, `core.hooksPath`)",
        claude=["Bash(*--no-verify*)", "Bash(*core.hooksPath*)"],
        grok=["Bash(*--no-verify*)", "Bash(*core.hooksPath*)"],
        opencode=["*--no-verify*", "*core.hooksPath*"],
        gemini=[r".*--no-verify.*", r".*core\.hooksPath.*"],
        copilot=[],
    ),
    dict(
        what="read secrets, from the system keyring (`keyring`, `secret-tool`, `kwallet-query`) or `~/.secrets/`",
        # Only what reads a secret: a command that merely mentions the keyring (a grep, uv add keyring)
        # stays allowed
        claude=["Bash(keyring *)", "Bash(*-m keyring*)", "Bash(*get_password*)", "Bash(*secret-tool *)",
                "Bash(*kwallet-query*)", "Bash(*/.secrets*)", "Read(~/.secrets/**)"],
        codex=[["keyring"], [["python", "python3"], "-m", "keyring"], ["secret-tool"], ["kwallet-query"]],
        grok=["Bash(keyring *)", "Bash(*-m keyring*)", "Bash(*get_password*)", "Bash(*secret-tool *)",
              "Bash(*kwallet-query*)", "Bash(*/.secrets*)", "Read(~/.secrets/**)"],
        opencode=["keyring *", "*-m keyring*", "*get_password*", "secret-tool *", "kwallet-query *", "*/.secrets*"],
        opencode_read=["*/.secrets/*"],
        antigravity=["keyring", "python3 -m keyring", "python -m keyring", "secret-tool", "kwallet-query"],
        antigravity_read=["~/.secrets"],
        gemini=[r"(keyring|secret-tool|kwallet-query)\b.*", r".*(-m keyring|get_password|/\.secrets).*"],
        gemini_read=[r"/\.secrets/"],
        copilot=["shell(keyring)", "shell(secret-tool)", "shell(kwallet-query)"],
    ),
]
# (path, data projects only, why). Each agent's own config is added for the agents chosen.
PROTECTED_PATHS = [
    (".git/doc-approvals", False, "the user's approvals of changes to the documents"),
    ("data/raw", True, "source data, only ever read"),
    ("data/external", True, "downloads, fixed by cleaners and never by hand"),
    ("data/interim/clean", True, "built by make clean-data"),
    (".mounts", True, "read-only mounts of raw data"),
]
FILE_AGENTS = ["claude-code", "codex", "grok-build", "opencode"]  # the agents with a project-level rules file


def agent_rules(agents, data):
    commands = [r for r in COMMAND_RULES if data or not r.get("data_only")]
    paths = [(p, why) for p, data_only, why in PROTECTED_PATHS if data or not data_only]
    paths += [(AGENT_CONFIG[a], f"{AGENT_NAMES[a]}'s own rules") for a in agents if a in AGENT_CONFIG]
    return commands, paths


def is_file(path):
    return "." in pathlib.PurePath(path).name.lstrip(".")


def write_claude(commands, paths):
    deny = [p for r in commands for p in r.get("claude", [])]
    deny += [f"Edit({p})" if is_file(p) else f"Edit({p}/**)" for p, _ in paths]
    path = pathlib.Path(".claude/settings.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(dict(permissions=dict(deny=deny)), indent=2) + "\n")
    return str(path)


def write_codex(commands, paths):
    lines = [
        "# Commands no agent may run in this project (AGENTS.md, docs/agent-setup.md), written when the",
        "# project was made. Codex loads them only once you trust the project. They match a command's",
        "# start, so they can't stop a flag such as --no-verify, or edits to a path.",
    ]
    for r in commands:
        for pattern in r.get("codex", []):
            lines += ["", "prefix_rule(", f"    pattern = {json.dumps(pattern)},", '    decision = "forbidden",',
                      f"    justification = {json.dumps('Never ' + r['what'].replace('`', ''))},", ")"]
    path = pathlib.Path(".codex/rules/project.rules")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return str(path)


def write_grok(commands, paths):
    """Grok Build reads [permission] from a project's .grok/config.toml (its settings reference). Its
    docs show Bash(git *) but don't say what * matches: the rules assume a glob over the whole command."""
    deny = [p for r in commands for p in r.get("grok", [])]
    deny += [f"Edit({p})" if is_file(p) else f"Edit({p}/**)" for p, _ in paths]
    lines = [
        "# What no agent may do in this project (AGENTS.md, docs/agent-setup.md), written when the project",
        "# was made. Deny wins over allow and ask. Add your own allow and ask rules beside these.",
        "[permission]",
        "deny = [",
        *[f"  {json.dumps(d)}," for d in deny],
        "]",
    ]
    path = pathlib.Path(".grok/config.toml")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return str(path)


def write_opencode(commands, paths):
    rules = [dict(action="shell", resource=p, effect="deny") for r in commands for p in r.get("opencode", [])]
    rules += [dict(action="read", resource=p, effect="deny") for r in commands for p in r.get("opencode_read", [])]
    rules += [dict(action="edit", resource=p if is_file(p) else f"{p}/*", effect="deny") for p, _ in paths]
    path = pathlib.Path("opencode.json")
    path.write_text(json.dumps({"$schema": "https://opencode.ai/config.json", "permissions": rules}, indent=2) + "\n")
    return str(path)


def gemini_policy(commands, paths):
    """The TOML policy for Gemini CLI, whose project-level policies don't load at present."""
    def rule(lines):
        return "[[rule]]\n" + "\n".join(lines) + '\ndecision = "deny"\npriority = 900\n'

    out = []
    for r in commands:
        out += [rule(['toolName = "run_shell_command"', f"commandRegex = '{p}'"]) for p in r.get("gemini", [])]
        out += [rule(['toolName = "read_file"', f"argsPattern = '\"file_path\":\"[^\"]*{p}'"])
                for p in r.get("gemini_read", [])]
    for p, _ in paths:
        end = '"' if is_file(p) else "/"
        for tool in ["write_file", "replace"]:
            out.append(rule([f'toolName = "{tool}"',
                             f"argsPattern = '\"file_path\":\"([^\"]*/)?{re.escape(p)}{end}'"]))
    return "\n".join(out)


def antigravity_permissions(commands, paths):
    """Antigravity's rules: command() matches by whole words from the command's start."""
    deny = [f"command({p})" for r in commands for p in r.get("antigravity", [])]
    deny += [f"read_file({p})" for r in commands for p in r.get("antigravity_read", [])]
    deny += [f"write_file({p})" for p, _ in paths]
    return json.dumps(dict(permissions=dict(deny=deny)), indent=2)


def unenforced(agent, commands, paths):
    missing = [r["what"] for r in commands if not r.get(RULE_KEY[agent])]
    if agent == "codex":
        missing.append("edit the protected paths")
    return missing


def manual_steps(agents, commands, paths):
    """Markdown for the agents set up by hand: Antigravity CLI, Gemini CLI, and any other (Copilot CLI
    included)."""
    out = []
    if "antigravity" in agents:
        out += [
            "### Antigravity CLI",
            "",
            "Antigravity keeps rules in three scopes: Global (`~/.gemini/antigravity-cli/settings.json`),",
            "Project and Shared. Its docs don't say where Project rules are stored, so they can't be written",
            "for you. In `agy`, run `/permissions`, pick the Project scope, and add each deny rule below; or",
            "merge them into the Global file, where they apply in every project. Its rules match a command",
            "by whole words from its start, so it can't stop an agent from these: "
            + "; ".join(r["what"].split(" (")[0] for r in commands if not r.get("antigravity")) + ".",
            "Its docs say a `read_file` rule covers everything inside a directory, and `write_file` works",
            "\"the same\", but not whether `~` is expanded: if `/permissions` shows it unexpanded, give",
            "the full path.",
            "",
            "```json",
            antigravity_permissions(commands, paths),
            "```",
            "",
        ]
    if "gemini-cli" in agents:
        out += [
            "### Gemini CLI",
            "",
            "Antigravity CLI replaced Gemini CLI on 2026-06-18, except for Code Assist licences and paid API",
            "keys. Gemini CLI would read project policies from `.gemini/policies/`, but its docs say that tier",
            "doesn't work at present (google-gemini/gemini-cli#18186). Put these rules in",
            f"`~/.gemini/policies/{SLUG}.toml` instead (they then apply in every project):",
            "",
            "```toml",
            gemini_policy(commands, paths).rstrip(),
            "```",
            "",
        ]
    if "other" in agents:
        out += [
            "### Any other agent",
            "",
            "1. Make sure it reads `AGENTS.md` (most agents do; otherwise tell it to at the start).",
            "2. If it can deny commands, deny any command that would:",
            *[f"   - {r['what']}" for r in commands],
            "3. If it can deny edits by path, deny edits to:",
            *[f"   - `{p}/` ({why})" if not is_file(p) else f"   - `{p}` ({why})" for p, why in paths],
            "4. Whatever it can't deny rests on `AGENTS.md`, and for the documents on the git hooks, which run",
            "   whichever agent commits.",
            "",
            "GitHub Copilot CLI has no project-level rules file. Start it with",
            "`copilot " + " ".join(f"--deny-tool '{p}'" for r in commands for p in r.get("copilot", [])) + "`",
            "(or add those to `~/.copilot/`); it can't deny flags or paths.",
            "",
        ]
    return "\n".join(out)


def write_agent_rules(agents, data):
    commands, paths = agent_rules(agents, data)
    writers = dict(zip(FILE_AGENTS, [write_claude, write_codex, write_grok, write_opencode], strict=True))
    rows = []
    for agent in agents:
        if agent in writers:
            path = writers[agent](commands, paths)
            missing = unenforced(agent, commands, paths)
            note = {
                "codex": " (loaded once you trust the project)",
                "grok-build": " (its docs don't say what `*` matches: check that the `*…*` rules hold)",
            }.get(agent, "")
            rows.append(f"| {AGENT_NAMES[agent]} | `{path}`{note} | {'; '.join(missing) or 'nothing'} |")
        else:
            rows.append(f"| {AGENT_NAMES[agent]} | set up by hand: see below | |")
    if "claude-code" not in agents:
        pathlib.Path("CLAUDE.md").unlink()
    manual = manual_steps(agents, commands, paths)
    numbered = [f"{i}. {r['what']}" for i, r in enumerate(commands, 1)]
    numbered.append(f"{len(numbered) + 1}. edit " + ", ".join(f"`{p}`" for p, _ in paths))
    doc = "\n".join([
        "# Coding agents",
        "",
        "`AGENTS.md` has this project's conventions, for any coding agent (`CLAUDE.md`, if there is one,",
        "just imports it). Agents also may not, and where their config allows it are stopped from:",
        "",
        *numbered,
        "",
        "## Where that's enforced",
        "",
        "Written when the project was made, from the list in the template's `hooks/post_gen_project.py`:",
        "",
        "| Agent | Rules | Not enforced there |",
        "|---|---|---|",
        *rows,
        "",
        "What an agent can't enforce rests on `AGENTS.md`. To add an agent later, write its file the same",
        "way, or follow the steps below.",
        "",
        *(["## Set up by hand", "", manual] if manual else []),
    ])
    pathlib.Path("docs/agent-setup.md").write_text(doc.rstrip() + "\n")
    return manual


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
else:
    shutil.rmtree("src")

# AGENTS.md holds the conventions for every coding agent. Each chosen agent also gets its deny rules,
# where it reads them from a project file, and docs/agent-setup.md says what's left to do by hand.
AGENTS = ["{{ cookiecutter.agent }}"] + [
    a for a in dict.fromkeys(re.split(r"[\s,]+", "{{ cookiecutter.additional_agents }}".lower()))
    if a and a not in ("no", "none", "{{ cookiecutter.agent }}")
]
MANUAL = write_agent_rules(AGENTS, data=not SOFTWARE)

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

if MANUAL:
    print("Some of the coding agents chosen are set up by hand (also in docs/agent-setup.md):\n")
    print(MANUAL)
if SOFTWARE:
    print("Next: cd {{ cookiecutter.project_slug }} && make apt && make")
else:
    print("Next: cd {{ cookiecutter.project_slug }} && make apt && make mounts && make")
