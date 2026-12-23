// Layout and brightness, stored and applied in one place. Two independent choices make the four modes:
//   layout      <html data-design="ember|classic">      key hn.design
//   brightness  <html data-theme="light|dark">          key hn.theme     (no choice: the OS setting, followed live)
// Events on window: 'hn:theme' after every change (charts redraw), 'hn:design' before it when the layout changed.
// Origin: LAC v1.2.1 js/theme.js + HADS 1.0.0 js/hn-theme.js (the HNTheme API and its key keep working, see HNTheme below).
export const DESIGNS = ['ember', 'classic'];
// Looks that are a stylesheet of their own on top of one of the two layouts. The page keeps its elements and its layout logic; the file is
// fetched when a person chooses the look and dropped when they leave it. A product offers them by saying where the files are (skins).
//   <html data-design="ember" data-skin="arena">      a file that does not arrive leaves the plain layout, never a broken page
export const SKINS = Object.freeze({ arena: 'ember', dense: 'classic' });
export const THEMES = ['light', 'dark'];
// A stored layout that is not part of the standard any more. It is read as its replacement and the stored value is left
// alone until the user chooses again, so going back to an older product version still finds the old choice.
export const RETIRED = { orbit: 'classic' };

const look = { themeKey: 'hn.theme', designKey: 'hn.design', designs: DESIGNS, design: 'ember', skins: '', managed: false, wired: false, labels: null };
const memory = new Map();          // private mode / blocked storage: the choice still works for this page
const read = k => { try { const v = localStorage.getItem(k); if (v !== null) return v; } catch { /* blocked */ } return memory.get(k) ?? null; };
const forget = k => { memory.delete(k); try { localStorage.removeItem(k); } catch { /* blocked */ } };
const write = (k, v) => { memory.set(k, v); try { localStorage.setItem(k, v); memory.delete(k); } catch { /* blocked */ } };
const osDark = () => typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: dark)').matches;
const root = () => document.documentElement;

export const getTheme = () => { const v = read(look.themeKey); return THEMES.includes(v) ? v : osDark() ? 'dark' : 'light'; };
/** What the user chose: 'light', 'dark' or 'system' (no choice, the OS setting is followed). getTheme() says what that means right now. */
export const getThemeChoice = () => { const v = read(look.themeKey); return THEMES.includes(v) ? v : 'system'; };
export function getDesign() {
  if (!look.managed) return root().dataset.design === 'ember' ? 'ember' : 'classic';
  const v = read(look.designKey), known = RETIRED[v] || v, ok = d => look.designs.includes(d) && !broken.has(d);
  return [known, SKINS[known], look.design, SKINS[look.design], ...look.designs].find(ok) || 'classic';
}
/** The layout under the look: what decides between the icon rail and the labelled menu. */
export const getLayout = () => (root().dataset.design === 'ember' ? 'ember' : 'classic');
export const getDesigns = () => [...look.designs];

function paintButtons() {
  const next = root().dataset.theme === 'dark' ? 'light' : 'dark', tip = look.labels?.[next] || (next === 'dark' ? 'Switch to dark mode' : 'Switch to light mode');
  document.querySelectorAll('[data-hn-theme-toggle]').forEach(b => { b.title = tip; b.setAttribute('aria-label', tip); });
}

// ── stylesheets of the looks: at most one stays in the page
const broken = new Set(), loading = new Map(); let wanted = null;
const sheets = id => [...document.querySelectorAll('link[data-hn-skin]')].filter(l => l.dataset.hnSkin === id);
const drop = id => { if (!loading.has(id)) sheets(id).forEach(l => l.remove()); };
// a missing file (404) leaves an empty sheet, not none; the rules of another origin cannot be read, that one is there
const filled = l => { try { return l.sheet?.cssRules.length > 0; } catch { return true; } };
const arrives = l => filled(l) || new Promise(done => { const end = ok => { clearTimeout(late); l.onload = l.onerror = null; done(ok); }, late = setTimeout(end, 15000, false); l.onload = () => end(true); l.onerror = () => end(false); });
function load(id) {
  if (loading.has(id)) return loading.get(id);
  let links = sheets(id);
  if (links.some(l => 'hnGone' in l.dataset)) { links.forEach(l => l.remove()); links = []; }          // hn-boot.js asked and it did not come: once more
  if (!links.length) { links = look.skins.trim().split(/\s+/).map(u => Object.assign(document.createElement('link'), { rel: 'stylesheet', href: u.replace('{}', id) })); links.forEach(l => { l.dataset.hnSkin = id; l.setAttribute('blocking', 'render'); }); }          // from a script in <head> the first paint waits for it; later the word has no effect
  const all = Promise.all(links.map(arrives)).then(r => { loading.delete(id); const ok = r.every(Boolean); if (!ok) drop(id); return ok; });
  loading.set(id, all); links.forEach(l => l.isConnected || document.head.append(l));
  return all;
}
function apply(theme = getTheme(), arrived = false) {
  const d = root().dataset, design = getDesign(), base = SKINS[design] || design, skin = SKINS[design] ? design : undefined;
  let changed = false;
  d.theme = theme;
  if (look.managed && skin && !(sheets(skin).length && sheets(skin).every(filled))) {          // chosen before this page was opened, or in another tab: the file first
    if (!d.design) { d.design = base; d.skin = skin; }          // nothing is painted yet: as hn-boot.js does it
    load(skin).then(ok => { if (!ok) broken.add(skin); apply(d.theme, true); });          // what was measured before the file came is measured again
  } else if (look.managed) {
    changed = arrived || d.design !== base || d.skin !== skin; d.design = base;
    if (skin) d.skin = skin; else delete d.skin;
    for (const id in SKINS) if (id !== skin) drop(id);
  }
  paintButtons();
  if (changed) window.dispatchEvent(new Event('hn:design'));
  window.dispatchEvent(new Event('hn:theme'));
}
function wire() {
  if (look.wired) return;
  look.wired = true;
  document.addEventListener('click', e => { if (e.target.closest?.('[data-hn-theme-toggle]')) toggleTheme(); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', paintButtons, { once: true });
  matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (!THEMES.includes(read(look.themeKey))) apply(); });
  // another tab of the same product; key null: everything was cleared
  window.addEventListener('storage', e => { if (e.key === null || e.key === look.themeKey) apply(); else if (look.managed && e.key === look.designKey) apply(root().dataset.theme); });
  window.addEventListener('pageshow', e => { if (e.persisted) apply(); });          // Back brings a page as it was left: the choice may be newer
}
/** Call once, as early as possible (in <head>: no flash of the wrong mode).
 *  prefix: storage key prefix, use one per product when products share an origin · themeKey/designKey: exact keys of an existing product
 *  designs: layouts this product offers (subset of DESIGNS and, with skins, of SKINS) · design: the one for a browser without a choice · labels: {dark, light} of the toggle
 *  skins: where the looks' files are, {} stands for the name: '/static/hn/dist/skins/{}.css'. More than one address, divided by spaces, adds the product's own rules for a look */
export function initLook({ prefix, themeKey, designKey, designs, design, labels, skins } = {}) {
  if (prefix) { look.themeKey = `${prefix}.theme`; look.designKey = `${prefix}.design`; }
  if (themeKey) look.themeKey = themeKey;
  if (designKey) look.designKey = designKey;
  if (skins) { look.skins = skins; look.designs = [...DESIGNS, ...Object.keys(SKINS)]; }
  if (designs) { const ok = designs.filter(d => DESIGNS.includes(d) || (look.skins && Object.hasOwn(SKINS, d))); if (ok.length) look.designs = ok; }
  if (design) look.design = design;
  if (labels) look.labels = labels;
  look.managed = true;
  wire(); apply();
}
/** 'light' | 'dark' | 'system' (forgets the choice and follows the OS again). store: false = until the next load only */
export function setTheme(v, { store = true } = {}) {
  if (v === 'system') { if (store) forget(look.themeKey); return apply(osDark() ? 'dark' : 'light'); }
  if (!THEMES.includes(v)) return;
  if (store) write(look.themeKey, v);
  apply(v);
}
export const toggleTheme = () => setTheme(root().dataset.theme === 'dark' ? 'light' : 'dark');
/** The two layouts change at once. A look with a file of its own changes when the file is here, in one step; of several quick choices the last one counts.
 *  Resolves to false when the file could not be read: the page and the stored choice stay as they were. */
export async function setDesign(v) {
  if (!look.managed || !look.designs.includes(v)) return true;
  wanted = v;
  if (SKINS[v] && !await load(v)) return wanted !== v;
  if (wanted !== v) { if (root().dataset.skin !== v) drop(v); return true; }
  const same = v === getDesign() && read(look.designKey) === v;
  broken.delete(v);
  if (same) return true;
  write(look.designKey, v);
  apply(root().dataset.theme);
  return true;
}
/** The HADS 1.0.0 API. A page that only uses this keeps the Classic look: no data-design is ever set. */
export const HNTheme = {
  current: () => (root().dataset.theme === 'dark' ? 'dark' : 'light'),
  set: (theme, store) => setTheme(theme, { store: store !== false }),
  toggle: toggleTheme,
  init(o = {}) { if (o.key) look.themeKey = o.key; if (o.labels) look.labels = o.labels; wire(); apply(); },
};
