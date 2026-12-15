import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import type {View} from './Home';

const detailHash = '#settings/storage';
type Origin = 'home-storage' | 'settings-storage' | 'drive-trigger' | 'download-storage';
type ReturnPoint = {view:View; trigger:Origin | 'view-title'; scroll:number; menu:boolean};

export function useStorageNavigation(view:View, setView:(v:View)=>void, menu:boolean, setMenu:(open:boolean)=>void) {
  const [detail,setDetail] = useState(location.hash===detailHash);
  const [returning,setReturning] = useState<ReturnPoint|null>(null);
  const origin = useRef<ReturnPoint|null>(null);

  useEffect(()=>{
    const previous = history.scrollRestoration;
    history.scrollRestoration='manual';
    function restore() {
      if (location.hash===detailHash) {
        setMenu(false);
        setReturning(null);
        setDetail(true);
      } else if (detail) {
        const point = origin.current;
        setView(point?.view ?? 'settings');
        setMenu(point?.menu ?? false);
        setReturning(point);
        setDetail(false);
      }
    }
    window.addEventListener('popstate',restore);
    return ()=>{
      window.removeEventListener('popstate',restore);
      history.scrollRestoration=previous;
    };
  },[detail,setMenu,setView]);

  useLayoutEffect(()=>{
    if (detail) {
      window.scrollTo(0,0);
      document.getElementById('storage-heading')?.focus({preventScroll:true});
    } else if (returning) {
      document.getElementById(returning.trigger)?.focus({preventScroll:true});
      window.scrollTo(0,returning.scroll);
      setReturning(null);
    }
  },[detail,returning]);

  function open(trigger:Origin) {
    document.getElementById('workspace-status')?.hidePopover?.();
    if (!detail) {
      origin.current={view,trigger,scroll:window.scrollY,menu};
      history.pushState(null,'',detailHash);
      setDetail(true);
    } else document.getElementById('storage-heading')?.focus();
    setMenu(false);
  }

  function leave() {
    if (!detail) return;
    history.replaceState(null,'',location.pathname+location.search);
    origin.current=null;
    setDetail(false);
    setMenu(false);
  }

  function back() {
    if (origin.current?.view==='settings' && origin.current.trigger==='settings-storage') {
      history.back();
      return;
    }
    leave();
    setView('settings');
    setReturning({view:'settings',trigger:'view-title',scroll:0,menu:false});
  }

  const backToDownload=detail && origin.current?.trigger==='download-storage'
    ? ()=>history.back() : undefined;
  return {detail,open,leave,back,backToDownload};
}
