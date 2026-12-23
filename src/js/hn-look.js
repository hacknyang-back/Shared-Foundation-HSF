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
const memory = new Map();          // private mode, blocked or full storage: the choice still works for this page
const read = k => { if (memory.has(k)) return memory.get(k); try { return localStorage.getItem(k); } catch { return null; } };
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
  return [known, SKINS[known], look.design, SKINS[look.design], ...look.designs].find(ok) || SKINS[look.designs[0]] || 'classic';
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
// Every link writes down how it ended (hnGot: load or error), here and in hn-boot.js. What `sheet` holds after a failure is different for a 404, a closed
// connection and another origin, and a file without rules is a good answer of a product that has nothing to add to a look
const noted = l => { l.onload = l.onerror = e => { l.dataset.hnGot = e.type; }; return l; };
const here = id => { const all = sheets(id); return all.length > 0 && all.every(l => l.dataset.hnGot === 'load'); };
// five seconds, in two steps: a page that was busy all that time hears first that the file is there
const arrives = l => (l.dataset.hnGot ? l.dataset.hnGot === 'load' : new Promise(done => { const late = setTimeout(() => setTimeout(done, 300, false), 4700); for (const t of ['load', 'error']) l.addEventListener(t, () => { clearTimeout(late); done(t === 'load'); }, { once: true }); }));
function load(id) {
  if (loading.has(id)) return loading.get(id);
  let links = sheets(id);
  if (links.some(l => l.dataset.hnGot === 'error')) { links.forEach(l => l.remove()); links = []; }          // hn-boot.js asked and it did not come: once more
  if (!links.length) { links = look.skins.trim().split(/\s+/).map(u => noted(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: u.replace('{}', id) }))); links.forEach(l => { l.dataset.hnSkin = id; l.setAttribute('blocking', 'render'); }); }          // from a script in <head> the first paint waits for it; later the word has no effect
  const all = Promise.all(links.map(arrives)).then(r => { loading.delete(id); const ok = r.every(Boolean); if (!ok) drop(id); return ok; });
  loading.set(id, all); links.forEach(l => l.isConnected || document.head.append(l));
  return all;
}
/** Puts a layout or a look on <html> and says whether that changed anything. null: what came is not this look, e.g. a server that answers every address
 *  with its start page; then nothing is changed. */
function wear(design) {
  const d = root().dataset, own = v => Object.hasOwn(SKINS, v), skin = own(design) ? design : undefined, base = SKINS[design] || design, was = d.design, had = d.skin;
  d.design = base; if (skin) d.skin = skin; else if (own(had)) delete d.skin;          // a data-skin of the product's own is left alone
  if (skin && getComputedStyle(root()).getPropertyValue('--hn-skin').trim() !== skin) {
    if (was) d.design = was; else delete d.design;
    if (had) d.skin = had; else delete d.skin;
    return null;
  }
  for (const id in SKINS) if (id !== skin) drop(id);
  return was !== base || (own(had) ? had : undefined) !== skin;
}
function tell(changed) {
  paintButtons();
  if (changed) window.dispatchEvent(new Event('hn:design'));
  window.dispatchEvent(new Event('hn:theme'));
}
function apply(theme = getTheme(), arrived = false) {
  const d = root().dataset, design = getDesign(); let changed = false;
  d.theme = theme;
  if (look.managed && SKINS[design] && !here(design)) {          // chosen before this page was opened, or in another tab: the file first
    if (!d.design) { d.design = SKINS[design]; d.skin = design; }          // nothing is painted yet: as hn-boot.js does it
    load(design).then(ok => { if (!ok) broken.add(design); apply(d.theme, true); });          // what was measured before the file came is measured again
  } else if (look.managed) {
    changed = wear(design);
    if (changed === null) { broken.add(design); if (d.skin === design) delete d.skin; drop(design); return apply(theme, true); }
  }
  tell(changed || arrived);
}
function wire() {
  if (look.wired) return;
  look.wired = true;
  document.addEventListener('click', e => { if (e.target.closest?.('[data-hn-theme-toggle]')) toggleTheme(); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', paintButtons, { once: true });
  matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (!THEMES.includes(read(look.themeKey))) apply(); });
  // another tab of the same product; key null: everything was cleared
  window.addEventListener('storage', e => { if (e.key !== null && e.key !== look.themeKey && e.key !== look.designKey) return; if (e.key === null) memory.clear(); else memory.delete(e.key); if (e.key !== look.themeKey) { wanted = null; broken.clear(); } if (e.key !== look.designKey) apply(); else if (look.managed) apply(root().dataset.theme); });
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
  if (wanted !== v) { if (getDesign() !== v) drop(v); return true; }
  if (v === getDesign() && read(look.designKey) === v) return true;
  const changed = wear(v);
  if (changed === null) { if (root().dataset.skin !== v) drop(v); return false; }
  broken.delete(v); write(look.designKey, v); tell(changed);
  return true;
}
/** The HADS 1.0.0 API. A page that only uses this keeps the Classic look: no data-design is ever set. */
export const HNTheme = {
  current: () => (root().dataset.theme === 'dark' ? 'dark' : 'light'),
  set: (theme, store) => setTheme(theme, { store: store !== false }),
  toggle: toggleTheme,
  init(o = {}) { if (o.key) look.themeKey = o.key; if (o.labels) look.labels = o.labels; wire(); apply(); },
};
