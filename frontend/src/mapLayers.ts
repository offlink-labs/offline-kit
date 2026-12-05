import type {LayerSpecification, FilterSpecification} from 'maplibre-gl';
import {convertFilter} from '@maplibre/maplibre-gl-style-spec';

/** Assign labels to one source and keep all labels above map geometry. */
export function composeRegionalLayers(global:LayerSpecification[], regional:LayerSpecification[], bounds:number[], prefix:string):LayerSpecification[] {
  const [west,south,east,north]=bounds;
  const inside:FilterSpecification=['within',{type:'Polygon',coordinates:[[[west,south],[east,south],[east,north],[west,north],[west,south]]]}];
  const scope=(layer:LayerSpecification,local:boolean):LayerSpecification=>{
    if(layer.type!=='symbol')return layer;
    // Protomaps includes legacy filters; convert before combining expressions.
    const original=layer.filter?convertFilter(layer.filter):true;
    return {...layer,filter:['all',original,local?inside:['!',inside]] as FilterSpecification};
  };
  const base=global.map(layer=>scope(layer,false));
  const detail=regional.filter(layer=>layer.type!=='background').map(layer=>({...scope(layer,true),id:`${prefix}-${layer.id}`}));
  return [...base.filter(layer=>layer.type!=='symbol'),...detail.filter(layer=>layer.type!=='symbol'),
    ...base.filter(layer=>layer.type==='symbol'),...detail.filter(layer=>layer.type==='symbol')];
}
