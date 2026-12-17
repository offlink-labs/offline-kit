"""Generate Starlight pages from the release checkout's reader-facing guides."""
import json
import os
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
OUTPUT = Path(os.environ.get("DOCS_CONTENT_DIR", SITE / "src/content/docs"))
PUBLIC = Path(os.environ.get("DOCS_PUBLIC_DIR", SITE / "public"))
REFERENCES = set((ROOT / "docs/manual/reference-files.txt").read_text().splitlines())
PAGES = {
    'docs/M7_MEASUREMENTS.reference.md': ('measurement-record', 'M1 measurement contract and evidence'),
    'docs/M8_TRIAL.reference.md': ('trial-record', 'M8 trial sampling and historical status'),
    'docs/maps/MAP_13.reference.md': ('regional-contract', 'Regional discovery contract'),
    'docs/maps/MAP_15.reference.md': ('map-pilot-record', 'Regional pilot evidence'),
    'docs/music/CATALOG.reference.md': ('music-contract', 'Music metadata and delivery contract'),

    'docs/ui/APP_INTEGRATIONS.reference.md': ('app-contract', 'App handoff contract and evidence'),
    'docs/ui/GOOGLE_DRIVE.reference.md': ('google-contract', 'Google copy contract'),
    'docs/ui/READER.reference.md': ('reader-contract', 'Reader contract and evidence'),
    'docs/ui/REPOSITORIES.reference.md': ('repository-contract', 'Repository copy contract'),
    'docs/knowledge/knowledge-index.reference.md': ('directory-contract', 'Knowledge Index contract'),

    'TECHNICAL_GUIDE.reference.md': ('technical-record', 'Historical technical scope'),
    'docs/CONTENT.reference.md': ('content-contracts', 'Content contracts and checks'),
    'docs/knowledge/content-catalog-v3.reference.md': ('catalog-contract', 'Catalog schema and migration contract'),
    'docs/knowledge/content-installation-receipts.reference.md': ('receipt-contract', 'Installation receipt contract'),
    'docs/knowledge/content-library-indexing.reference.md': ('index-contract', 'Receipt indexing contract'),
    'docs/knowledge/content-ai-provenance.reference.md': ('citation-contract', 'Citation contract and evidence'),

    "docs/TARGET_M1_ACCEPTANCE.reference.md": ("m1-acceptance-record", "Historical M1 procedures and results"),
    "docs/reviews/PHYSICAL_RELEASE_TESTS.md": ("physical-release-evidence", "Physical release trial evidence"),
    "docs/reference/READER_ACCEPTANCE.md": ("reader-acceptance", "Independent reader checks"),
    "docs/reference/NETWORK_OBSERVATIONS.md": ("network-observations", "Review network captures"),
    "docs/reference/UPDATE_COMPATIBILITY.md": ("update-compatibility", "Update compatibility"),
    "docs/RELEASE_STATUS.md": ("release-status", "Current release decision"),
    "docs/RELEASE_ACCEPTANCE.md": ("release-acceptance", "Review a release"),
    "docs/RELEASE_ROLLBACK.md": ("release-rollback", "Rehearse a release rollback"),
    "docs/TRAFFIC.md": ("traffic-reporting", "Read repository traffic"),
    "docs/maps/CUSTOM_AREAS.md": ("custom-maps", "Save a custom map"),
    "docs/onboarding/README.md": ("onboarding", "Onboarding overview"),
    "docs/onboarding/SYSTEM_REQUIREMENTS.md": ("system-requirements", "System requirements"),
    "docs/onboarding/STORAGE_COMPATIBILITY.md": ("storage-compatibility", "Storage compatibility"),
    "docs/onboarding/INSTALLATION.md": ("installation", "Installation and resume"),
    "docs/onboarding/TROUBLESHOOTING.md": ("onboarding-troubleshooting", "Common onboarding issues"),
    "docs/onboarding/RECOVERY.md": ("onboarding-recovery", "Installation recovery"),
    "docs/onboarding/FIRST_RUN_CHECKLIST.md": ("first-run-checklist", "First-run checklist"),
    "GETTING_STARTED.md": ("first-run", "First run"),
    "knowledge/START_HERE.md": ("sample-ticket", "Find the sample ticket"),
    "knowledge/ADD_YOUR_FIRST_FILE.md": ("first-file", "Add your first file"),
    "docs/releases/v0.1.0-alpha.5.md": ("alpha-5", "Alpha.5 upgrade and rollback"),
    "docs/knowledge/search.md": ("search-coverage", "Search coverage"),
    "docs/ai/models.md": ("local-models", "Local models"),
    "docs/troubleshooting.md": ("troubleshooting", "Troubleshooting"),
    "docs/ai/local-chat.md": ("local-chat", "Ask about saved documents"),
    "docs/music/USER_GUIDE.md": ("music", "Play music from your drive"),
    "docs/ui/APP_INTEGRATIONS.md": ("app-handoffs", "Open files in Mac apps"),
    "docs/contributing.md": ("contributing", "Develop and document Offline Kit"),
    "docs/testing.md": ("specialist-tests", "Run specialist checks"),
    "docs/knowledge/content-catalog-v3.md": ("content-catalog", "Maintain catalogs and receipts"),
    "docs/maps/operations.md": ("map-operations", "Refresh a map catalog"),
    "docs/privacy.md": ("privacy", "Manage your private data"),
    "docs/RECOVERY.md": ("restore", "Back up and restore"),
    "docs/COMMAND_LINE_TOOLS.md": ("cli-setup", "Set up Git and Make"),
    "TECHNICAL_GUIDE.md": ("commands", "Command-line workflows"),
    "docs/OFFLINE_REBUILD.md": ("offline-rebuild", "Check and rebuild the local runtime"),
    "docs/OLLAMA_OFFLINE_SETUP.md": ("ollama-setup", "Set up Ollama offline"),
    "docs/M7_PORTABILITY_RECOVERY.md": ("portability", "M7 portability test record"),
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
        if target in REFERENCES:
            section = f"; source section: {parts.fragment}" if parts.fragment else ""
            return f"[{label} (source file)](/docs/references/{target}){section}"
        # Give repository-only background records a usable location, never an
        # unlabelled plain-text substitute for a link.
        return f"{label} (repository-only: `{target}{'#' + parts.fragment if parts.fragment else ''}`)"

    sections = re.split(r'(?ms)(^```[^\n]*\n.*?^```[ \t]*$)', content)
    return "".join(text if i % 2 else LINK.sub(replace, text) for i, text in enumerate(sections))

# Copy only reviewed attachments. Fail before publishing paths outside the checkout.
for name in sorted(REFERENCES):
    source = (ROOT / name).resolve(strict=True)
    if Path(name).is_absolute() or ".." in Path(name).parts or not source.is_relative_to(ROOT) or not source.is_file():
        raise ValueError(f"Invalid handbook attachment: {name}")
    target = PUBLIC / "references" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)

OUTPUT.mkdir(parents=True, exist_ok=True)
for filename, (slug, title) in PAGES.items():
    source = ROOT / filename
    heading, body = source.read_text().split("\n", 1)
    if not heading.startswith("# "):
        raise ValueError(f"Expected a page title in {filename}")
    if slug == "portability":
        body = "Historical test record. [Check the current move instructions](OFFLINE_REBUILD.md#alternate-paths-and-accounts).\n\n" + body
    (OUTPUT / f"{slug}.md").write_text(f"---\ntitle: {json.dumps(title)}\n---\n" + publish(source, body))

(OUTPUT / "index.md").write_text((SITE / "src/overview.md").read_text())
