import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import {setScenario} from './fixtures';
import {App} from '../src/App';
import {applyPreferences,defaults,type Presentation} from '../../packages/ui/src/preferences';
import './style.css';
function Review(){
 const [prefs,setPrefs]=useState<Presentation>(defaults),[scenario,setState]=useState('ready');
 function change(next:Presentation){setPrefs(next);applyPreferences(next);}
 return <><section className="screen-review-controls" aria-label="Synthetic review controls"><strong>BR-02 · Screen review</strong><span>Synthetic content · File actions disabled</span>
 <label>Theme<select aria-label="Review theme" value={prefs.theme} onChange={e=>change({...prefs,theme:e.target.value as Presentation['theme']})}><option value="light">Light</option><option value="dark">Dark</option><option value="contrast">High contrast</option></select></label>
 <label>Text<select aria-label="Review text size" value={prefs.textSize} onChange={e=>change({...prefs,textSize:Number(e.target.value) as Presentation['textSize']})}><option value="100">100%</option><option value="200">200%</option></select></label>
 <label>Fixture<select aria-label="Review fixture" value={scenario} onChange={e=>{setScenario(e.target.value);setState(e.target.value);}}><option value="ready">Ready</option><option value="empty">Empty</option><option value="unavailable">Source unavailable</option></select></label></section><App key={scenario}/></>;
}
applyPreferences(defaults);
createRoot(document.getElementById('root')!).render(<Review/>);
