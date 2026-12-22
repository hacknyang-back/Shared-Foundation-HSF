import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useMemo, useState } from 'react';
import { HN, HnElement, HnShell, useLook, useParts } from './hn-react';
import { Dashboard } from './Dashboard';
import { go, usePage } from './router';
import { WORDS, type Lang, type Words } from './words';

const Console = lazy(() => import('./Console'));
export const PREFIX = 'ref-react';
const badges = { jobs: 3 };
const stored = (): Lang => { try { return localStorage.getItem(`${PREFIX}.lang`) === 'en' ? 'en' : 'ko'; } catch { return 'ko'; } };

const menu = (t: Words): HN.NavEntry[] => [
  { id: 'overview', label: t.overview, icon: 'home', items: [{ id: 'dashboard', label: t.dashboard, icon: 'chart', href: '?page=dashboard' }, { id: 'states', label: t.states, icon: 'info', href: '?page=states' }] },
  { id: 'work', label: t.work, icon: 'server', items: [{ id: 'nodes', label: t.nodes, icon: 'server', href: '?page=nodes' }, { id: 'jobs', label: t.jobs, icon: 'clock', href: '?page=jobs' }] },
  { id: 'console', label: t.console, icon: 'terminal', href: '?page=console' },
  { id: 'settings', label: t.settings, icon: 'settings', href: '?page=settings' },
];

function Table({ t, title }: { t: Words; title: string }) {
  return <div className="hn-page"><header className="hn-page-head"><div><h1 className="hn-h1">{title}</h1></div></header>
    <section className="hn-panel"><div className="hn-table-wrap"><table className="hn-table"><thead><tr><th>{t.name}</th><th>{t.state}</th><th className="num">{t.value}</th></tr></thead>
      <tbody>{Array.from({ length: 12 }, (_, i) => <tr key={i}><td>{title}-{i + 1}</td><td><span className="hn-badge ok">{t.normal}</span></td><td className="num">{(i + 1) * 12}</td></tr>)}</tbody></table></div><div className="hn-table-foot">{t.total}</div></section></div>;
}
function States({ t }: { t: Words }) {
  const parts = useParts(() => [HN.block('empty'), HN.block('denied'), HN.block('error', { detail: 'timeout' }), HN.result({ status: 'success', title: t.restart }), HN.result({ status: 'failed', title: t.restart, reason: 'exit 3' })], () => {}, [t]);
  return <div className="hn-page"><header className="hn-page-head"><div><h1 className="hn-h1">{t.states}</h1></div></header>{parts?.map((el, i) => <HnElement key={i} el={el} />)}</div>;
}
function Settings({ t }: { t: Words }) {
  const look = useLook();
  return <div className="hn-page"><header className="hn-page-head"><div><h1 className="hn-h1">{t.settings}</h1></div></header>
    <section className="hn-panel"><div className="hn-panel-head"><h2>{t.brightness}</h2></div><div className="hn-panel-body"><div className="hn-seg" role="group" aria-label={t.brightness}>
      {(['light', 'dark', 'system'] as const).map(c => <button key={c} type="button" data-choice={c} aria-pressed={look.choice === c} onClick={() => look.setTheme(c)}>{t[c]}</button>)}</div></div></section></div>;
}

export function App() {
  const [lang, setLang] = useState<Lang>(stored), [immersive, setImmersive] = useState(false), page = usePage(), t = WORDS[lang];
  // before the children draw: the words of the foundation follow <html lang>
  if (document.documentElement.lang !== lang) document.documentElement.lang = lang;
  const choose = useCallback((l: Lang) => { try { localStorage.setItem(`${PREFIX}.lang`, l); } catch { /* blocked: for this page only */ } setLang(l); }, []);
  const nav = useMemo(() => menu(t), [t]), brand = useMemo(() => ({ family: 'HackNyang', name: t.product, href: '?page=dashboard', mascot: { src: '../brands/sample-a.svg', alt: '' } }), [t]);
  const target = useMemo(() => ({ name: 'node-01', icon: 'server', state: 'ok' }), []), search = useMemo(() => ({ label: t.search, shortcut: 'k', onOpen: () => go('?page=nodes') }), [t]);
  const known = nav.flatMap(e => ('items' in e ? e.items : [e])).find(i => i.id === page);
  useLayoutEffect(() => { document.title = `${known?.label ?? t.missing} · ${t.product}`; }, [known, t]);
  useEffect(() => { if (page !== 'console') setImmersive(false); }, [page]);
  useEffect(() => { HN.mark('interactive'); }, []);
  return <HnShell brand={brand} nav={nav} active={known ? page : null} navigate={go} lang={lang} target={target} search={search} badges={badges} storagePrefix={PREFIX} lookPicker={PICKER} immersive={immersive}
    actions={<>
      <button type="button" className="hn-btn primary"><HnIcon name="box" /><span className="lbl">{t.action}</span></button>
      <div className="hn-seg" id="lang" role="group" aria-label="Language">{(['ko', 'en'] as const).map(l => <button key={l} type="button" lang={l} aria-pressed={lang === l} onClick={() => choose(l)}>{l === 'ko' ? '한국어' : 'EN'}</button>)}</div></>}
    status={<><span>{t.last}</span><code>sample --check</code></>}
    account={<><span className="hn-avatar" aria-hidden="true">{t.account[0]}</span><span className="who">{t.account}</span></>}>
    {page === 'dashboard' ? <Dashboard t={t} /> : page === 'states' ? <States t={t} /> : page === 'settings' ? <Settings t={t} /> : page === 'console' ? <Suspense fallback={null}><Console t={t} immersive={immersive} setImmersive={setImmersive} /></Suspense>
      : known ? <Table t={t} title={known.label} /> : <Missing t={t} />}
  </HnShell>;
}
const PICKER = { system: true };
function Missing({ t }: { t: Words }) { const parts = useParts(() => HN.block('empty', { title: t.missing }), () => {}, [t]); return parts && <HnElement el={parts} />; }
function HnIcon({ name }: { name: string }) { const el = useParts(() => HN.icon(name, 'sm'), () => {}, [name]); return el && <HnElement className="ref-icon" el={el} />; }
