"""Ephemeral Ed25519 TUF repositories. Never use these signers for production."""
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import tarfile

from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, Root, Role, Targets, Snapshot, Timestamp, MetaFile, TargetFile
from scripts import package_inventory

NOW = datetime(2026, 12, 17, tzinfo=timezone.utc)
LIFETIMES = {'root':365,'targets':90,'snapshot':30,'timestamp':7}


def sign(metadata, signers):
    metadata.signatures.clear()
    for signer in signers:
        metadata.sign(signer, append=True)
    return metadata.to_bytes()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class UpdateFixture:
    def __init__(self, directory, *, now=NOW):
        self.directory = Path(directory)
        (self.directory / 'metadata').mkdir(parents=True)
        (self.directory / 'targets').mkdir()
        self.now = now
        self.keys = {role:[CryptoSigner.generate_ed25519() for _ in range(count)]
                     for role, count in (('root',3),('targets',3),('snapshot',1),('timestamp',1))}
        self.root = self.make_root()
        self.trusted_root = sign(self.root, self.keys['root'][:2])
        self.metadata = {}
        self.target_bytes = {}
        self.descriptor = {}
        self.publish()

    def fields(self, role, version=1):
        return {'version':version, 'expires':self.now + timedelta(days=LIFETIMES[role]),
                'unrecognized_fields':{'issued_at':self.now.isoformat().replace('+00:00','Z')}}

    def make_root(self, version=1):
        roles = {role:Role([signer.public_key.keyid for signer in signers], 2 if len(signers)==3 else 1)
                 for role, signers in self.keys.items()}
        keys = {signer.public_key.keyid:signer.public_key for signers in self.keys.values() for signer in signers}
        return Metadata(Root(keys=keys, roles=roles, consistent_snapshot=True, **self.fields('root', version)))

    def archive(self, files=None):
        files = files or {'config/fixture.txt':b'synthetic application file'}
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w:gz') as bundle:
            for path, raw in sorted(files.items()):
                item = tarfile.TarInfo('offline-kit/' + path)
                item.size = len(raw)
                item.mode = 0o644
                bundle.addfile(item, io.BytesIO(raw))
        return stream.getvalue(), {path:{'bytes':len(raw),'sha256':sha(raw)} for path,raw in files.items()}

    def publish(self, *, version='v0.1.0-beta.1', sequence=1, metadata_version=1,
                from_version='v0.1.0-alpha.5', from_inventory_sha256='b'*64,
                files=None, descriptor_changes=None):
        archive, files = self.archive(files)
        archive_path = 'releases/offline-kit.tar.gz'
        inventory = package_inventory.build(files=files, archive={'name':'offline-kit.tar.gz',
            'bytes':len(archive),'sha256':sha(archive)}, source_commit='a'*40, package_version=version)
        self.descriptor = {'schema_version':1,'package_id':'offline-kit','channel':'beta','version':version,
            'source_commit':'a'*40,'sequence':sequence,'platform':'macos-arm64','min_updater_version':1,
            'from_versions':[from_version], 'from_inventory_sha256':from_inventory_sha256,
            'app_layout':1,'data_schema':1,'ui_schema':1,'acceptance_review_id':'c'*64,
            'archive':archive_path,'inventory':'releases/package-inventory.json'}
        self.descriptor.update(descriptor_changes or {})
        self.target_bytes = {archive_path:archive, 'releases/package-inventory.json':package_inventory.dumps(inventory).encode(),
                             'release.json':json.dumps(self.descriptor,sort_keys=True).encode()}
        targets = Metadata(Targets(targets={path:TargetFile.from_data(path,raw) for path,raw in self.target_bytes.items()},
                                   **self.fields('targets',metadata_version)))
        self.metadata['targets'] = targets
        self.republish(metadata_version=metadata_version)
        return self.descriptor

    def republish(self, *, metadata_version=None, target_signers=None):
        target_metadata = self.metadata['targets']
        version = metadata_version or target_metadata.signed.version
        target_raw = sign(target_metadata, target_signers or self.keys['targets'][:2])
        snapshot = Metadata(Snapshot(meta={'targets.json':MetaFile.from_data(target_metadata.signed.version,target_raw,['sha256'])},
                                     **self.fields('snapshot',version)))
        snapshot_raw = sign(snapshot,self.keys['snapshot'])
        timestamp = Metadata(Timestamp(snapshot_meta=MetaFile.from_data(version,snapshot_raw,['sha256']),
                                       **self.fields('timestamp',version)))
        timestamp_raw = sign(timestamp,self.keys['timestamp'])
        self.metadata.update(snapshot=snapshot,timestamp=timestamp)
        for name,raw in ((f'{target_metadata.signed.version}.targets.json',target_raw),
                         (f'{version}.snapshot.json',snapshot_raw),('timestamp.json',timestamp_raw)):
            (self.directory / 'metadata' / name).write_bytes(raw)
        for path,raw in self.target_bytes.items():
            destination = self.target_path(path)
            destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes(raw)

    def target_path(self, path):
        item = self.metadata['targets'].signed.targets[path]
        original = Path(path)
        return self.directory / 'targets' / original.parent / (item.hashes['sha256'] + '.' + original.name)

    def rotate(self):
        old = self.keys['root']
        self.keys = {role:[CryptoSigner.generate_ed25519() for _ in signers] for role,signers in self.keys.items()}
        self.root = self.make_root(self.root.signed.version + 1)
        raw = sign(self.root, [*old[:2],*self.keys['root'][:2]])
        (self.directory / 'metadata' / f'{self.root.signed.version}.root.json').write_bytes(raw)
        self.publish(metadata_version=self.root.signed.version, sequence=self.root.signed.version)
        return raw
