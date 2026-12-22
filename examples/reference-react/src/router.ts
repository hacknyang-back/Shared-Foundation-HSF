// The product's router. Any router works: the frame needs to know the open page and a function to go somewhere.
import { useSyncExternalStore } from 'react';
const listen = (changed: () => void) => { window.addEventListener('popstate', changed); return () => window.removeEventListener('popstate', changed); };
const page = () => new URLSearchParams(location.search).get('page') ?? 'dashboard';
export const usePage = () => useSyncExternalStore(listen, page, () => 'dashboard');
export function go(href: string) { if (href !== location.search) { history.pushState(null, '', href); window.dispatchEvent(new PopStateEvent('popstate')); } }
