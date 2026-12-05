"""Interactive operator for the pinned revision 7 M1 bundle. Run with macOS Python."""
import datetime
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

SSD = Path("/Volumes/OFFLINE-KIT")
BUNDLE = SSD / "M1-maps-r7"
SESSION_PARENT = Path("/private/tmp")
BUILD = "408e21df6dc8cdc4927aed1937306eda845aea0a"
GATES = ["MAP-01 worldwide viewer", "MAP-02 regional maps", "MAP-03 initial import",
         "MAP-03 remount", "MAP-05 search", "MAP-05 interaction and recovery"]


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def ask(prompt):
    return input("\n" + prompt + "\n> ").strip()


def confirm(prompt):
    if ask(prompt + " Type YES to continue.") != "YES":
        raise RuntimeError("Stopped at operator checkpoint: " + prompt)


def verdict(prompt):
    while True:
        answer = ask(prompt + " [Pass / Fail / Incomplete; Return = Incomplete]").lower()
        if answer in ("pass", "fail", "incomplete", ""):
            return answer.capitalize() or "Incomplete"


def volume_id():
    raw = subprocess.check_output(["diskutil", "info", "-plist", str(SSD)])
    data = plistlib.loads(raw)
    if data.get("MountPoint") != str(SSD) or not data.get("VolumeUUID"):
        raise RuntimeError("Expected the unlocked OFFLINE-KIT volume")
    return data["VolumeUUID"]


class Session:
    def __init__(self):
        self.path = Path(tempfile.mkdtemp(prefix="m1-maps-r7.", dir=SESSION_PARENT))
        self.index = self.path / "RESULTS-INDEX.md"
        for name in ("RESULTS-INDEX.md", "OPERATOR-CHECKLIST.md"):
            shutil.copy2(BUNDLE / name, self.path / name)
        print("Local results index:", self.index, flush=True)
        self.count = 0

    def save(self, text):
        temp = self.index.with_suffix(".tmp")
        temp.write_text(text)
        temp.replace(self.index)

    def note(self, label, message):
        self.save(self.index.read_text() + f"\n- {now()} **{label}** {message}\n")

    def row(self, key, tail):
        lines = self.index.read_text().splitlines()
        i = next(i for i, line in enumerate(lines) if line.startswith("| " + key + " |"))
        cells = lines[i].split("|")[1:-1]
        cells[-len(tail):] = [str(x).replace("|", " / ").replace("\n", " ") for x in tail]
        lines[i] = "| " + " | ".join(x.strip() for x in cells) + " |"
        self.save("\n".join(lines) + "\n")

    def run(self, label, args, cwd="/", env=None):
        self.count += 1
        log = self.path / f"{self.count:02d}-{label}.log"
        print(f"\n{label} — log: {log}", flush=True)
        self.note(label, f"Started; log `{log.name}`")
        with log.open("xb") as out:
            with subprocess.Popen(list(map(str, args)), cwd=cwd, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT) as proc:
                try:
                    while True:
                        block = os.read(proc.stdout.fileno(), 65536)
                        if not block:
                            break
                        out.write(block)
                        out.flush()
                        if label != "checksums":
                            sys.stdout.buffer.write(block)
                            sys.stdout.buffer.flush()
                except BaseException:
                    proc.terminate()
                    raise
                rc = proc.wait()
        self.note(label, f"Exit {rc}; log `{log.name}`")
        return rc

    def checked(self, label, args, **kw):
        if self.run(label, args, **kw):
            raise RuntimeError(label + " failed; inspect the indexed log")

    def collect(self, label, args, parent, marker):
        before = set(parent.glob("*/" + marker))
        rc = self.run(label, args)
        new = set(parent.glob("*/" + marker)) - before
        if len(new) == 1:
            return rc, new.pop().parent
        self.note(label, "Could not identify a unique fresh evidence directory")
        return rc, None

    def gate(self, number, evidence, tech, prompt):
        key = GATES[number]
        self.row(key, [evidence, tech, "Incomplete"])
        manual = verdict(prompt)
        notes = ask("Enter observations, screenshots, reviewer decision or first missing/failed check.")
        self.row(key, [evidence, tech, manual])
        self.note(key, notes or "No additional observations")
        return tech, manual


def read_report(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def technical(rc, passed):
    if rc or passed is False:
        return "Fail"
    return "Pass" if passed is True else "Incomplete"


def main():
    if sys.version_info < (3, 9) or not sys.stdin.isatty():
        raise RuntimeError("Use macOS Python 3.9+ in an interactive Terminal")
    os.chdir("/")
    uid = volume_id()
    raw = subprocess.check_output(["/bin/bash", "-c",
        'source "$1" && exec /usr/bin/python3 -c \'import os,json; print(json.dumps(dict(os.environ)))\'',
        "environment", str(BUNDLE / "environment.sh")])
    os.environ.update(json.loads(raw))
    os.environ["PYTHONUNBUFFERED"] = "1"
    repo, kit, py, node, v4 = [Path(os.environ[k]) for k in ("REPO", "KIT", "PY", "NODE", "V4")]
    scripts = repo / "scripts"
    launcher = ["bash", kit / "MAP-02 Acceptance.command"]
    model = ["bash", SSD / "offline-kit/bootstrap.sh"]
    s = Session()
    start = now()
    s.row("Session ID, start/end and time zone", [f"{s.path.name}; started {start}"])
    try:
        chip = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        memory = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]))
        if chip != "Apple M1" or memory != 8 * 1024**3:
            raise RuntimeError("An 8 GB Apple M1 is required")
        for label, args in [("macOS", ["sw_vers"]), ("Chrome", [os.environ["CHROME_PATH"], "--version"]),
                            ("Python", [py, "--version"]), ("Node", [node, "--version"])]:
            s.checked(label, args)
        s.row("Chip, RAM, macOS version/build, Chrome, Python and Node",
              ["Apple M1, 8 GB; see version logs 01–04"])
        if subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip() != BUILD:
            raise RuntimeError("Wrong checkout revision")
        s.checked("clean-checkout", ["git", "-C", repo, "diff", "--quiet", "HEAD", "--"])
        free = min(shutil.disk_usage(s.path).free, shutil.disk_usage(SSD).free)
        if free < 2 * 1024**3:
            raise RuntimeError("Need 2 GiB free on the Mac and the SSD")
        s.checked("checksums", ["shasum", "-a", "256", "-c", "M1-maps-r7/preparation/candidate.sha256"], cwd=SSD)
        s.checked("pip-check", [py, "-m", "pip", "--disable-pip-version-check", "check"])
        s.checked("MAP02-preflight", launcher + ["--preflight"])
        s.row("Commit, checksum result, free space, background load",
              [f"{BUILD}; checksums passed; minimum free {free // 1024**2} MiB; " + ask("Background load?")])
        s.row("Operator role, reviewer role and review date", [ask("Operator and reviewer roles, review date or pending?")])
        print("In a second Terminal (keep its current directory outside the SSD), use:\n"
              "cd /\nsource /Volumes/OFFLINE-KIT/M1-maps-r7/environment.sh\n"
              'PYTHONPATH="$REPO/src" "$PY" -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8769\n'
              "Open http://127.0.0.1:8769/ for visible checks. Ctrl-C stops this server.")
        s.checked("model-start", model + ["start"])
        confirm("Verify a cited local Chat response. Stop the visible server and quit Chrome.")
        s.checked("model-stop", model + ["stop"])
        prior = ask("Record previous network settings and adapters.")
        confirm("Connect power, quit heavy apps, disable Wi-Fi, Ethernet, VPN and tethering. Keep loopback.")
        offline = now()
        s.row("Offline interval, adapters checked, network restored", [f"From {offline}; {prior}; restoration pending"])
        print("MAP-01: follow the runner prompts. Use the second Terminal for visible checks. "
              "Start Ollama for Chat and stop it and the visible server before timed measurements or ejection. "
              "Use normal eject at the physical prompt; observe absence and remount at the same path.\n"
              'Model: bash "$SSD/offline-kit/bootstrap.sh" start  (or stop)\n'
              'Eject: cd / && bash "$SSD/offline-kit/scripts/eject_offline.sh"')
        results = {}
        rc, d = s.collect("MAP01", ["/usr/bin/python3", scripts / "run_map01_m1_acceptance.py"],
                          repo / "docs/evidence/maps/map01/m1", "preflight.json")
        results["MAP-01"] = [s.gate(0, d or "See MAP01 log", technical(rc, read_report(d/"browser.json").get("m1AcceptancePassed") if d else None),
            "Review M4 Atlanta, Catalog, Chat, pressure, attribution, Retry/reopen, and physical loss/recovery.")]
        if volume_id() != uid:
            raise RuntimeError("Original volume must be remounted")
        rc, d = s.collect("MAP02", launcher + ["--run"], kit / "evidence", "m1-report.json")
        t = technical(rc, read_report(d/"m1-report.json").get("automated_passed") if d else None)
        s.row(GATES[1], [d or "See MAP02 log", t, "Incomplete"])
        if d:
            shutil.copy2(kit / "manual-results.template.json", d / "manual-results.json")
        print("MAP-02: in the second Terminal run the following, then open http://127.0.0.1:8778/.\n"
              'bash "$KIT/MAP-02 Acceptance.command" --viewer\n'
              "Check all three regions and save screenshots. Stop the server before each file change.\n"
              'cd "$KIT"; export MAP02_PYTHON="$PY"; sed -n \'/^## 3\\./,/^## 4\\./p\' README.md\n'
              "Follow those missing/corrupt/restore steps on the disposable Atlanta file. "
              "Afterward stop the server and run cd / in that terminal.")
        if d:
            print("Fill in", d/"manual-results.json")
        confirm("Original Atlanta file restored and server stopped?")
        restored = s.run("MAP02-restored-preflight", launcher + ["--preflight"])
        results["MAP-02"] = [s.gate(1, d or "See MAP02 log", "Fail" if restored else t,
            "Review regional thresholds, screenshots, recovery, manual-results.json and restoration log.")]
        if restored:
            raise RuntimeError("Restore the disposable Atlanta archive before continuing")
        base = [py, scripts/"run_map03_r7.py", "--package-id", "portugal-area-candidate", "--edition", "2026-11-16-z11"]
        print("MAP-03: consent to the disposable cycle. At its prompt check Catalog and Chat on port 8768. "
              "Stop Ollama and close the browser before ejection.")
        rc, d = s.collect("MAP03-run", base + ["--phase","run"], repo/"docs/evidence/maps/map03/m1","evaluation.json")
        tech = technical(rc, read_report(d/"evaluation.json").get("technical_passed") if d else None)
        results["MAP-03"] = [s.gate(2, d or "See MAP03-run log", tech, "Review initial import, source preservation, Catalog and Chat.")]
        if tech == "Pass":
            confirm("Close all SSD files and servers. Ready for the normal physical eject now?")
            s.checked("MAP03-eject", ["bash", SSD/"offline-kit/scripts/eject_offline.sh"])
            confirm("Observe loss, physically disconnect, reconnect and unlock the SSD. Remounted?")
            if volume_id() != uid:
                raise RuntimeError("Remounted volume UUID differs")
            decision = ask("Matching distribution-decision JSON path (Return if pending)?")
            rc = s.run("MAP03-resume", base + ["--phase","resume","--report-dir",d] +
                       (["--license-review", decision] if decision else []))
            r = read_report(d/"evaluation.json")
            tech = r.get("resume_technical",{}).get("technical_passed")
            if (tech is True and r.get("remount", {}).get("volume_uuid_matches") is True
                    and r.get("remount", {}).get("mount_loss_and_recovery_passed") is True
                    and r.get("phase_status") in ("passed","incomplete")):
                status = "Pass"
            else:
                status = technical(rc, False if tech is True else tech)
            s.note("MAP03 distribution", str(r.get("license_review",{}).get("status","pending")))
            results["MAP-03"].append(s.gate(3, d, status,
                "Review volume UUID/digest, loss/recovery, ranges and hash-specific distribution approval. Pending = Incomplete."))
            if r.get("passed") is not True:
                results["MAP-03"].append(("Incomplete","Incomplete"))
        else:
            s.row(GATES[3], ["Phase 1 did not pass","Incomplete","Incomplete"])
            results["MAP-03"].append(("Incomplete","Incomplete"))
        print("MAP-05: start DNS capture in a separate Terminal before search (Ctrl-C ends capture):\n"
              f"cd / && sudo tcpdump -i pktap,all -n -tttt '(port 53 or port 5353 or port 853)' "
              f"> {s.path}/dns.txt 2> {s.path}/dns-summary.txt\n"
              "In the second Terminal start the checkout app on port 8769 as above. In Explore maps review and "
              "apply Lisbon v4, digest prefix bef0780d. Restart the server and confirm v4 is active.")
        confirm("Ready to collect MAP-05? Record missing DNS or fixture review as Incomplete.")
        api = s.run("MAP05-api",[py,scripts/"collect_map05_m1.py","--root",repo,"--output",s.path/"api.json"])
        browser = s.run("MAP05-browser",[node,scripts/"collect_map05_browser.mjs"], env=dict(os.environ,
            MAP05_TEST_ORIGIN="http://127.0.0.1:8769",MAP05_TEST_OUTPUT=str(s.path/"browser.json")))
        results["MAP-05"] = [s.gate(4, "api.json, browser.json", technical(api or browser,
            read_report(s.path/"api.json").get("api_evaluator",{}).get("passed") is True and
            read_report(s.path/"browser.json").get("browserChecksPassed") is True),
            "Review active v4, 49 cases, 30 warm requests per scope, latency, index and memory limits, and independent fixture decision.")]
        key = s.run("MAP05-keyboard",[node,scripts/"check_map05_keyboard_v3.mjs",repo,v4,s.path/"keyboard.json","m4-2026-11-11-v4"])
        rec = s.run("MAP05-recovery",[node,scripts/"check_map05_v4_recovery.mjs",repo,v4,s.path/"recovery.json"])
        print("Perform VoiceOver checks (focus, both Seixal matches, Rossio, empty results and confirmations). "
              "Check v2 fallback and v4 restoration. In the disposable workflow observe physical loss and recovery: "
              "stop writers and servers, eject normally, remount, and record screenshots and restart needs. "
              "Stop tcpdump and inspect its trace, interfaces, duration and drops.")
        results["MAP-05"].append(s.gate(5, "keyboard.json, recovery.json; DNS and manual notes below",
            technical(key or rec, all(read_report(s.path/n).get("passed") is True for n in ("keyboard.json","recovery.json"))),
            "Review keyboard, VoiceOver, per-scope baseline/peak memory, DNS and physical recovery. Missing observations = Incomplete."))
        for label, gates in results.items():
            votes = [v for pair in gates for v in pair]
            status = "Fail" if "Fail" in votes else "Incomplete" if "Incomplete" in votes else "Pass"
            s.row(label, [status, "" if status == "Pass" else "See gate notes and command logs", ""])
        restored = ask("Stop servers and Ollama, restore files and prior network settings. Record restoration status.")
        s.row("Offline interval, adapters checked, network restored",[f"{offline} to {now()}; {prior}; {restored}"])
        s.row("Session ID, start/end and time zone",[f"{s.path.name}; {start} to {now()}"])
        if volume_id() != uid:
            raise RuntimeError("Reconnect the original volume to archive results")
        dest = BUNDLE / "results" / s.path.name
        dest.parent.mkdir(exist_ok=True)
        shutil.copytree(s.path,dest)
        if (dest / s.index.name).read_bytes() != s.index.read_bytes():
            raise RuntimeError("Archived index verification failed")
        print("Session complete. Saved index:", dest / s.index.name)
    except BaseException as exc:
        s.note("Session interrupted", str(exc) or type(exc).__name__)
        print("Partial results retained at", s.index, file=sys.stderr)
        raise


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, EOFError, KeyboardInterrupt, subprocess.CalledProcessError) as error:
        sys.exit(str(error) or "Interrupted")
