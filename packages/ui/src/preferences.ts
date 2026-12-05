export type Presentation = {version:1; theme:'light'|'dark'|'contrast'; textSize:100|125|150|200; motion:'system'|'reduce'};
export const defaults:Presentation = {version:1,theme:'light',textSize:100,motion:'system'};
export const preferenceKey='offline-kit.presentation.v1';
export interface PreferenceStore {getItem(key:string):string|null; setItem(key:string,value:string):void; removeItem(key:string):void}
export function decodePreferences(raw:string|null):Presentation {
  if(!raw||raw.length>512)return {...defaults};
  try {
    const p=JSON.parse(raw);
    if(!p||typeof p!=='object'||p.version!==1||!['light','dark','contrast'].includes(p.theme)||
      ![100,125,150,200].includes(p.textSize)||!['system','reduce'].includes(p.motion)||
      Object.keys(p).some(k=>!['version','theme','textSize','motion'].includes(k)))return {...defaults};
    return {version:1,theme:p.theme,textSize:p.textSize,motion:p.motion};
  } catch {return {...defaults};}
}
export function loadPreferences(store:PreferenceStore):Presentation {
  try{return decodePreferences(store.getItem(preferenceKey));}catch{return {...defaults};}
}
export function savePreferences(store:PreferenceStore,p:Presentation):boolean {
  // Rebuild the allowlisted record; never serialize caller-supplied extra data.
  const clean=decodePreferences(JSON.stringify({version:p.version,theme:p.theme,textSize:p.textSize,motion:p.motion}));
  try{store.setItem(preferenceKey,JSON.stringify(clean));return true;}catch{return false;}
}
export function applyPreferences(p:Presentation,element:HTMLElement=document.documentElement) {
  element.dataset.theme=p.theme;element.dataset.motion=p.motion;element.style.fontSize=`${p.textSize}%`;
}
