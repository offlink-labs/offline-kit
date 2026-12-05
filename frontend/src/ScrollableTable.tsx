import type {ReactNode} from 'react';

export function ScrollableTable({regionLabel,tableLabel,tableLabelledBy,children}:{
  regionLabel:string;tableLabel?:string;tableLabelledBy?:string;children:ReactNode;
}) {
  return <div className="ready-table-wrap" tabIndex={0} role="region" aria-label={regionLabel}>
    <table className="ready-table" aria-label={tableLabel} aria-labelledby={tableLabelledBy}>{children}</table>
  </div>;
}
