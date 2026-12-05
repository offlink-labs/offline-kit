import {ScrollableTable} from './ScrollableTable';
import {StatePanel} from '../../packages/ui/src/components';

/** Shared empty Library presentation, including specialized workspaces. */
export function EmptyCategory(){
  return <div className="library-view empty-category">
    <ScrollableTable regionLabel="Library item details" tableLabel="Library items">
      <thead><tr>{['Name','Type','Size','Format','Source','Readiness'].map(label=><th key={label} scope="col">{label}</th>)}</tr></thead>
      <tbody><tr className="catalog-empty-row"><td colSpan={6}><StatePanel code="no_results" detail="Try another term or clear your filters. Newly added files may need indexing."/></td></tr></tbody>
    </ScrollableTable>
    <div className="library-results-footer"><p className="catalog-result-status" role="status">0 items shown</p></div>
  </div>;
}
