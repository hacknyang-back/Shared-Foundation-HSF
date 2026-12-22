import { useEffect, useRef, useState } from 'react';
import { HN, HnElement, useEvery, useParts } from './hn-react';
import { readSample, restart, source } from './source';
import type { Words } from './words';

const share = HN.createShare();

export function Dashboard({ t }: { t: Words }) {
  const past = useRef<number[]>([]), here = useRef(true), [broken, setBroken] = useState(source.broken), [outcome, setOutcome] = useState<Element | null>(null), [time, setTime] = useState(() => new Date());
  const parts = useParts(() => {
    const metrics = HN.metrics([{ id: 'cpu', label: t.cpu, kind: 'usage' }, { id: 'memory', label: t.memory, kind: 'usage' }, { id: 'disk', label: t.disk, kind: 'usage' }]);
    return { metrics, verdict: HN.verdict(), fresh: HN.freshness({ staleAfter: 6000, watch: metrics.el }) };
  }, p => p.fresh.destroy(), [t]);
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);

  async function read() {
    if (!parts) return;
    try {
      const x = await share('sample', readSample);             // two parts asking at the same moment cost one request
      if (!here.current) return;
      past.current = [...past.current.slice(-59), x.cpu];
      const average = HN.sustained(past.current);
      parts.metrics.set('cpu', { value: x.cpu, judge: average, note: `${t.average} ${Math.round(average)}%` }); parts.metrics.set('memory', { value: x.memory }); parts.metrics.set('disk', { value: x.disk, foot: t.free });
      parts.verdict.set([{ label: t.cpu, state: HN.usageState(average) }, { label: t.memory, state: HN.usageState(x.memory) }, { label: t.disk, state: HN.usageState(x.disk), value: `${x.disk}%`, href: '?page=nodes' }]);
      parts.fresh.ok(x); HN.mark('data');
    } catch (e) { if (here.current) parts.fresh.fail(e); }
  }
  useEffect(() => { void read(); }, [parts]);
  useEvery(2000, read);
  useEvery(1000, () => setTime(new Date()));                    // a clock of its own: it does not wait for the request above

  async function change() {
    if (!window.confirm(t.sure)) return;
    try { const observed = await restart(); setOutcome(HN.result({ status: 'success', title: t.restarted, observed: t.observed + observed })); }
    catch (e) { setOutcome(HN.result({ status: 'failed', title: t.restarted, reason: e instanceof Error ? e.message : String(e) })); }
  }
  return <div className="hn-page">
    <header className="hn-page-head">
      <div><h1 className="hn-h1">{t.dashboard}</h1><p className="hn-lead">{t.note}</p></div>
      {parts && <HnElement el={parts.fresh.el} />}
      <time id="clock" aria-label={t.clock}>{time.toLocaleTimeString(document.documentElement.lang)}</time>
      <button id="broken" type="button" className="hn-btn" aria-pressed={broken} onClick={() => { source.broken = !broken; setBroken(!broken); }}>{broken ? t.join : t.cut}</button>
      <button id="restart" type="button" className="hn-btn" onClick={() => void change()}>{t.restart}</button>
    </header>
    <div aria-live="polite">{outcome && <HnElement el={outcome} />}</div>
    {parts && <div className="hn-bento"><HnElement className="s8" el={parts.metrics.el} /><HnElement className="s4 wide" el={parts.verdict.el} /></div>}
  </div>;
}
