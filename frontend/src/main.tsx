import React from 'react';
import {createRoot} from 'react-dom/client';
import {App} from './App';
import {applyPreferences,defaults,loadPreferences} from '../../packages/ui/src/preferences';

try{applyPreferences(loadPreferences(window.localStorage));}catch{applyPreferences(defaults);}
createRoot(document.getElementById('root')!).render(<App/>);
