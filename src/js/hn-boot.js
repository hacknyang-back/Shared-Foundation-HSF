// First script in <head>: puts the stored layout and brightness on <html> before the first paint, and nothing else. The foundation itself
// (or the bundle of a framework that contains it) can then load without blocking the page and without a flash of the wrong mode.
//   <script src="hn-boot.js" data-hn-prefix="product"></script>      the same data- attributes as data-hn-auto, and the same answers (tests compare them)
(() => {
  const d = document.currentScript.dataset, set = document.documentElement.dataset, p = d.hnPrefix || 'hn', has = (a, v) => a.includes(v);
  const read = k => { try { return localStorage.getItem(k); } catch { return null; } };
  const known = ['ember', 'classic'], some = (d.hnDesigns || '').split(/[\s,]+/).filter(x => has(known, x)), offered = some.length ? some : known;
  const design = read(d.hnDesignKey || `${p}.design`), theme = read(d.hnThemeKey || `${p}.theme`), first = d.hnDesign || 'ember';
  const now = design === 'orbit' ? 'classic' : design;
  set.design = has(offered, now) ? now : has(offered, first) ? first : offered[0];
  set.theme = has(['light', 'dark'], theme) ? theme : matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
})();
