"""Exercise the actual workflow filter against GitHub attribution fixtures."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/release-guards.yml'


class ReleaseIdentityTests(unittest.TestCase):
    def accepted(self, message='', *, author='arelis-offlink', committer='web-flow',
                 event='push', count=1, head='candidate'):
        expression = re.search(r"jq -e '(.*?)' \|\|", WORKFLOW.read_text(), re.S).group(1)
        fixture = [{'total_commits': count, 'commits': [{
            'sha': 'candidate', 'author': {'login': author},
            'committer': {'login': committer}, 'commit': {'message': message}}]}]
        result = subprocess.run(
            ['jq', '-e', expression], input=json.dumps(fixture), text=True,
            capture_output=True, env={**os.environ, 'HEAD_SHA': head,
                                      'GITHUB_EVENT_NAME': event}, check=False)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode == 0

    def test_github_squash_self_attribution(self):
        for name in ('arelis-offlink', 'Offlink Release Agent'):
            with self.subTest(name=name):
                self.assertTrue(self.accepted(
                    f'Merge\n\nCo-authored-by: {name} <359885283+arelis-offlink@users.noreply.github.com>'))
        self.assertTrue(self.accepted('Normal PR commit', committer='arelis-offlink', event='pull_request'))

    def test_trailers_cannot_add_another_identity(self):
        own = 'Co-authored-by: Offlink Release Agent <359885283+arelis-offlink@users.noreply.github.com>'
        for message in (own.replace('359885283', '1'),
                        own.replace('Offlink Release Agent', 'Unapproved Agent'),
                        own + '\nCo-authored-by: Stranger <stranger@example.invalid>',
                        own.replace('users.noreply.github.com', 'example.invalid')):
            with self.subTest(message=message):
                self.assertFalse(self.accepted(message))
        self.assertFalse(self.accepted(own, event='pull_request'))
        self.assertFalse(self.accepted(own, committer='arelis-offlink'))

    def test_actor_and_complete_comparison_still_required(self):
        for params in ({'author': 'stranger'}, {'committer': 'stranger'},
                       {'count': 2}, {'head': 'different'}):
            with self.subTest(params=params):
                self.assertFalse(self.accepted(**params))

    def test_stacked_comparison_covers_release_ancestry(self):
        script = re.search(r'        run: \|\n(.*?)\n  release-bundle',
                           WORKFLOW.read_text(), re.S).group(1)
        script = '\n'.join(line[10:] for line in script.splitlines())
        # Exercise the actual workflow shell with a deterministic GitHub API.
        for event, base_ref, expected in (
                ('pull_request', 'codex/release-quality-hardening', 'release-tip'),
                ('pull_request', 'codex/documentation-consolidation-40', 'release-tip'),
                ('pull_request', 'release', 'event-base'),
                ('push', '', 'event-base')):
            with self.subTest(event=event, base_ref=base_ref), tempfile.TemporaryDirectory() as tmp:
                gh = Path(tmp) / 'gh'
                gh.write_text("#!/bin/bash\n"
                              "if [[ \"$2\" == */git/ref/heads/release ]]; then\n"
                              "  echo release-tip\nelse\n"
                              "  printf '%s\\n' \"$*\" > \"$CAPTURE\"\n"
                              "  echo '[{\"total_commits\":1,\"commits\":[{\"sha\":\"candidate\",\"author\":{\"login\":\"arelis-offlink\"},\"committer\":{\"login\":\"arelis-offlink\"},\"commit\":{\"message\":\"test\"}}]}]'\nfi\n")
                gh.chmod(0o755)
                capture = Path(tmp) / 'calls'
                result = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', script],
                    capture_output=True, text=True, env={**os.environ,
                        'PATH': tmp + os.pathsep + os.environ['PATH'],
                        'CAPTURE': str(capture), 'AUTHOR': 'arelis-offlink',
                        'GITHUB_REPOSITORY': 'example/kit', 'HEAD_SHA': 'candidate',
                        'BASE_SHA': 'event-base', 'BASE_REF': base_ref,
                        'GITHUB_EVENT_NAME': event})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f'compare/{expected}...candidate?', capture.read_text())
