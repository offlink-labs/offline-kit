/** Presentation only: original catalog IDs and per-file actions remain authoritative. */
type FileItem = {id:number|string; kind:string; path:string|null; name:string; size:number|null};
type Region = {id:string; name:string; raw_path:string; derived_path:string};
export type MapCatalogItem<T> = T & {mapFiles?:T[]};

export function mapFormat(path:string|null):string {
  if (path?.toLowerCase().endsWith('.osm.pbf')) return 'Low resolution';
  if (path?.toLowerCase().endsWith('.gpkg')) return 'High resolution';
  return path?.split('.').pop()?.toUpperCase() || 'Unknown format';
}

export function visibleMapFile(item:FileItem):boolean {
  if (item.kind !== 'maps' || !item.path) return true;
  const parts = item.path.toLowerCase().split('/');
  return !parts.some(part => part.startsWith('.') || /\.(corrupt|part|partial|tmp|bak)$/.test(part));
}

export function groupMapItems<T extends FileItem>(items:T[], regions:Region[]):MapCatalogItem<T>[] {
  const byPath = new Map(regions.flatMap(region =>
    [region.raw_path, region.derived_path].map(path => [path, region] as const)));
  const groups = new Map<string, MapCatalogItem<T>>();
  const result:MapCatalogItem<T>[] = [];
  const seen = new Set<number|string>();
  for (const item of items) {
    if (seen.has(item.id) || !visibleMapFile(item)) continue;
    seen.add(item.id);
    const region = item.kind === 'maps' && item.path ? byPath.get(item.path) : undefined;
    if (!region) { result.push(item); continue; }
    const group = groups.get(region.id);
    if (group) {
      group.mapFiles!.push(item);
      group.size = group.size == null || item.size == null ? null : group.size + item.size;
    } else {
      const entry = {...item, name:region.name, mapFiles:[item]};
      groups.set(region.id, entry);
      result.push(entry);
    }
  }
  return result;
}
