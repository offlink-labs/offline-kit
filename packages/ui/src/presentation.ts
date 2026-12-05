import {readiness, type Capability, type Item, type Operation, validate} from '../../contracts/src/contracts.js';
import categoryFormats from '../../contracts/category-formats.json' with {type:'json'};
export const categories=Object.keys(categoryFormats.categories) as (keyof typeof categoryFormats.categories)[];
export {categoryFormats};
export const recoveryLabels:Record<string,string>={retry:'Retry',reselect:'Select SSD folder',reconnect:'Reconnect source',
  configure_reader:'Configure reader',configure_runtime:'Configure local runtime',connect_online:'Connect to the internet',
  choose_reader:'Choose a supported reader',free_space:'Review device storage',inspect:'Review details',upgrade:'Update the app',reconcile:'Review conflict'};
export const stateMessages={
  loading:['Loading content','Your current selection is retained.'],
  empty:['No content yet','Add an approved source to begin browsing.'],
  no_results:['No matching items','Try another query or adjust the filters.'],
  unsupported_capability:['Unsupported action','Use a supported reader or review the available actions.'],
  permission_required:['Source access needed','Select the source folder again to restore access.'],
  source_unavailable:['Source unavailable','Reconnect the source, then retry.'],
  incompatible_version:['Catalog update needed','This catalog version is not supported by this app.'],
  invalid_contract:['Catalog could not be read','Review the catalog and select a valid version.'],
  quota_exceeded:['Device storage is full','Free space before retrying the copy.'],
  integrity_failed:['Verification failed','This copy is not ready to use. Retry from the source.'],
  cancelled:['Operation cancelled','No completed result is claimed. Review the operation before retrying.'],
  conflict:['Review needed','The content or state has changed. Review both versions before continuing.'],
  unknown:['Something went wrong','Review the details and retry when the source is available.'],
} as const;
export type StateCode=keyof typeof stateMessages;
export function capabilityView(capability:Capability) {
  const result=readiness(capability);
  const label=result.ready_offline?'Ready offline':capability.reader==='app_needed'?'App needed':
    capability.reader==='runtime_needed'?'Local runtime needed':capability.reader==='online_required'?'Online required':
    capability.reader==='unsupported'?'Unsupported format':result.reason==='permission_required'?'Select SSD folder':'Source unavailable';
  return {...result,label,locations:capability.locations.map(location=>({ssd:'On SSD',phone:'On phone',provider:'Online provider'})[location])};
}
export type Provenance = {application?:boolean;website?:string|null;download?:string|null;licenseUrl?:string|null;source?:string|null;license?:string|null;edition?:string|null;published?:string|null;
  reviewed?:string|null;integrity?:string|null;publisherVerified?:boolean;notice?:string|null;path?:string|null};
export function catalogProvenance(item:Item):Provenance {
  return {source:item.source_url,license:item.license,edition:item.edition,published:item.published_at,
    reviewed:item.verified_at,integrity:item.integrity_verified_at,publisherVerified:item.publisher_sha256_verified,
    notice:item.notice,path:item.path};
}
export function operationView(operation:Operation) {
  validate('operation',operation);
  const names={download:'Download to SSD',copy:'Save to phone',index:'Update catalog',remove:'Remove device copy'};
  const states={queued:'Queued',running:'In progress',verifying:'Verifying bytes',deleting:'Removing',completed:'Completed',cancelled:'Cancelled',failed:'Failed'};
  return {title:operation.kind==='remove'&&operation.destination==='ssd'?'Remove SSD content':names[operation.kind],state:states[operation.state],
    progress:operation.total_bytes&&operation.done_bytes!=null?operation.done_bytes/operation.total_bytes:undefined};
}
