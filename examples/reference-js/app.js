// Reference product in plain JavaScript. What a product writes: its data source, its menu, its pages. The frame, the look, the timers and the
// states come from the foundation. Every page is a function (box, scope): what it starts through scope ends when the page is left.
(() => {
const { h, icon } = HN, PREFIX = 'ref-js', source = { broken: false, calls: 0, cpu: 34, memory: 58, running: true };

// ── the product's own data source: invented numbers and a switch that breaks the connection
const wander = (v, lo, hi) => Math.min(hi, Math.max(lo, v + (Math.random() - .5) * 6)), wire = () => new Promise(done => setTimeout(done, 40));
async function readSample() {
  source.calls++;
  await wire();
  if (source.broken) throw new Error('sample: connection lost');
  source.cpu = wander(source.cpu, 12, 70); source.memory = wander(source.memory, 45, 72);
  const time = new Date().toISOString();                          // a real product sends both times from the server
  return { at: time, now: time, cpu: source.cpu, memory: source.memory, disk: 81 };
}
/** A change, then a second question: what is the state now? Only that answer is a success. */
async function restart() {
  await wire();
  if (source.broken) throw new Error('sample: connection lost');
  return source.running ? 'running' : 'stopped';
}
const share = HN.createShare();

// ── language: <html lang> decides, for the words of the foundation as well
const kept = () => { try { return localStorage.getItem(PREFIX + '.lang') === 'en' ? 'en' : 'ko'; } catch { return 'ko'; } };
let lang = document.documentElement.lang = kept(), t = WORDS[lang], shell = null, view = null, at = null;

const nav = () => [
  { id: 'overview', label: t.overview, icon: 'home', items: [{ id: 'dashboard', label: t.dashboard, icon: 'chart', href: '#/dashboard' }, { id: 'states', label: t.states, icon: 'info', href: '#/states' }] },
  { id: 'work', label: t.work, icon: 'server', items: [{ id: 'nodes', label: t.nodes, icon: 'server', href: '#/nodes' }, { id: 'jobs', label: t.jobs, icon: 'clock', href: '#/jobs' }] },
  { id: 'console', label: t.console, icon: 'terminal', href: '#/console' },
  { id: 'settings', label: t.settings, icon: 'settings', href: '#/settings' },
];
const head = (title, ...rest) => h('header.hn-page-head', h('div', h('h1.hn-h1', title)), ...rest);
const button = (id, text, onclick) => h('button.hn-btn', { type: 'button', id, onclick }, text);

// ── pages
function dashboard(box, scope) {
  const past = [], outcome = h('div', { 'aria-live': 'polite' }), clock = h('time', { id: 'clock', 'aria-label': t.clock });
  const metrics = HN.metrics([{ id: 'cpu', label: t.cpu, kind: 'usage' }, { id: 'memory', label: t.memory, kind: 'usage' }, { id: 'disk', label: t.disk, kind: 'usage' }]);
  const verdict = HN.verdict(), fresh = HN.freshness({ staleAfter: 6000, watch: metrics.el });
  scope.add(() => fresh.destroy());
  const cut = button('broken', '', () => { source.broken = !source.broken; label(); }), label = () => { cut.textContent = source.broken ? t.join : t.cut; cut.setAttribute('aria-pressed', source.broken); };
  label();
  async function read() {
    try {
      const x = await share('sample', readSample);                // two parts asking at the same moment cost one request
      if (scope.signal.aborted) return;
      past.push(x.cpu); if (past.length > 60) past.shift();
      const average = HN.sustained(past);
      metrics.set('cpu', { value: x.cpu, judge: average, note: `${t.average} ${Math.round(average)}%` }); metrics.set('memory', { value: x.memory }); metrics.set('disk', { value: x.disk, foot: t.free });
      verdict.set([{ label: t.cpu, state: HN.usageState(average) }, { label: t.memory, state: HN.usageState(x.memory) }, { label: t.disk, state: HN.usageState(x.disk), value: `${x.disk}%`, href: '#/nodes' }]);
      fresh.ok(x); HN.mark('data');
    } catch (e) { if (!scope.signal.aborted) fresh.fail(e); }
  }
  async function change() {
    if (!window.confirm(t.sure)) return;
    try { const observed = await restart(); outcome.replaceChildren(HN.result({ status: 'success', title: t.restarted, observed: t.observed + observed })); }
    catch (e) { outcome.replaceChildren(HN.result({ status: 'failed', title: t.restarted, reason: e.message })); }
  }
  const tick = () => { clock.textContent = new Date().toLocaleTimeString(lang); };
  tick(); read(); scope.every(2000, read); scope.every(1000, tick);          // a clock of its own: it does not wait for the request
  box.append(h('header.hn-page-head', h('div', h('h1.hn-h1', t.dashboard), h('p.hn-lead', t.note)), fresh.el, clock, cut, button('restart', t.restart, change)), outcome,
    h('div.hn-bento', h('div.s8', metrics.el), h('div.s4.wide', verdict.el)));
}
const states = box => box.append(head(t.states), HN.block('empty'), HN.block('denied'), HN.block('error', { detail: 'timeout' }), HN.result({ status: 'success', title: t.restart }), HN.result({ status: 'failed', title: t.restart, reason: 'exit 3' }));
const table = title => box => box.append(head(title), h('section.hn-panel', h('div.hn-table-wrap', h('table.hn-table', h('thead', h('tr', h('th', t.name), h('th', t.state), h('th.num', t.value))),
  h('tbody', Array.from({ length: 12 }, (_, i) => h('tr', h('td', `${title}-${i + 1}`), h('td', h('span.hn-badge.ok', t.normal)), h('td.num', (i + 1) * 12)))))), h('div.hn-table-foot', t.total)));
function terminal(box, scope) {
  let full = false; const b = button('full', t.full, () => { shell.setImmersive(full = !full); b.textContent = full ? t.leave : t.full; });
  scope.add(() => shell.setImmersive(false));                     // whoever leaves the page gets the menu back
  box.append(head(t.console, b), h('textarea.hn-input', { rows: 8, cols: 40, 'data-hn-keys': 'own', 'aria-label': t.memo }));
}
function settings(box, scope) {
  const seg = h('div.hn-seg', { role: 'group', 'aria-label': t.brightness }, ['light', 'dark', 'system'].map(c => h('button', { type: 'button', 'data-choice': c, onclick: () => HN.setTheme(c) }, t[c])));
  const show = () => { for (const b of seg.children) b.setAttribute('aria-pressed', b.dataset.choice === HN.getThemeChoice()); };
  scope.on(window, 'hn:theme', show); show();
  box.append(head(t.settings), h('section.hn-panel', h('div.hn-panel-head', h('h2', t.brightness)), h('div.hn-panel-body', seg)));
}
const missing = box => box.append(HN.block('empty', { title: t.missing }));
const page = id => ({ dashboard, states, console: terminal, settings, nodes: table(t.nodes), jobs: table(t.jobs) })[id] || missing;

// ── the frame
const words = () => ({ brand: { family: 'HackNyang', name: t.product, href: '#/dashboard', mascot: { src: '../brands/sample-a.svg', alt: '' } }, nav: nav(), search: { label: t.search, shortcut: 'k', onOpen: () => { location.hash = '#/nodes'; } },
  actions: [{ label: t.action, icon: 'box', primary: true, run() {} }, h('div.hn-seg', { id: 'lang', role: 'group', 'aria-label': 'Language' }, ['ko', 'en'].map(l => h('button', { type: 'button', lang: l, 'aria-pressed': String(lang === l), onclick: () => choose(l) }, l === 'ko' ? '한국어' : 'EN')))],
  status: [h('span', t.last), h('code', 'sample --check')], user: { name: t.account } });
function show(item) { at = item; document.title = `${item ? item.label : t.missing} · ${t.product}`; view.show(page(item && item.id)); }
function choose(l) {
  try { localStorage.setItem(PREFIX + '.lang', l); } catch { /* blocked: for this page only */ }
  lang = document.documentElement.lang = l; t = WORDS[l];
  shell.update(words()); show(at && nav().flatMap(e => e.items || [e]).find(i => i.id === at.id));
  document.querySelector(`#lang [lang=${l}]`).focus();            // the buttons were drawn again
}
function start() {
  if (shell) return;
  shell = HN.createShell(document.getElementById('root'), { ...words(), routing: 'hash', storagePrefix: PREFIX, lookPicker: { system: true }, target: { name: 'node-01', icon: 'server', state: 'ok' }, onRoute: item => show(item) });
  view = HN.outlet(shell.main); shell.setBadge('jobs', 3);
  if (!location.hash) history.replaceState(null, '', '#/dashboard');
  HN.mark('interactive');
}
function end() { if (shell) { view.destroy(); shell.destroy(); shell = view = null; } }
start();
window.reference = { HN, source, show: start, end };              // for the tests of this repository; a product leaves this out
})();
