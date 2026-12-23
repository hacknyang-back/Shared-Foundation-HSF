// Honest state on screen: how fresh a value is, why something is missing, what a change really did. Rules: docs/STABILITY.md.
import { usageState, THRESHOLDS, gauge } from './hn-gauge.js';
import { scope } from './hn-runtime.js';
import { L, locale } from './hn-labels.js';
import { h, icon, unsafe } from './hn-dom.js';

const DOT = { ok: 'ok', warn: 'warn', crit: 'err' };
export const stateWord = s => L(['ok', 'warn', 'crit', 'perm'].includes(s) ? s : 'unknown');
/** The time of a value; with the date when it is not from today: "00:53" alone would hide that it is three days old. */
const clockText = ms => { const d = new Date(ms), today = d.toDateString() === new Date().toDateString(); return today ? d.toLocaleTimeString(locale()) : d.toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'medium' }); };
const millis = t => (t === null ? NaN : typeof t === 'number' || /^\d{10,}$/.test(t) ? Number(t) : new Date(t).getTime());          // a server often sends ISO text
const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };

/** Freshness label. It turns stale BY ITSELF when no new sample arrives; an old value is never shown as the current one.
 *    f.ok({ at, now, source })   at: when the value was measured, now: the same clock's present time (give both when they come from
 *                                a server, so a wrong clock on this computer does not matter). Milliseconds, ISO text or a Date.
 *                                source 'cached' = remembered, says so. A time that cannot be read is never shown as live.
 *    f.fail(reason)              the last good time stays visible, the reason goes to the tooltip and f.reason
 *  watch: an element that gets data-hn-stale="true" while its values are not current. */
export function freshness({ staleAfter = 10000, watch = null, onChange = null } = {}) {
  const word = h('span'), el = h('span.hn-fresh', { role: 'status' }, h('span.hn-dot'), word), s = scope();
  let state = 'loading', at = null, due = 0, timer = 0, day = 0, source = 'live';
  const f = { el, reason: '', get state() { return state; }, get at() { return at; } }, later = (fn, ms) => (s.destroyed ? 0 : setTimeout(fn, ms));          // an answer may come after destroy()
  function paint(next) {
    const changed = next !== state; state = next;
    const text = next === 'loading' ? L('loading') : next === 'live' ? L('live') : next === 'cached' ? L('cached', { t: clockText(at) }) : at === null ? L('failed') : L('stale', { t: clockText(at) });
    put(word, text);         // a live region must not repeat itself every 2 s
    el.dataset.state = next; el.title = f.reason;
    if (watch) watch.dataset.hnStale = String(next === 'stale' || next === 'error');
    clearTimeout(day); if (at !== null && next !== 'live') day = later(() => paint(state), new Date().setHours(24, 0, 1, 0) - Date.now());          // from midnight on the time needs its date
    if (changed) onChange?.(next);
  }
  const check = () => paint((state === 'live' || state === 'cached') && Date.now() >= due ? 'stale' : state);
  f.ok = ({ at: measured = Date.now(), now: present = Date.now(), source: src = 'live' } = {}) => {
    const t = millis(measured), now = millis(present);
    if (!Number.isFinite(t) || !Number.isFinite(now)) return f.fail(L('badTime'));
    at = t; source = src; f.reason = '';
    const left = Math.min(staleAfter, staleAfter - (now - t));          // a time in the future (two clocks) does not make a value live longer
    due = Date.now() + left; clearTimeout(timer);
    if (left <= 0) return paint('stale');
    timer = later(check, left + 5);
    paint(source === 'cached' ? 'cached' : 'live');
  };
  f.fail = (reason = '') => { clearTimeout(timer); f.reason = String(reason?.message || reason); paint(at === null ? 'error' : 'stale'); };
  f.loading = () => { if (at === null) paint('loading'); };
  f.destroy = () => s.destroy();
  s.on(document, 'visibilitychange', check);                        // timers of a hidden tab may be late
  s.add(() => { clearTimeout(timer); clearTimeout(day); });
  paint('loading');
  return f;
}

const BLOCK = { loading: 'clock', empty: 'list', error: 'alert', denied: 'lock', unsupported: 'info' };
/** A place without content says which of the five it is. "Could not be read" must never look like "there is nothing". */
export function block(kind, { title, detail, action } = {}) {
  return h('div.hn-block', { 'data-kind': kind, role: kind === 'error' ? 'alert' : 'status', 'aria-busy': kind === 'loading' ? 'true' : null },
    icon(BLOCK[kind] || 'info'), h('b', title || L(kind)), detail ? h('p', String(detail)) : null, action ? h('button.hn-btn', { type: 'button', onclick: action.run }, action.label) : null);
}

// the result vocabulary of LAC's ActionResult
const RESULT = { success: ['ok', 'check', 'rSuccess'], unverified: ['warn', 'alert', 'rUnverified'], no_change: ['', 'info', 'rNoChange'], failed: ['err', 'alert', 'rFailed'], permission_required: ['perm', 'lock', 'rDenied'],
  confirmation_required: ['warn', 'alert', 'rConfirm'], invalid: ['warn', 'alert', 'rInvalid'], unsupported: ['', 'info', 'rUnsupported'] };
export const RESULT_STATUS = Object.keys(RESULT);
/** What a change did. 'success' needs `observed` (what was read back from the system AFTER the change); without it the notice says
 *  "ran, but not confirmed". A failure always states a reason. undo: only when the product really can take the change back. */
export function result({ status, title, reason, observed, undo }) {
  const st = status === 'success' && (observed ?? '') === '' ? 'unverified' : RESULT[status] ? status : 'failed';
  const [tone, ic, key] = RESULT[st], bad = st === 'failed';
  return h('div.hn-result', { 'data-status': st, 'data-tone': tone || null, role: bad ? 'alert' : 'status' }, icon(ic),
    h('div', h('b', title ? `${title} — ${L(key)}` : L(key)), reason || bad ? h('p', reason || L('noReason')) : null, st === 'success' ? h('p', String(observed)) : null),
    undo ? h('button.hn-btn.sm', { type: 'button', onclick: undo.run }, undo.label || L('undo')) : null);
}

/** Summary numbers, drawn as ring tiles in Classic and as large numbers in Ember from the same data.
 *  defs: [{ id, label, kind: 'usage' | 'value', unit, href, thresholds }]
 *    usage = a share of a known total in %; its state comes from the one shared rule (75 / 90, or the product's thresholds)
 *    value = a count or rate; no percentage is invented, the product passes the state (or none)
 *  set(id, { value, judge, state, note, foot })   judge: the value to judge by, e.g. the 30 s average, while `value` is shown */
// Width of a text in em: Pretendard with tabular digits, every letter `closer` by what Ember sets (.055, a long one .04, the unit 0). A number is as large as its cell allows (Ember, arena),
// and what it needs is known from this without measuring the page. ADVANCE: ' ' to '~', one character each, its code less 28 is the width in 1/100 em
// (the font's own table; tests/test_skins.py compares). The rest: Hangul and other full-width letters, then a middle value.
const ADVANCE = '56BXYrY0>>K[6G5=ZZZZZZZZZZ55[[[Lt]ZaaUTcc4PZQqdeXeYYYc]xY[W>=>HFKRWQWS>VT22P2oTUVV?N>SQjOQO>;>[';
const wide = c => (/\d/.test(c) ? .614 : c > '\u2e7f' ? .864 : c === '·' ? .254 : (ADVANCE.charCodeAt(c.charCodeAt(0) - 32) - 28 || 64) / 100);
const ems = (s, closer = 0) => [...s].reduce((n, c) => n + wide(c) - closer, 0);
export function metrics(defs) {
  const parts = new Map(), link = d => (unsafe(d.href) ? null : d.href);
  const el = h('div.hn-metrics', defs.map(d => {
    const usage = d.kind === 'usage', th = d.thresholds || THRESHOLDS;
    const state = h('div.state'), num = h('b.hn-m-num'), foot = h('div.foot'), ring = usage ? gauge({ label: d.label }) : null, bar = usage ? h('i') : null;
    const track = usage ? h('div.hn-track', { role: 'meter', 'aria-label': d.label, 'aria-valuemin': 0, 'aria-valuemax': 100 }, bar, h('u'), h('u')) : null;
    if (usage) [th.warn, th.crit].forEach((v, k) => { track.children[k + 1].style.left = `${v}%`; });
    const card = h(link(d) ? 'a.hn-panel.hn-metric.hn-m' : 'div.hn-panel.hn-metric.hn-m', { href: link(d), 'data-kind': usage ? 'usage' : 'value', title: usage ? `${L('warn')} ≥ ${th.warn}% · ${L('crit')} ≥ ${th.crit}%` : null },
      h('div.main', h('div.label', d.label), state), ring, num, track, foot);
    parts.set(d.id, { d, th, usage, state, num, foot, ring, bar, track, card });
    return card;
  }));
  const api = { el, set(id, { value, judge = value, state, note = '', foot = '' } = {}) {
    const p = parts.get(id); if (!p) return;
    const has = p.usage ? Number.isFinite(value) : (value ?? '') !== '';
    const st = !has ? 'unknown' : state || (p.usage ? usageState(judge, p.th) : null);
    // 74.9 is not written as 75 while it is judged to be below 75
    const whole = v => (usageState(Math.round(v), p.th) === usageState(v, p.th) ? Math.round(v) : Math.floor(v));
    const text = !has ? '—' : typeof value === 'number' ? (p.usage ? String(whole(value)) : value.toLocaleString(locale())) : String(value);
    const said = st && (has && st === 'unknown' ? L('pending') : stateWord(st)), sig = [text, value, st, said, note, foot].join('\n');
    if (p.sig === sig && typeof note !== 'object') return; p.sig = sig;
    const long = text.length > 5, unit = has ? (p.usage ? '%' : p.d.unit || '') : '';          // a long one may break between words: its longest word counts
    p.num.classList.toggle('long', long); p.card.toggleAttribute('data-long', long);
    const closer = long ? .04 : .055, em = s => ems(s, closer);
    for (const [k, v] of [['num', Math.max(...(long ? text.split(' ') : [text]).map(em))], ['line', em(text)], ['unit', unit ? .22 + ems(String(unit)) : 0]]) p.card.style.setProperty(`--hn-${k}-em`, v.toFixed(2));
    if (st) p.card.dataset.state = st; else delete p.card.dataset.state;
    p.num.replaceChildren(text, ...(unit ? [h('small', unit)] : []));
    p.state.replaceChildren(...(st ? [h('span.hn-dot', { class: DOT[st] }), h('b', said)] : []), ...(note ? [h('small', note)] : []));
    p.foot.textContent = foot;
    if (p.usage) {
      const words = has ? `${text}% — ${said}` : said;
      p.ring.set(has ? value : NaN, st, { text: has ? text : '—', valuetext: words });
      p.bar.style.width = `${has ? Math.min(100, Math.max(0, value)) : 0}%`;
      p.track.dataset.state = st; p.track.setAttribute('aria-valuetext', words);
      if (has) p.track.setAttribute('aria-valuenow', Math.min(100, Math.max(0, whole(value)))); else p.track.removeAttribute('aria-valuenow');
    }
  } };
  defs.forEach(d => api.set(d.id));
  return api;
}

/** One sentence for the whole screen, from the checks behind it: [{ label, state: ok|warn|crit|unknown|perm, value, href }]
 *  A check that could not be read is not "normal", and stays in the sentence next to a caution or a critical item.
 *  'perm' (the product may not do something) is listed but is not a fault of the system; with nothing else checked, nothing is known.
 *  set() changes only the rows that differ, so a refresh takes neither the keyboard focus nor a click away. */
export function verdict() {
  const say = h('h2'), list = h('ul.hn-checks'), el = h('section.hn-panel.hn-verdict', say, list); let rows = [];
  function row(href) {
    const r = { href, label: h('span'), value: h('b'), state: null };
    r.box = h(href ? 'a.hn-check' : 'div.hn-check', { href }, icon('info', 'sm'), r.label, r.value); r.li = h('li', r.box);
    return r;
  }
  return { el, set(checks) {
    const n = s => checks.filter(c => c.state === s).length, crit = n('crit'), warn = n('warn'), ok = n('ok'), perm = n('perm'), unknown = checks.length - crit - warn - ok - perm;
    const unread = unknown || (ok || crit || warn ? 0 : perm), also = unread ? ` · ${L('unread', { n: unread })}` : '';
    const all = crit ? 'crit' : warn ? 'warn' : unread || !checks.length ? 'unknown' : 'ok';
    if (el.dataset.state !== all) el.dataset.state = all;
    put(say, crit ? L('critical', { n: crit }) + also : warn ? L('need', { n: warn }) + also : unread ? L('unread', { n: unread }) : checks.length ? L('allOk') : L('noChecks'));
    // the row of the same check, else one with the same address, else a new one; rows that stay are not moved
    const old = rows, hrefs = checks.map(c => (c.href && !unsafe(c.href) ? c.href : null)), take = f => { const k = old.findIndex(f); return k < 0 ? null : old.splice(k, 1)[0]; };
    rows = checks.map((c, i) => take(r => r.href === hrefs[i] && r.label.textContent === String(c.label))).map((r, i) => r || take(x => x.href === hrefs[i]) || row(hrefs[i]));
    old.forEach(r => r.li.remove());
    checks.forEach((c, i) => {
      const r = rows[i], state = c.state ?? '';
      if (list.children[i] !== r.li) list.insertBefore(r.li, list.children[i] || null);
      if (r.state !== state) { r.state = state; if (state) r.box.dataset.state = state; else delete r.box.dataset.state; r.box.firstChild.replaceWith(icon(state === 'ok' ? 'check' : state === 'perm' ? 'lock' : state === 'warn' || state === 'crit' ? 'alert' : 'info', 'sm')); }
      put(r.label, String(c.label)); put(r.value, [c.value, state === 'ok' || state === 'perm' ? null : stateWord(state)].filter(v => (v ?? '') !== '').join(' · '));
    });
  } };
}

/** The place where pages appear. show(render): the page before it is ended first, a page that finishes late is dropped, an error is
 *  shown with its reason. render(container, scope) may return a clean-up function. → true when this page is the one on screen */
export function outlet(el) {
  let seq = 0, current = null;
  return {
    async show(render) {
      const my = ++seq, s = scope(), box = h('div.hn-page');
      current?.destroy(); current = s;
      el.replaceChildren(block('loading'));
      try {
        s.add(await render(box, s));
        if (my !== seq) return false;
        el.replaceChildren(box); el.scrollTop = 0;
        return true;
      } catch (e) {
        s.destroy();
        if (my !== seq) return false;
        console.error(e);
        el.replaceChildren(block('error', { detail: e?.message || e }));
        return false;
      }
    },
    destroy() { seq++; current?.destroy(); current = null; el.replaceChildren(); },
  };
}
