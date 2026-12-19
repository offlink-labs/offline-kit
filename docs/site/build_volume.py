"""Build a portable Starlight edition without modifying the website build."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

site = Path(__file__).resolve().parent
output = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix=".volume-", dir=site) as directory:
    work = Path(directory)
    shutil.copytree(site / "src", work / "src", ignore=shutil.ignore_patterns("content"))
    for name in ("package.json", "astro.config.mjs"):
        shutil.copyfile(site / name, work / name)
    if (site / "public").exists():
        shutil.copytree(site / "public", work / "public")
    env = {**os.environ, "DOCS_EDITION": "volume", "DOCS_CONTENT_DIR": str(work / "src/content/docs"),
           "DOCS_PUBLIC_DIR": str(work / "public"),
           "ASTRO_TELEMETRY_DISABLED": "1"}
    subprocess.run([sys.executable, str(site / "prepare.py")], env=env, check=True)
    subprocess.run(["node", str(site / "node_modules/astro/bin/astro.mjs"), "build"],
                   cwd=work, env=env, check=True)
    subprocess.run(["node", str(site / "portable.mjs"), str(work / "dist"), str(work / "manual")],
                   check=True)
    refs = site.parent / "manual/reference-files.txt"
    for name in refs.read_text().splitlines():
        target = work / "manual/references" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(site.parents[1] / name, target)
    shutil.copytree(work / "manual", output, dirs_exist_ok=True)
