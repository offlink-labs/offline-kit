"""Check a relocated release manual through file URLs in an offline Chrome context."""
import argparse
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright


CHAPTERS = {
    "first-run": "bash bootstrap.sh plan",
    "restore": "make backup-restore",
    "offline-rebuild": "bootstrap.sh developer-tools",
    "troubleshooting": "make index-verify",
    "commands": "make index",
    "release-acceptance": "make -f Makefile.acceptance",
    "release-rollback": "--baseline fixture",
    "traffic-reporting": "node scripts/traffic.mjs export",
}


# These bookmarks are still used by earlier setup bundles and launcher errors.
BOOKMARKS = {
    "onboarding": "first-run.html",
    "installation": "first-run.html#2-put-the-project-on-the-ssd",
    "system-requirements": "first-run.html#what-you-need",
    "storage-compatibility": "first-run.html#1-prepare-the-ssd",
    "first-run-checklist": "first-run.html#7-try-it-without-internet",
    "onboarding-troubleshooting": "troubleshooting.html#catalog-recovery",
    "onboarding-recovery": "troubleshooting.html#resume-setup",
    "cli-setup": "offline-rebuild.html#before-git-or-make-on-a-new-mac",
    "ollama-setup": "offline-rebuild.html#start-ollama",
    "portability": "offline-rebuild.html#alternate-paths-and-accounts",
}


def check(root):
    root = root.resolve(strict=True)
    targets = set()
    network = []
    failures = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        context = browser.new_context(offline=True, service_workers="block")
        context.set_default_timeout(5000)
        page = context.new_page()
        page.on("request", lambda req: network.append(req.url)
                if urlsplit(req.url).scheme in {"http", "https"} else None)
        page.on("requestfailed", lambda req: failures.append(req.url))
        page.on("pageerror", lambda error: failures.append(str(error)))

        def check_targets():
            urls = page.locator("a[href],script[src],link[href],img[src]").evaluate_all(
                "(els) => els.map(el => el.href || el.src)")
            for url in urls:
                parts = urlsplit(url)
                if parts.scheme != "file":
                    continue
                path = Path(unquote(parts.path)).resolve()
                assert path.is_relative_to(root) and path.is_file(), f"Invalid packaged link: {url}"
                if path.suffix == ".html" and parts.fragment:
                    assert f'id="{unquote(parts.fragment)}"' in path.read_text(), url
                targets.add(url)

        for name, phrase in CHAPTERS.items():
            page.goto((root / "index.html").as_uri())
            assert page.evaluate("navigator.onLine") is False
            check_targets()
            link = page.get_by_role("navigation", name="Main", exact=True).locator(f'a[href="{name}.html"]')
            expect(link, f"Missing chapter navigation: {name}").to_be_visible()
            link.click()
            expect(page).to_have_url((root / f"{name}.html").as_uri())
            expect(page.get_by_role("main"), f"Missing required content in {name}: {phrase}").to_contain_text(phrase)
            assert page.evaluate("Array.from(document.styleSheets).some(s => s.href?.startsWith('file:'))")
            check_targets()

        for slug, destination in BOOKMARKS.items():
            chapter = root / f"{slug}.html"
            assert chapter.is_file(), f"Missing handbook bookmark: {slug}"
            page.goto(chapter.as_uri())
            assert page.locator(f'main a[href="{destination}"]').count(), f"Missing link from {slug} to {destination}"

        # Required P0 specialist contracts must survive Markdown link rewriting.
        for source, destinations in {
            "commands": ("content-contracts.html", "technical-record.html"),
            "search-coverage": ("directory-contract.html", "reader-contract.html", "repository-contract.html"),
            "app-handoffs": ("app-contract.html", "google-contract.html"),
            "contributing": ("app-contract.html",),
            "specialist-tests": ("measurement-record.html", "trial-record.html", "music-contract.html", "regional-contract.html"),
            "map-operations": ("map-pilot-record.html", "regional-contract.html"),
            "release-acceptance": ("m1-acceptance-record.html",),
            "content-catalog": ("catalog-contract.html", "receipt-contract.html",
                                "index-contract.html", "citation-contract.html"),
        }.items():
            page.goto((root / f"{source}.html").as_uri())
            for destination in destinations:
                link = page.locator(f'main a[href="{destination}"]')
                assert link.count(), f"Missing specialist destination: {source} -> {destination}"
                link.first.click()
                expect(page).to_have_url((root / destination).as_uri())
                expect(page.get_by_role("main")).to_be_visible()
                page.go_back()

        # Required inputs must remain links, and every attachment must retain its bytes.
        checkout = Path(__file__).resolve().parents[2]
        required = json.loads((checkout / "docs/manual/required-attachments.json").read_text())
        for source, names in required.items():
            page.goto((root / f"{source}.html").as_uri())
            for name in names:
                destination = f"references/{name}"
                assert page.locator(f'main a[href="{destination}"]').count(), (
                    f"Missing task input: {source} -> {destination}")
        for name in (checkout / "docs/manual/reference-files.txt").read_text().splitlines():
            attachment = root / "references" / name
            assert attachment.is_file(), f"Missing attachment: {name}"
            assert attachment.read_bytes() == (checkout / name).read_bytes(), f"Changed attachment: {name}"

        # Inspect supplementary handbook pages as well as the primary chapters.
        for chapter in sorted(root.glob("*.html")):
            page.goto(chapter.as_uri())
            check_targets()
        page.goto((root / "first-run.html").as_uri())
        for destination in ("sample-ticket.html", "first-file.html", "alpha-5.html#optional-upgrade-from-alpha4"):
            assert page.locator(f'main a[href="{destination}"]').count(), f"Missing first-run link: {destination}"
        page.get_by_role("button", name="Search", exact=True).click()
        dialog = page.get_by_role("dialog", name="Search the handbook")
        field = dialog.get_by_role("searchbox")
        field.fill("backup")
        result = dialog.get_by_role("link", name="Back up and restore", exact=True)
        expect(result, "Offline search did not return the restore chapter").to_be_visible()
        result.click()
        expect(page).to_have_url((root / "restore.html").as_uri())
        expect(page.get_by_role("main")).to_contain_text(CHAPTERS["restore"])
        page.keyboard.press("Control+k")
        field.fill("FileVault")
        expect(dialog.get_by_role("link", name="Back up and restore", exact=True),
               "Offline search did not index chapter text").to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        assert not network, network
        assert not failures, failures
        print(f"Passed {len(CHAPTERS)} chapters, offline search and {len(targets)} local targets. "
              "Zero HTTP(S) requests or browser failures.")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manual", type=Path)
    check(parser.parse_args().manual)
