"""Trace disposable update and workspace recovery fixtures against the inventory.

No physical media, production keys or existing installations are accepted.
Python audit events and persistent snapshots are not OS-level observation.
"""
from pathlib import Path
import sys,os,json,tempfile,hashlib,re,socket
import argparse
from functools import partial
from contextlib import closing
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'tests/updater')]
from scripts.trace_data_journeys import Trace,snapshot
from scripts import recovery
from scripts.rehearse_workspace_recovery import fixture,query_checks,file_inventory
from src.offline_kit.beta_update import initialize_fixture,inventory_digest,BetaUpdater
from src.offline_kit.ui_memory import UIMemory
from src.offline_kit.update_trust import TrustError
from update_fixtures import UpdateFixture,NOW

def normalize(path):
    if re.match(r'^(offline-update-verifier-[^/]+(?:/|$)|tmp[a-z0-9_]{8}$)',path):
        path='tmp/'+path
    path=re.sub(r'[0-9a-f]{64}', '<sha256>', path)
    path=re.sub(r'[0-9a-f]{32}', '<id>', path)
    path=re.sub(r'(?<=/)tmp[a-z0-9_]{8}(?=$)', 'tmp<id>', path)
    return re.sub(r'offline-update-verifier-[^/]+','offline-update-verifier-<id>',path)

# Closed fixture shapes; container membership never grants classification to an
# arbitrary child. Content mapping is checked even inside staging and backups.
CONTENT={
 'src':'shipped-resources','src/application.txt':'shipped-resources',
 '.setup.lock':'setup-working',
 'knowledge':'knowledge','knowledge/synthetic.txt':'knowledge','knowledge/docs':'knowledge',
 'models':'models','models/synthetic-asset.bin':'models',
 'config':'workspace-config','config/settings.json':'workspace-config',
 'projects':'projects','projects/fixture.txt':'projects',
 'index':'index-boundary','index/catalog.sqlite':'catalog',
 'runtime':'runtime-boundary','runtime/ui':'runtime-boundary',
 'runtime/ui/state.sqlite':'ui-database','runtime/google-client.json':'google-client',
 'runtime/content':'runtime-boundary',
 'runtime/content/registry.json':'content-registry',
 'runtime/content/receipts':'content-receipts','runtime/content/receipts/fixture.json':'content-receipts',
}

def content(path):
    if re.fullmatch(r'knowledge/docs/fixture-\d{5}\.txt',path):return 'knowledge'
    if re.fullmatch(r'runtime/ui/state\.sqlite(?:-wal|-shm|-journal)?',path):return 'ui-database'
    if re.fullmatch(r'index/catalog\.sqlite(?:-wal|-shm|-journal)?',path):return 'catalog'
    return CONTENT.get(path)

def classify(path):
    if path=='<existing-fixture-ancestor>':return ['host-temporary']
    if path in ('.','beta','workspace','tmp'):return ['host-temporary']
    if path=='tmp/tmp<id>':return ['host-temporary']
    if path=='beta/.beta-fixture.json':return ['beta-fixture-marker']
    if path=='beta/trust-state':return ['beta-fixture-trust']
    if path=='beta/trust-state/state.json':return ['beta-fixture-trust']
    if path=='beta/trust-state/transaction.json':return ['beta-fixture-transaction']
    if re.fullmatch(r'beta/(?:\.\.beta-fixture\.json\.<id>\.tmp|trust-state/\.(?:state|transaction)\.json\.<id>\.tmp)',path):return ['beta-fixture-publication']
    # python-tuf's temporary cache uses its own random filenames. Enumerate
    # observed directory classes and metadata names; unknown files remain gaps.
    if re.fullmatch(r'tmp/offline-update-verifier-<id>(?:/(?:metadata|targets))?',path):return ['beta-verifier-working']
    if re.fullmatch(r'tmp/offline-update-verifier-<id>/metadata/(?:root|timestamp|snapshot|targets)\.json',path):return ['beta-verifier-working']
    if re.fullmatch(r'tmp/offline-update-verifier-<id>/metadata/(?:root_history(?:/\d+\.root\.json)?|tmp<id>)',path):return ['beta-verifier-working']
    if path=='tmp/offline-update-verifier-<id>/targets/<sha256>':return ['beta-verifier-working']
    m=re.fullmatch(r'beta/(kit|\.kit\.beta-stage-<id>)(?:/(.*))?',path)
    if m:
        container=[] if m[1]=='kit' else ['beta-fixture-copies']
        if m[2] is None:return container or ['workspace-boundary']
        kind=content(m[2]);return container+[kind] if kind else []
    m=re.fullmatch(r'workspace/(source|restored|failed|backup|\.offline-kit-(?:backup|restore)-<id>)(?:/(.*))?',path)
    if m:
        container=['backup-output'] if m[1]=='backup' else (['recovery-staging'] if m[1].startswith('.') else [])
        if m[2] is None:return container or ['workspace-boundary']
        if m[2]=='manifest.json' and (m[1]=='backup' or m[1].startswith('.offline-kit-backup-')):return container
        kind=content(m[2]);return container+[kind] if kind else []
    return []

class FixtureInterruption(InterruptedError):
    """Only an explicitly injected transaction fault may satisfy a trace phase."""


class Observer(Trace):
    def audit(self,event,args):
        if self.active and event=='os.symlink':
            destination=self.path(args[1],args[2])
            if destination.startswith('offline-update-verifier-'):destination='tmp/'+destination
            if (not re.fullmatch(r'tmp/offline-update-verifier-[^/]+/metadata/root\.json',destination)
                    or not re.fullmatch(r'root_history/\d+\.root\.json',os.fsdecode(args[0]))):
                raise RuntimeError('Symlink outside declared TUF cache shape')
            self.record('os.symlink.destination',args[1],args[2])
        elif self.active and event=='os.truncate':self.record(event,args[0])
        else:super().audit(event,args)

def measure(observer,name,journey,operations,action,*,inventory,output,results):
    observer.events=[];observer.network=[];before=snapshot(observer.base)
    with observer.capture(): outcome=action()
    assert not observer.network, 'Unexpected network attempt, including caught attempts'
    after=snapshot(observer.base);events=[]
    for row in observer.events:
        row={**row,'path':normalize(row['path'])}
        if row not in events:events.append(row)
    changes=[{'path':normalize(p),'before_sha256':before.get(p),'after_sha256':after.get(p)} for p in sorted(before.keys()|after.keys()) if before.get(p)!=after.get(p)]
    for row in events+changes:row['stores']=classify(row['path'])
    observed=sorted({s for row in events+changes for s in row['stores']});assert set(observed)<={x['id'] for x in inventory['stores']}
    declared=set(inventory['journeys'][journey]['stores'])
    result={'phase':name,'journey':journey,'operations':operations,'outcome':outcome,'mutation_attempts':events,'persistent_changes':changes,'network':observer.network,'observed_stores':observed,'unclassified_paths':sorted({r['path'] for r in events+changes if not r['stores']}),'stores_missing_from_journey':sorted(set(observed)-declared),'operations_missing_from_journey':sorted(set(operations)-set(inventory['journeys'][journey]['operations']))}
    results.append(result)
    inventory_bytes = (json.dumps(inventory, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')
    (output/'inventory.json').write_bytes(inventory_bytes)
    (output/'trace.json').write_text(json.dumps({'scope':'Disposable Python audit events and persistent snapshots; not OS capture','inventory_sha256':hashlib.sha256(inventory_bytes).hexdigest(),'inventory_file':'inventory.json','phases':results},indent=2)+'\n')
    print(name,len(events),len(changes),'unclassified',result['unclassified_paths'],flush=True)
    return outcome

def run(output, *, inventory=None):
    """Run bounded synthetic fixtures; return 2 when inventory coverage is incomplete."""
    if not __debug__:
        raise RuntimeError('Run fixture assertions without Python optimization')
    output=Path(output)
    output.mkdir(parents=True, exist_ok=False)
    inventory=inventory if inventory is not None else json.loads((ROOT/'config/data-ownership.json').read_text())
    results=[]
    record=partial(measure, inventory=inventory, output=output, results=results)
    with tempfile.TemporaryDirectory(prefix='offlink-transaction-fixtures-') as temporary:
        base=Path(temporary).resolve();(base/'tmp').mkdir();oldtemp=tempfile.tempdir;tempfile.tempdir=str(base)
        observer=Observer(base,[]);sys.addaudithook(observer.audit)
        try:
            # Negative controls exercise the very observer used below.
            assert classify('beta/.kit.beta-stage-<id>/unknown.secret')==[]
            assert classify('workspace/restored/runtime/unknown.secret')==[]
            with socket.socket() as sock:
                try:
                    with observer.capture():sock.connect(('192.0.2.1',443))
                except RuntimeError:pass
                else:raise AssertionError('Network guard did not reject')
            assert observer.network and not observer.network[0]['allowed']
            try:
                with observer.capture():os.symlink('../../outside',base/'tmp/bad-link')
            except RuntimeError:pass
            else:raise AssertionError('Unsafe link was accepted')
            assert not (base/'tmp/bad-link').is_symlink()
            controls={'unsafe_symlink_blocked':True,'unexpected_network_blocked_before_dispatch':True,'unknown_stage_child_unclassified':True,'unknown_restore_child_unclassified':True}
            parent=base/'beta';kit=parent/'kit';(kit/'src').mkdir(parents=True);(kit/'src/application.txt').write_bytes(b'alpha fixture');(kit/'.setup.lock').touch();(kit/'knowledge').mkdir();(kit/'knowledge/synthetic.txt').write_bytes(b'synthetic retained document')
            with closing(UIMemory(kit)._connect()) as con:con.execute('PRAGMA user_version=0');con.commit()
            publisher=UpdateFixture(base/'bundle');publisher.publish(version='v0.1.0-alpha.5',files={'src/application.txt':b'alpha fixture'})
            baseline=json.loads(publisher.target_bytes['releases/package-inventory.json']);holder={}
            def init():
                holder['updater']=initialize_fixture(parent,trusted_root=publisher.trusted_root,version='v0.1.0-alpha.5',inventory=baseline);return {'initialized':True}
            record(observer,'tuf-initialize','update',['beta-update-fixture'],init);updater=holder['updater']
            for version,sequence in [('v0.1.0-beta.1',1),('v0.1.0-beta.2',2)]:
                active=updater.state()['active'];publisher.publish(version=version,sequence=sequence,metadata_version=sequence+1,from_version=active['version'],from_inventory_sha256=inventory_digest(active['inventory']),files={'src/application.txt':version.encode()})
                def apply():
                    result=updater.apply(publisher.directory,now=NOW);assert result['status']=='updated';assert (kit/'knowledge/synthetic.txt').read_bytes()==b'synthetic retained document';return {'status':result['status'],'retained_source_verified':True}
                record(observer,'apply-'+version,'update',['beta-update-fixture','beta-verify-offline'],apply)
            trust={k:updater.state()[k] for k in ('trusted_root','metadata','sequence','last_seen_time')}
            def rollback():
                result=updater.rollback();assert all(updater.state()[k]==v for k,v in trust.items());return {'status':result['status'],'trust_floor_preserved':True}
            record(observer,'rollback','update',['beta-update-fixture'],rollback)
            def fail(point):
                if point=='after_exchange':raise FixtureInterruption('after_exchange')
            updater.fault=fail
            def interrupted():
                try:updater.apply(publisher.directory,now=NOW)
                except FixtureInterruption as exc:
                    assert str(exc)=='after_exchange'
                    return {'interrupted_after_exchange':True}
                raise AssertionError('Fault not reached')
            record(observer,'interrupted-apply','update',['beta-update-fixture','beta-verify-offline'],interrupted)
            updater=BetaUpdater(parent)
            def resume():
                result=updater.resume();assert result['status']=='updated';return {'status':result['status']}
            record(observer,'resume','update',['beta-update-fixture'],resume)
            # Failed authenticated package verification must not publish a kit.
            damaged=publisher.target_path(publisher.descriptor['archive']);good=damaged.read_bytes();damaged.write_bytes(b'synthetic corrupted archive')
            kit_before=snapshot(kit)
            def reject_tamper():
                try:updater.apply(publisher.directory,now=NOW)
                except TrustError as exc:
                    assert str(exc)=='Offline update signature, metadata or file verification failed'
                    assert snapshot(kit)==kit_before
                    assert all(updater.state()[k]==v for k,v in trust.items())
                    return {'rejected':True,'exception_type':type(exc).__name__,'kit_unchanged':True,'trust_floor_preserved':True}
                raise AssertionError('Tampered archive accepted')
            record(observer,'tuf-reject-tampered-archive','update',['beta-update-fixture','beta-verify-offline'],reject_tamper)
            damaged.write_bytes(good)
            record(observer,'rollback-before-abandon','update',['beta-update-fixture'],rollback)
            def fail_copy(point):
                if point=='after_copied':raise FixtureInterruption('after_copied')
            updater.fault=fail_copy
            def partial_stage():
                try:updater.apply(publisher.directory,now=NOW)
                except FixtureInterruption as exc:
                    assert str(exc)=='after_copied'
                    return {'interrupted_after_copy':True}
                raise AssertionError('Copy fault not reached')
            record(observer,'interrupted-stage-copy','update',['beta-update-fixture','beta-verify-offline'],partial_stage)
            updater=BetaUpdater(parent)
            def abandon():
                result=updater.abandon();assert result['status']=='abandoned';assert (parent/result['retained_stage']).is_dir()
                assert not (parent/'trust-state/transaction.json').exists()
                return {'status':'abandoned','stage_retained':True,'journal_removed':True}
            record(observer,'abandon','update',['beta-update-fixture'],abandon)
            # Full-workspace scope: synthetic documents, model bytes, SQLite state,
            # configuration, credential-shaped fixture and content registry/receipt.
            workspace=base/'workspace';source=workspace/'source';fixture(source,documents=10,asset_bytes=1024*1024)
            (source/'runtime/google-client.json').write_text('{"fixture":"synthetic credential configuration"}\n')
            (source/'runtime/content/receipts').mkdir(parents=True);(source/'runtime/content/registry.json').write_text('{}\n');(source/'runtime/content/receipts/fixture.json').write_text('{}\n')
            selected=recovery.plan(source,scope='workspace');before=file_inventory(source,selected['files']);backup=workspace/'backup'
            def backup_full():
                count=recovery.create(source,backup,recovery.MountGuard(source,require_mount=False),scope='workspace');assert file_inventory(backup,selected['files'])==before;return {'files':count,'scope':'workspace','copied_hashes_match':True}
            record(observer,'workspace-backup','restore',['backup-restore'],backup_full)
            source.rename(workspace/'source-unavailable');target=workspace/'restored'
            def restore_full():
                count=recovery.restore(backup,target,recovery.MountGuard(workspace,require_mount=False),acknowledge_private_data=True);assert file_inventory(target,selected['files'])==before;checks=query_checks(target,10);return {'files':count,'source_path_unavailable':True,'restored_hashes_match':True,'checks':checks}
            record(observer,'workspace-restore','restore',['backup-restore'],restore_full)
            def no_ack():
                try:recovery.restore(backup,workspace/'failed',recovery.MountGuard(workspace,require_mount=False))
                except recovery.RecoveryError as exc:
                    assert str(exc)==recovery.PRIVATE_RESTORE_WARNING
                    assert not (workspace/'failed').exists()
                    return {'private_restore_without_ack_rejected':True,'target_not_published':True}
                raise AssertionError('Missing acknowledgement accepted')
            record(observer,'workspace-reject-without-ack','restore',['backup-restore'],no_ack)
            original_copy=recovery._copy_file;counter=[0]
            def broken_copy(*args,**kwargs):
                result=original_copy(*args,**kwargs);counter[0]+=1
                if counter[0]==2:raise OSError('synthetic copy interruption')
                return result
            def failed_restore():
                with patch.object(recovery,'_copy_file',broken_copy):
                    try:recovery.restore(backup,workspace/'failed',recovery.MountGuard(workspace,require_mount=False),acknowledge_private_data=True)
                    except OSError as exc:
                        assert str(exc)=='synthetic copy interruption' and counter[0]==2
                    else:raise AssertionError('Copy failure not reached')
                assert not (workspace/'failed').exists();assert not list(workspace.glob('.offline-kit-restore-*'));return {'partial_copy_rejected':True,'staging_cleaned':True,'target_not_published':True}
            record(observer,'workspace-interrupted-restore','restore',['backup-restore'],failed_restore)
            (output/'controls.json').write_text(json.dumps(controls,indent=2)+'\n')
        finally:tempfile.tempdir=oldtemp
    print('Disposable fixture tree removed; archive untouched.')

    unknown=sorted({path for phase in results for path in phase['unclassified_paths']})
    missing=sorted({store for phase in results for store in phase['stores_missing_from_journey']})
    missing_operations=sorted({op for phase in results for op in phase['operations_missing_from_journey']})

    print('Behavioral traces completed; restore journey membership gaps:', ', '.join(missing))
    return 2 if unknown or missing or missing_operations else 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',required=True,type=Path,help='New evidence directory; never an existing workspace')
    args=parser.parse_args()
    return run(args.output_dir)


if __name__=='__main__':
    sys.exit(main())
