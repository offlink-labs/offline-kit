import {StorageBreakdown} from "./StorageBreakdown";
import React from 'react';
import {Button} from '../../packages/ui/src/primitives';
import {Icon} from './Home';
import {formatBytes, type WorkspaceView} from './useWorkspace';
import './storage-detail.css';

function UsageMeter({workspace}:{workspace:WorkspaceView}) {
  const capacity=workspace.observation?.capacity;
  if(!capacity || capacity.total_bytes<=0) return null;
  const {total_bytes:total,free_bytes:free}=capacity;
  const percent=100*(total-free)/total;
  return <div className="settings-meter" role="meter" aria-label="Storage used"
    aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)}
    aria-valuetext={`${workspace.stale?'Last known usage. ':''}${formatBytes(total-free)} of ${formatBytes(total)} used`}>
    <span style={{width:`${percent}%`}}/>
  </div>;
}

export function StorageSummary({workspace,onStorage,serviceAvailable}:{
  workspace:WorkspaceView;onStorage:()=>void;serviceAvailable?:boolean;
}) {
  const {observation,connection,catalog,stale}=workspace;
  const capacity=observation?.capacity;
  return <section className="panel settings-card storage-summary">
    <h2><Icon name="drive"/>Storage &amp; Workspace</h2>
    {stale&&<p className="storage-warning">Last known values. The latest check failed.</p>}
    <dl className="settings-storage">
      <dt>Workspace</dt><dd>{observation?.connection==='connected'?'Selected workspace':'Unavailable'}</dd>
      <dt>Connection</dt><dd>{connection}</dd>
      <dt>Catalog</dt><dd>{catalog}</dd>
      <dt>Storage</dt><dd>{capacity
        ?`${formatBytes(capacity.total_bytes-capacity.free_bytes)} of ${formatBytes(capacity.total_bytes)} used`
        :workspace.capacity}</dd>
    </dl>
    <UsageMeter workspace={workspace}/>
    <div className="storage-actions">
      {capacity&&<span>{formatBytes(capacity.free_bytes)} free</span>}
      <Button id="settings-storage" variant="primary" onClick={onStorage}>View storage</Button>
    </div>
    <details className="settings-diagnostics">
      <summary>View diagnostics</summary>
      <p>{workspace.capacity}</p>
      <p>Catalog: {catalog}. Local model service: {serviceAvailable==null?'unknown':serviceAvailable?'reachable':'unavailable'}.</p>
      <p>Requests stay on this computer. These checks do not verify source licenses or publisher checksums.</p>
    </details>
  </section>;
}

export function StorageDetail({workspace,onBack,onDownload,onReviewDownloads}:{workspace:WorkspaceView;onBack:()=>void;onDownload?:()=>void;onReviewDownloads?:()=>void}) {
  const {observation,connection,catalog,capacity,lastSuccess,busy,stale,message}=workspace;
  const checking=busy==='verify';
  // An observation names an action, never a trusted pack or job identifier.
  const reviewDownloads=!onDownload && !busy && !stale && !workspace.invalidated &&
    observation?.issues.some(issue=>issue.action==='view_plan' || issue.action==='view_downloads');
  return <section className="storage-detail" aria-labelledby="storage-heading">
    {onDownload&&<Button variant="quiet" onClick={onDownload}><span aria-hidden="true">←</span> Back to Download</Button>}
    <Button variant="quiet" onClick={onBack}><span aria-hidden="true">←</span> Back to Settings</Button>
    <h1 id="storage-heading" tabIndex={-1}>Storage &amp; Workspace</h1>
    <div className="panel storage-reading">
      <p className="storage-connection">{stale?'Last known connection':'Selected workspace'} · {connection}
        {observation?.connection==='connected'&&observation.read_only?' · Read-only':''}</p>
      <p className="storage-capacity">{stale?'Last known capacity · ':''}{capacity}</p>
      {observation?.capacity&&<small>{formatBytes(observation.capacity.total_bytes-observation.capacity.free_bytes)} used</small>}
      <UsageMeter workspace={workspace}/>
      <dl>
        <dt>Catalog</dt><dd>{catalog}</dd>
        <dt>Last successful check</dt><dd>{lastSuccess??'No successful check yet'}</dd>
      </dl>
      {workspace.canVerify&&<p id="verify-scope">Checks the drive connection, available space, workspace layout and catalog location. File contents are excluded.</p>}
      <div role="status" aria-atomic="true">
        {message&&<p className={stale||observation?.issues.length||!observation?'storage-warning':''}>{message}</p>}
      </div>
      {(workspace.canVerify||workspace.retryable)&&<div className="storage-actions">
        {workspace.canVerify
          ?<Button variant="primary" aria-describedby="verify-scope"
              aria-disabled={busy!==null} aria-busy={checking}
              onClick={busy===null ? workspace.verify : undefined}>
              {checking?'Verifying workspace…':'Verify workspace'}
            </Button>
          :<Button variant="primary" onClick={workspace.refresh} disabled={busy!==null}>Retry</Button>}
        {reviewDownloads && onReviewDownloads && <Button onClick={onReviewDownloads}>Review downloads</Button>}
      </div>}
    </div>
    {workspace.canVerify && observation?.connection==='connected' && observation.coverage!=='unavailable' &&
      <StorageBreakdown workspace={workspace}/>}
  </section>;
}
