"""Generate Starlight pages from the release checkout's reader-facing guides."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
OUTPUT = Path(os.environ.get("DOCS_CONTENT_DIR", SITE / "src/content/docs"))
VOLUME = os.environ.get("DOCS_EDITION") == "volume"
REFERENCES = set((ROOT / "docs/manual/reference-files.txt").read_text().splitlines())
PAGES = {
    "docs/onboarding/README.md": ("onboarding", "Onboarding overview"),
    "docs/onboarding/SYSTEM_REQUIREMENTS.md": ("system-requirements", "System requirements"),
    "docs/onboarding/STORAGE_COMPATIBILITY.md": ("storage-compatibility", "Storage compatibility"),
    "docs/onboarding/INSTALLATION.md": ("installation", "Installation and resume"),
    "docs/onboarding/TROUBLESHOOTING.md": ("onboarding-troubleshooting", "Common onboarding issues"),
    "docs/onboarding/RECOVERY.md": ("onboarding-recovery", "Installation recovery"),
    "docs/onboarding/FIRST_RUN_CHECKLIST.md": ("first-run-checklist", "First-run checklist"),
    "knowledge/START_HERE.md": ("start-here", "Find the Moonberry Express"),
    "knowledge/ADD_YOUR_FIRST_FILE.md": ("add-your-first-file", "Add your first file"),
    "GETTING_STARTED.md": ("first-run", "First run"),
    "docs/RECOVERY.md": ("restore", "Back up and restore"),
    "docs/COMMAND_LINE_TOOLS.md": ("cli-setup", "Set up Git and Make"),
    "TECHNICAL_GUIDE.md": ("commands", "Command-line workflows"),
    "docs/OFFLINE_REBUILD.md": ("offline-rebuild", "Rebuild offline"),
    "docs/OLLAMA_OFFLINE_SETUP.md": ("ollama-setup", "Set up Ollama offline"),
    "docs/M7_PORTABILITY_RECOVERY.md": ("portability", "Move or recover a kit"),
}
LINK = re.compile(r'\[([^\]]+)\]\(([^()\s]+)\)')

def publish(source, content):
    def replace(match):
        label, url = match.groups()
        parts = urlsplit(url)
        if parts.scheme or not parts.path:
            return match.group()
        target = (source.parent / parts.path).resolve().relative_to(ROOT).as_posix()
        if target in PAGES:
            suffix = "#" + parts.fragment if parts.fragment else ""
            return f"[{label}](/docs/{PAGES[target][0]}/{suffix})"
        if VOLUME and target in REFERENCES:
            return f"[{label}](/docs/references/{target})"
        # Release evidence and internal project references stay in the kit.
        return label

    sections = re.split(r'(?ms)(^```[^\n]*\n.*?^```[ \t]*$)', content)
    return "".join(text if i % 2 else LINK.sub(replace, text) for i, text in enumerate(sections))

OUTPUT.mkdir(parents=True, exist_ok=True)
for filename, (slug, title) in PAGES.items():
    source = ROOT / filename
    heading, body = source.read_text().split("\n", 1)
    if not heading.startswith("# "):
        raise ValueError(f"Expected a page title in {filename}")
    (OUTPUT / f"{slug}.md").write_text(f"---\ntitle: {json.dumps(title)}\n---\n" + publish(source, body))

(OUTPUT / "index.md").write_text((SITE / "src/overview.md").read_text())
