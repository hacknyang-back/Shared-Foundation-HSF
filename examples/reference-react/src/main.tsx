import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App, PREFIX } from './App';
import { HN } from './hn-react';
import { source } from './source';

HN.initLook({ prefix: PREFIX, skins: '../../dist/skins/{}.css' });          // hn-boot.js in <head> already set the attributes; from here on changes are followed
const root = createRoot(document.getElementById('root')!);
const show = () => root.render(<StrictMode><App /></StrictMode>);
show();
Object.assign(window, { reference: { HN, source, show, end: () => root.render(null) } });          // for the tests of this repository; a product leaves this out
