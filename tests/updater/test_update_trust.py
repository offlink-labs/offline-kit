"""Publisher verification with disposable keys and offline files only."""
from datetime import timedelta
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest import mock

from src.offline_kit import update_trust as trust
from update_fixtures import UpdateFixture, NOW, sign


class UpdateTrustTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = UpdateFixture(Path(temporary.name) / 'bundle')

    def verify(self, **changes):
        arguments = {'trusted_root':self.fixture.trusted_root,'trusted_metadata':{},
                     'now':NOW,'expected_platform':'macos-arm64'}
        arguments.update(changes)
        with mock.patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')):
            return trust.verify_bundle(self.fixture.directory, **arguments)

    def test_valid_release_is_hash_bound_immutable_and_offline(self):
        result = self.verify()
        self.assertEqual(result.descriptor,self.fixture.descriptor)
        self.assertEqual(result.archive,self.fixture.target_bytes[result.descriptor['archive']])
        self.assertEqual(set(result.newmetadata),{'root.json','targets.json','snapshot.json','timestamp.json'})
        result.descriptor['version']='modified'
        result.newmetadata.clear()
        self.assertEqual(result.descriptor['version'],'v0.1.0-beta.1')
        self.assertEqual(len(result.newmetadata),4)

    def test_each_tampered_target_is_rejected(self):
        for path in self.fixture.target_bytes:
            with self.subTest(path=path):
                target=self.fixture.target_path(path)
                original=target.read_bytes()
                target.write_bytes(original+b'tampered')
                with self.assertRaises(trust.TrustError): self.verify()
                target.write_bytes(original)

    def test_insufficient_target_or_initial_root_signatures_are_rejected(self):
        self.fixture.republish(target_signers=self.fixture.keys['targets'][:1])
        with self.assertRaises(trust.TrustError):self.verify()
        self.fixture.republish()
        root=sign(self.fixture.root,self.fixture.keys['root'][:1])
        with self.assertRaises(trust.TrustError):self.verify(trusted_root=root)

    def test_descriptor_policy_failures_are_rejected(self):
        for change in ({'channel':'stable'},{'platform':'linux-x64'},{'ui_schema':2},
                       {'sequence':True},{'from_inventory_sha256':'bad'},{'archive':'../escape'}):
            with self.subTest(change=change):
                self.fixture.publish(descriptor_changes=change)
                with self.assertRaises(trust.TrustError):self.verify()

    def test_expiry_future_issuance_and_excessive_lifetime(self):
        with self.assertRaises(trust.TrustError):self.verify(now=NOW+timedelta(days=8))
        with self.assertRaises(trust.TrustError):self.verify(now=NOW-timedelta(seconds=1))
        self.fixture.metadata['targets'].signed.expires=NOW+timedelta(days=91)
        self.fixture.republish()
        with self.assertRaises(trust.TrustError):self.verify()

    def test_missing_snapshot_member_and_unknown_key_are_rejected(self):
        self.fixture.metadata['snapshot'].signed.meta.clear()
        raw=sign(self.fixture.metadata['snapshot'],self.fixture.keys['snapshot'])
        (self.fixture.directory/'metadata/1.snapshot.json').write_bytes(raw)
        with self.assertRaises(trust.TrustError):self.verify()
        self.fixture.republish(target_signers=self.fixture.keys['root'][:2])
        with self.assertRaises(trust.TrustError):self.verify()

    def test_root_rotation_requires_old_and_new_thresholds(self):
        updated_root=self.fixture.rotate()
        result=self.verify()
        self.assertEqual(result.newmetadata['root.json'],updated_root)
        invalid=sign(self.fixture.root,self.fixture.keys['root'][:2])
        (self.fixture.directory/'metadata/2.root.json').write_bytes(invalid)
        with self.assertRaises(trust.TrustError):self.verify()

    def test_expired_bootstrap_root_can_rotate_to_fresh_authorized_root(self):
        self.fixture.root.signed.unrecognized_fields['issued_at']=(NOW-timedelta(days=366)).isoformat().replace('+00:00','Z')
        self.fixture.root.signed.expires=NOW-timedelta(days=1)
        self.fixture.trusted_root=sign(self.fixture.root,self.fixture.keys['root'][:2])
        with self.assertRaises(trust.TrustError):self.verify()
        rotated=self.fixture.rotate()
        self.assertEqual(self.verify().newmetadata['root.json'],rotated)

    def test_each_role_lifetime_cap_is_enforced(self):
        for role, days in trust.LIFETIMES.items():
            with self.subTest(role=role):
                metadata=self.fixture.root if role=='root' else self.fixture.metadata[role]
                original=metadata.signed.expires
                metadata.signed.expires=NOW+timedelta(days=days,seconds=1)
                signers=self.fixture.keys[role][:2]
                raw=sign(metadata,signers)
                with self.assertRaisesRegex(trust.TrustError,'lifetime'):
                    trust._metadata_policy(raw,role,NOW)
                metadata.signed.expires=original

    def test_metadata_rollback_rejected(self):
        self.fixture.publish(metadata_version=2,sequence=2)
        trusted=self.verify()
        self.fixture.publish(metadata_version=1,sequence=1)
        with self.assertRaises(trust.TrustError):self.verify(trusted_metadata=trusted.newmetadata)

    def test_links_and_role_key_reuse_rejected(self):
        path=self.fixture.target_path('release.json')
        outside=self.fixture.directory.parent/'outside'
        path.rename(outside)
        path.symlink_to(outside)
        with self.assertRaises(trust.TrustError):self.verify()
        path.unlink();outside.rename(path)
        self.fixture.root.signed.roles['targets'].keyids=list(self.fixture.root.signed.roles['root'].keyids)
        raw=sign(self.fixture.root,self.fixture.keys['root'][:2])
        with self.assertRaises(trust.TrustError):self.verify(trusted_root=raw)

    def test_changed_targets_at_same_version_are_rejected(self):
        trusted=self.verify()
        self.fixture.publish(files={'config/fixture.txt':b'changed signed bytes'}, sequence=2,
                             metadata_version=1)
        # New timestamp/snapshot bind altered targets without increasing targets version.
        self.fixture.republish(metadata_version=2)
        with self.assertRaises(trust.TrustError):self.verify(trusted_metadata=trusted.newmetadata)

    def test_rotation_does_not_reset_cached_metadata_version_floor(self):
        self.fixture.publish(metadata_version=5,sequence=5)
        trusted=self.verify()
        self.fixture.rotate()  # New signing keys, but metadata versions are only 2.
        with self.assertRaises(trust.TrustError):self.verify(trusted_metadata=trusted.newmetadata)

    def test_revoked_targets_keys_cannot_authorize_release_after_rotation(self):
        old_targets=self.fixture.keys['targets']
        self.fixture.rotate()
        self.fixture.republish(target_signers=old_targets[:2])
        with self.assertRaises(trust.TrustError):self.verify()

    def test_rotation_missing_intermediate_root_is_rejected(self):
        self.fixture.rotate()
        self.fixture.rotate()
        (self.fixture.directory/'metadata/2.root.json').unlink()
        with self.assertRaises(trust.TrustError):self.verify()

    def test_two_key_ids_for_one_public_key_do_not_form_a_quorum(self):
        from securesystemslib.signer import Key
        root=self.fixture.root.signed
        first, second, third=root.roles['targets'].keyids
        alias='different-id-same-public-key'
        root.keys[alias]=Key.from_dict(alias, root.keys[first].to_dict())
        del root.keys[second]
        root.roles['targets'].keyids=[first,alias,third]
        raw=sign(self.fixture.root,self.fixture.keys['root'][:2])
        with self.assertRaisesRegex(trust.TrustError,'public keys must be distinct'):
            self.verify(trusted_root=raw)

    def test_naive_clock_unknown_platform_and_inventory_mismatch_rejected(self):
        with self.assertRaises(trust.TrustError):self.verify(now=NOW.replace(tzinfo=None))
        with self.assertRaises(trust.TrustError):self.verify(expected_platform='linux-x64')
        raw=json.loads(self.fixture.target_bytes['releases/package-inventory.json'])
        raw['source_commit']='d'*40
        changed=json.dumps(raw).encode()
        self.fixture.target_bytes['releases/package-inventory.json']=changed
        from tuf.api.metadata import TargetFile
        self.fixture.metadata['targets'].signed.targets['releases/package-inventory.json']=TargetFile.from_data(
            'releases/package-inventory.json', changed)
        self.fixture.republish()
        with self.assertRaisesRegex(trust.TrustError,'does not describe'):
            self.verify()

    def test_size_caps_apply_before_target_download(self):
        with mock.patch.object(trust,'DESCRIPTOR_LIMIT',1):
            with self.assertRaises(trust.TrustError):self.verify()
        with mock.patch.object(trust,'ARCHIVE_LIMIT',1):
            with self.assertRaises(trust.TrustError):self.verify()


if __name__ == '__main__':unittest.main()
