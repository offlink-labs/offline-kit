import React from 'react';
import {Button} from '../../packages/ui/src/primitives';
import {Icon} from './Home';
import {formatBytes, type WorkspaceView} from './useWorkspace';
import './drive-status.css';

export function DriveStatus({workspace,online,onStorage}:{
  workspace:WorkspaceView; online:boolean; onStorage:()=>void;
}) {
  const capacity=workspace.observation?.capacity;
  const usage=capacity ? formatBytes(capacity.total_bytes-capacity.free_bytes)+' used · '+formatBytes(capacity.free_bytes)+' free' : workspace.capacity;
  const used=capacity ? 100*(1-capacity.free_bytes/capacity.total_bytes) : null;
  return <div className="workspace-tools">
    <Button id="drive-trigger" variant="unstyled" type="button" className="workspace-trigger" popoverTarget="workspace-status">
      <Icon name="drive"/>Drive status
    </Button>
    <div id="workspace-status" popover="auto" className="sidebar-status"
      onToggle={event=>{
        if (event.newState==='closed' && document.activeElement===document.body)
          document.getElementById('drive-trigger')?.focus({preventScroll:true});
      }}>
      <span><Icon name="drive"/><strong>Local workspace</strong></span>
      <div className="sidebar-connectivity" role="status">
        <span title="Connection status reported by your browser"><Icon name={online?'network':'networkOff'}/>{online?'Online':'Offline'}</span>
        <span><Icon name="drive"/>Drive · {workspace.connection}</span>
        <span><Icon name="library"/>Catalog · {workspace.catalog}</span>
      </div>
      <small className="sidebar-storage-label">{usage}</small>
      {used!==null && <div className="sidebar-storage-meter" role="meter" aria-label="Drive storage used"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(used)} aria-valuetext={usage}>
        <span style={{width:used+'%'}}/>
      </div>}
      <small>Last successful check · {workspace.lastSuccess ?? 'None yet'}</small>
      {workspace.summary && <p role="status">{workspace.summary}</p>}
      <Button id="drive-storage" variant="primary" type="button" onClick={onStorage}>View storage</Button>
    </div>
  </div>;
}
