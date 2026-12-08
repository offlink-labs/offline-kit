import React,{useEffect,useState} from 'react';
import {Button, SearchInput} from '../../../packages/ui/src/primitives';
import {Dropdown} from '../../../packages/ui/src/Dropdown';
import {canPlayTrack,type Track} from './api';
import {usePlayer} from './Player';
import {Cover,LoadError,Paging} from './BrowseControls';
import {Songs,songRows} from './Songs';
import {allPages,pageUrl,trackCount,useBrowsePage,type Album,type Artist,type Page,type PlaylistSummary,useResource} from './browseData';

export type Collection={kind:'album'|'artist';id:string;name:string;credit?:string;count:number;artwork:string|null};
type DisplayProps={revision:number;onInspect:(id:string)=>void};
const PAGE_SIZE=24;
type MusicFilters={songs:string[];albums:string[];artists:string[];playlists:string[]};
type FilterKind='song'|'album'|'artist'|'playlist';

function MusicFilter({kind,selected,onChange,revision,hideSearch=false}:{kind:FilterKind;selected:string[];onChange:(ids:string[])=>void;revision:number;hideSearch?:boolean}){
  const [query,setQuery]=useState('');
  const endpoint=kind==='playlist'?'/api/music/playlists':kind==='song'
    ?`/api/music/tracks?q=${encodeURIComponent(query.trim())}&limit=48`
    :`/api/music/${kind==='album'?'albums':'artists'}?q=${encodeURIComponent(query.trim())}&limit=48`;
  const options=useResource<{items:Array<Album|Artist|PlaylistSummary|Track>}>(endpoint,revision);
  const label=kind==='song'?'Song':kind==='album'?'Album':kind==='artist'?'Artist':'Playlist';
  const items=(options.data?.items??[]).map(item=>kind==='album'
    ? {id:(item as Album).album_id,name:(item as Album).album}
    : kind==='artist'?{id:(item as Artist).artist_id,name:(item as Artist).artist}
    : kind==='song'?{id:(item as Track).track_id,name:(item as Track).title,detail:`${(item as Track).artist} · ${(item as Track).album}`}
        :{id:(item as PlaylistSummary).id,name:(item as PlaylistSummary).name});
  const visibleItems=kind==='playlist'?items.filter(item=>item.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())):items;
  useEffect(()=>{
    function closeOutside(event:PointerEvent){
      const target=event.target;
      const menu=target instanceof Element?target.closest('.music-multiselect'):null;
      document.querySelectorAll<HTMLDetailsElement>('.music-multiselect[open]').forEach(open=>{
        if(open!==menu)open.removeAttribute('open');
      });
    }
    document.addEventListener('pointerdown',closeOutside);
    return()=>document.removeEventListener('pointerdown',closeOutside);
  },[]);
  function toggle(id:string){
    onChange(selected.includes(id)?selected.filter(value=>value!==id):selected.length<25?[...selected,id]:selected);
  }
  return <details className="music-multiselect">
    <summary>{label}{selected.length>0&&<span aria-label={`${selected.length} selected`}> · {selected.length}</span>}</summary>
    <div className="music-multiselect-panel">
      {!hideSearch&&<label className="music-multiselect-search"><span className="sr-only">Search {label.toLowerCase()}s</span>
        <SearchInput value={query} maxLength={200} placeholder={`Search ${label.toLowerCase()}s`} aria-label={`Search ${label.toLowerCase()}s`} onChange={event=>setQuery(event.target.value)}/>
      </label>}
      {options.busy&&!options.data&&<p role="status">Loading {label.toLowerCase()}s…</p>}
      <div className="music-multiselect-options" role="group" aria-label={`${label} options`}>
        {visibleItems.map(item=><label key={item.id}><input type="checkbox" checked={selected.includes(item.id)} disabled={!selected.includes(item.id)&&selected.length>=25} onChange={()=>toggle(item.id)}/><span>{item.name}{'detail'in item&&item.detail&&<small>{item.detail}</small>}</span></label>)}
      </div>
      {!options.busy&&!visibleItems.length&&<p>No matching {label.toLowerCase()}s.</p>}
      {selected.length>0&&<Button variant="quiet" onClick={()=>onChange([])}>Clear {label.toLowerCase()} filters</Button>}
      {selected.length>=25&&<small>Select up to 25 {label.toLowerCase()}s at a time.</small>}
    </div>
  </details>;
}

export function SongPage({path,revision,onInspect,ordered=false}:{path:string;ordered?:boolean}&DisplayProps){
  const [offset,setOffset]=useBrowsePage(path);
  const page=useResource<Page<Track>>(pageUrl(path,offset,PAGE_SIZE),revision);
  return <>
    <LoadError message={page.error} retry={page.retry}/>
    {page.busy&&!page.data&&<p role="status">Loading songs…</p>}
    {page.data&&<>
      {page.data.items.length>0?<Songs rows={songRows(page.data.items)} ordered={ordered} start={offset} onInspect={onInspect} playPath={path}/>:<p>No songs found.</p>}
      <Paging offset={offset} limit={PAGE_SIZE} next={page.data.next_offset} onChange={setOffset}/>
    </>}
  </>;
}

export function Collections({kind,query,artistId,filters,revision,onSelect}:{kind:'album'|'artist';query:string;artistId?:string;filters?:MusicFilters;revision:number;onSelect:(item:Collection)=>void}) {
  const params=new URLSearchParams({q:query});
  if(artistId)params.set('artist_id',artistId);
  filters?.albums.forEach(id=>params.append('album_ids',id));
  filters?.artists.forEach(id=>params.append('artist_ids',id));
  filters?.playlists.forEach(id=>params.append('playlist_ids',id));
  const path=`/api/music/${kind}s?${params}`;
  const [offset,setOffset]=useBrowsePage(path);
  const page=useResource<Page<Album|Artist>>(pageUrl(path,offset,PAGE_SIZE),revision);
  return <>
    <LoadError message={page.error} retry={page.retry}/>
    {page.busy&&!page.data&&<p role="status">Loading {kind}s…</p>}
    {page.data&&<>
      {!page.data.items.length&&<p>No {kind}s found.</p>}
      <ul className="music-albums">{page.data.items.map(data=>{
        const album='album_id' in data;
        const item:Collection={kind:album?'album':'artist',id:album?data.album_id:data.artist_id,name:album?data.album:data.artist,
          credit:album?data.album_artist:undefined,count:data.track_count,artwork:data.artwork_id};
        return <li key={item.id}><Button variant="unstyled" data-music-target={`collection-${item.id}`} className="music-album" onClick={()=>onSelect(item)}>
          <Cover id={item.artwork}/><strong>{item.name}</strong>
          <small>{item.credit&&<>{item.credit} · </>}{trackCount(item.count)}</small>
        </Button></li>;
      })}</ul>
      <Paging offset={offset} limit={PAGE_SIZE} next={page.data.next_offset} onChange={setOffset}/>
    </>}
  </>;
}

export function CollectionDetail({item,onBack,onSelect,revision,onInspect}:{item:Collection;onBack:()=>void;onSelect:(item:Collection)=>void}&DisplayProps){
  const player=usePlayer();
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  const album=item.kind==='album';
  const params=new URLSearchParams({[album?'album_id':'artist_id']:item.id,sort:album?'sequence':'album'});
  const path=`/api/music/tracks?${params}`;
  async function play(){
    if(item.count>1000){setMessage('The queue holds up to 1,000 songs. Select songs individually from this collection.');return;}
    setBusy(true);setMessage('');
    try{
      const ordered=await allPages<Track>(path);
      if(ordered.some(canPlayTrack))player.play(ordered);
      else setMessage('No songs in this collection are available for playback.');
    }catch(reason){setMessage((reason as Error).message);}
    finally{setBusy(false);}
  }
  return <section className="music-section">
    <Button variant="quiet" onClick={onBack}>Back to collection</Button>
    <header className="music-collection-heading">
      <Cover id={item.artwork}/>
      <div><h2 tabIndex={-1} data-music-detail-heading>{item.name}</h2>
        <p>{item.credit&&<>{item.credit} · </>}{trackCount(item.count)}</p>
        <Button variant="primary" busy={busy} onClick={()=>void play()}>{album?'Play album':'Play artist'}</Button>
      </div>
    </header>
    {message&&<p role="status">{message}</p>}
    {!album&&<><h3>Albums</h3><Collections key={item.id} kind="album" query="" artistId={item.id} revision={revision} onSelect={onSelect}/><h3>Songs</h3></>}
    <SongPage path={path} key={path} ordered={album} revision={revision} onInspect={onInspect}/>
  </section>;
}

export function CatalogBrowser({tab,query,setQuery,sort,setSort,filters,setFilters,revision,onInspect,onSelect}:DisplayProps&{
  tab:'Songs'|'Albums'|'Artists';query:string;setQuery:(value:string)=>void;sort:string;setSort:(value:string)=>void;
  filters:MusicFilters;setFilters:(filters:MusicFilters)=>void;onSelect:(item:Collection)=>void
}) {
  const params=new URLSearchParams({q:query,sort});
  filters.songs.forEach(id=>params.append('track_ids',id));
  filters.albums.forEach(id=>params.append('album_ids',id));
  filters.artists.forEach(id=>params.append('artist_ids',id));
  filters.playlists.forEach(id=>params.append('playlist_ids',id));
  const path=`/api/music/tracks?${params}`;
  return <section className="music-section">
    {tab==='Artists'&&<div className="music-filter-row has-artist-filter" role="group" aria-label="Filter artists">
      <MusicFilter kind="artist" selected={filters.artists} onChange={artists=>setFilters({...filters,artists})} revision={revision}/>
      {filters.artists.length>0&&<Button variant="quiet" onClick={()=>setFilters({...filters,artists:[]})}>Clear artist filters</Button>}
    </div>}
    {(tab==='Songs'||tab==='Albums')&&<div className={`music-filter-row ${tab==='Songs'?'has-song-filter':''}`} role="group" aria-label={`Filter ${tab.toLowerCase()}`}>
      {tab==='Songs'&&<MusicFilter kind="song" selected={filters.songs} onChange={songs=>setFilters({...filters,songs})} revision={revision}/>}
      <MusicFilter kind="album" selected={filters.albums} onChange={albums=>setFilters({...filters,albums})} revision={revision} hideSearch={tab==='Albums'}/>
      <MusicFilter kind="artist" selected={filters.artists} onChange={artists=>setFilters({...filters,artists})} revision={revision}/>
      {tab==='Songs'&&<label className="music-sort">Sort by <Dropdown value={sort} onChange={event=>setSort(event.target.value)}>
        <option value="title">Title</option><option value="artist">Artist</option><option value="album">Album</option><option value="added">Recently added</option>
      </Dropdown></label>}
      {(filters.songs.length+filters.albums.length+filters.artists.length+filters.playlists.length)>0&&<Button variant="quiet" onClick={()=>setFilters({songs:[],albums:[],artists:[],playlists:[]})}>Clear all filters</Button>}
    </div>}
    {tab==='Songs'?<SongPage key={path} path={path} revision={revision} onInspect={onInspect}/>
      :<Collections key={`${tab}:${query}:${JSON.stringify(filters)}`} kind={tab==='Albums'?'album':'artist'} query={query}
        filters={filters} revision={revision} onSelect={onSelect}/>}
  </section>;
}
