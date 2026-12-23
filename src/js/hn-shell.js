// The frame around every page. The product describes its brand, menu, target and actions (docs/ADAPTER.md); this file knows none of them.
// One DOM serves Ember and Classic: switching is CSS, so <main> and everything in it is never rebuilt or moved.
//   Classic  labelled sidebar, path in the top bar            Ember  capsule icon rail with fly-outs, sub-menu pills in the top bar
// Origin: LAC v1.2.1 js/shell.js (which rebuilds the frame per design).
import { h, icon, hasIcon, unsafe } from './hn-dom.js';
import { L } from './hn-labels.js';
import { scope } from './hn-runtime.js';
import { getDesign, getDesigns, getLayout, setDesign, getThemeChoice, setTheme, HNTheme } from './hn-look.js';

const keep = (where, k, v) => { try { const store = window[where]; if (v === undefined) return JSON.parse(store.getItem(k)); store.setItem(k, JSON.stringify(v)); } catch { /* blocked or broken: no memory */ } return null; };
/** What a part was drawn from, to see whether it changed (also when the product changed its own object). */
const text = v => { try { return JSON.stringify(v, (k, x) => (typeof x === 'function' ? String(x) : x)); } catch { return Symbol('always new'); } };
const apple = () => /Mac|iP(hone|ad|od)/.test(navigator.platform || '');
const frames = new WeakMap();          // place → the shell on it, so building a second one there ends the first
/** Replaces what is in a box; the keyboard stays on the button it was on. */
function refill(box, ...kids) {
  const all = () => [...box.querySelectorAll('a[href], button')], at = all().indexOf(document.activeElement);
  box.replaceChildren(...kids);
  if (at >= 0) all()[at]?.focus();
}

/** Problems of an adapter as a list of sentences ([] = fine). Run it in the product's tests. */
export function validateAdapter(cfg) {
  const bad = [], ids = new Set(), one = (it, where) => {
    if (!it.id || !it.label) bad.push(`${where}: id and label are required`);
    if (ids.has(it.id)) bad.push(`${where}: id "${it.id}" is used twice`); ids.add(it.id);
    if (!it.href && !it.disabled) bad.push(`${where} "${it.id}": href is missing`);
    if (unsafe(it.href)) bad.push(`${where} "${it.id}": href scheme is not allowed`);
    if (typeof it.icon === 'string' && !hasIcon(it.icon)) bad.push(`${where} "${it.id}": icon "${it.icon}" is not registered`);
  };
  if (!cfg?.brand?.name) bad.push('brand.name is required (the official product name)');
  if (cfg?.brand?.mascot && (!cfg.brand.mascot.src || typeof cfg.brand.mascot.alt !== 'string')) bad.push("brand.mascot needs src and alt ('' when the name beside it says enough)");
  if (!Array.isArray(cfg?.nav) || !cfg.nav.length) bad.push('nav needs at least one entry');
  (cfg?.nav || []).forEach((sec, i) => {
    if (!sec.icon) bad.push(`nav[${i}] "${sec.id}": icon is required (the Ember rail shows only the icon)`);
    else if (typeof sec.icon === 'string' && !hasIcon(sec.icon)) bad.push(`nav[${i}] "${sec.id}": icon "${sec.icon}" is not registered`);
    if (sec.items) { if (!sec.id || !sec.label) bad.push(`nav[${i}]: id and label are required`); sec.items.forEach(it => one(it, `nav[${i}]`)); } else one(sec, `nav[${i}]`);
  });
  return bad;
}

/** createShell(mount, adapter) → { el, main, update, sync, setActive, setNav, setBadge, setTarget, setStatus, setUser, setImmersive, destroy } */
export function createShell(mount, adapter) {
  if (!(mount instanceof Element)) throw new TypeError('createShell: the first argument must be an element of the page');
  frames.get(mount)?.destroy();
  // reads go to the product's own object (it may set onRoute later, and its functions keep their `this`); what update() and set…() change is kept here, not written into it
  const over = new Map(), put = (k, v) => over.set(k, v), cfg = new Proxy({}, { get(_, k) { const v = over.has(k) ? over.get(k) : adapter[k]; return typeof v === 'function' ? v.bind(adapter) : v; } });
  const s = scope(), prefix = cfg.storagePrefix || 'hn';
  const phone = matchMedia('(max-width: 860px)');
  let sections = [], active = null, badges = new Map(), pillsOf = null, aim = 0, drawn = {}, told = '';

  // ── fixed parts
  function makeBrand() {
    drawn.brand = text(cfg.brand);
    const b = cfg.brand, href = unsafe(b.href) ? null : b.href;
    const mascot = b.mascot ? h('img.hn-mascot', { class: b.mascot.fit === 'contain' ? 'contain' : '', src: b.mascot.src, alt: b.mascot.alt, width: 36, height: 36, draggable: 'false' }) : h('span.hn-mascot.placeholder', { 'aria-hidden': 'true' });
    return h(href ? 'a.hn-brand' : 'div.hn-brand', { href, title: [b.family, b.name].filter(Boolean).join(' ') }, mascot, h('span.hn-wordmark', b.family ? h('span', b.family) : null, h('b', b.name)));
  }
  const makeSearch = () => cfg.search ? h('button.hn-search', { type: 'button', onclick: () => cfg.search.onOpen() }, icon('search', 'sm'), h('span', cfg.search.label || L('search')), cfg.search.shortcut ? h('span.hn-kbd', `${apple() ? '⌘' : 'Ctrl '}${cfg.search.shortcut.toUpperCase()}`) : null) : document.createComment('search');
  const makeActions = () => (cfg.actions || []).map(a => a instanceof Node ? a : h('button.hn-btn', { type: 'button', class: [a.primary && 'primary', !a.icon && 'txt'].filter(Boolean).join(' '), title: a.label, onclick: a.run }, a.icon ? icon(a.icon, 'sm') : null, h('span.lbl', a.label)));
  const navEl = h('nav.hn-nav'), pills = h('nav.hn-pills'), crumb = h('div.hn-crumb');
  const card = h('div'), chip = h('div.hn-at'), foot = h('div.hn-side-foot'), status = h('footer.hn-statusbar'), tools = h('div.hn-tools');
  const menuBtn = h('button.hn-btn.ghost.icon.hn-menu-btn', { type: 'button', onclick: toggleMenu }, icon('menu'));
  const main = cfg.main || h('main'), given = { id: main.id, parent: main.parentNode, next: main.nextSibling, tabindex: main.getAttribute('tabindex') };
  main.classList.add('hn-main'); if (!main.id) main.id = 'hn-main'; main.tabIndex = -1;
  let brand = makeBrand(), finds = [makeSearch(), makeSearch()];
  const side = h('aside.hn-side', { id: `${main.id}-menu` }, brand, card, finds[0], navEl, foot);
  const actions = h('div.hn-actions', makeActions());
  const frame = h('div.hn-frame', h('header.hn-topbar', menuBtn, chip, crumb, pills, h('span.spacer'), finds[1], actions, tools), main, status);
  const skip = h('a.hn-skip', { href: `#${main.id}`, onclick: e => { e.preventDefault(); main.focus(); } });
  const el = h('div.hn-shell.hn', { 'data-hn-shell': '' }, skip, side, frame, h('div.hn-backdrop', { onclick: () => drawer(false) }));
  menuBtn.setAttribute('aria-controls', side.id);
  /** The words of the frame itself, in the language the page has now. */
  function words() {
    const name = (n, text, tip = true) => { n.setAttribute('aria-label', text); if (tip) n.title = text; };
    skip.textContent = L('skip'); name(navEl, L('menu'), false); name(side, L('menu'), false); name(menuBtn, L('openMenu')); name(lookBtn, L('look')); paintTheme();
  }

  // ── menu
  const visible = it => it.permission === undefined || !cfg.can || cfg.can(it.permission, it);
  const label = (it, cls = 'lbl') => h(`span.${cls}`, it.label);
  const count = id => h('span.hn-count', { 'data-count': id }, badges.get(id) ?? '');
  /** What the rail icon of a section says for its pages: the sum, at most two digits; a dot when a badge is not a number. */
  function railCount(sec) {
    const v = sec.items.map(i => badges.get(i.id)).filter(Boolean), sum = v.reduce((n, x) => n + Number(x), 0);
    return !v.length ? '' : Number.isNaN(sum) ? '•' : sum > 99 ? '99+' : String(sum);
  }
  function link(it, withIcon = true) {
    const off = it.disabled || unsafe(it.href);
    return h('a', { href: off ? null : it.href, 'data-id': it.id, 'aria-disabled': off ? 'true' : null, title: typeof it.disabled === 'string' ? `${it.label} — ${it.disabled}` : it.label },
      withIcon ? icon(it.icon || 'list') : null, label(it), count(it.id));
  }
  function setNav(nav) {
    put('nav', nav); drawn.nav = text(nav);
    const focused = navEl.contains(document.activeElement) ? document.activeElement.dataset : null;
    sections = nav.map(x => x.items ? { ...x, items: x.items.filter(visible) } : { id: `s-${x.id}`, label: x.label, icon: x.icon, single: true, items: visible(x) ? [x] : [] }).filter(x => x.items.length);
    navEl.replaceChildren(...sections.map(sec => {
      const rail = h('a.hn-rail', { href: sec.items.find(i => !i.disabled && !unsafe(i.href))?.href, 'data-rail': sec.id }, icon(sec.icon || 'list'), label(sec, 'hn-sr'), h('span.hn-count', railCount(sec)));
      return h('div.hn-nsec', { 'data-sec': sec.id, class: sec.single ? 'single' : '' }, sec.single ? null : h('div.hn-nav-label', sec.label), rail,
        h('div.hn-nsec-l', { role: 'group', 'aria-label': sec.label }, h('div.hn-nsec-t', sec.label), sec.items.map(it => link(it))));
    }));
    pillsOf = null; paintActive();
    if (focused) (focused.id ? navEl.querySelector(`a[data-id="${CSS.escape(focused.id)}"]`) : focused.rail ? navEl.querySelector(`a[data-rail="${CSS.escape(focused.rail)}"]`) : null)?.focus();
  }
  function paintActive() {
    const sec = sections.find(x => x.items.some(i => i.id === active)), item = sec?.items.find(i => i.id === active);
    const mark = box => box.querySelectorAll('a[data-id]').forEach(a => { if (a.dataset.id === active) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    navEl.querySelectorAll('.hn-nsec').forEach(n => { const on = n.dataset.sec === sec?.id; n.classList.toggle('current', on); const r = n.querySelector('.hn-rail'); if (on) r.setAttribute('aria-current', 'true'); else r.removeAttribute('aria-current'); });
    if (pillsOf !== (sec?.id ?? '')) {            // the pills are rebuilt only when the section changes
      pillsOf = sec?.id ?? '';
      const on = pills.contains(document.activeElement) && document.activeElement.dataset.id;
      pills.replaceChildren(...(sec && sec.items.length > 1 ? sec.items.map(i => link(i, false)) : []));
      pills.hidden = !pills.children.length;
      if (on) pills.querySelector(`a[data-id="${CSS.escape(on)}"]`)?.focus();
    }
    pills.setAttribute('aria-label', L('pages', { s: sec?.label || '' }));
    mark(navEl); mark(pills);
    crumb.replaceChildren(...(item ? [...(sec.single ? [] : [h('span.sec', `${sec.label} /`)]), h('b', item.label)] : []));
    if (sec) { const last = keep('sessionStorage', `${prefix}.nav.last`) || {}; if (last[sec.id] !== active) keep('sessionStorage', `${prefix}.nav.last`, { ...last, [sec.id]: active }); }
    cancelAnimationFrame(aim); aim = requestAnimationFrame(reveal);
  }
  /** Keeps the open page visible in a long menu, without scrolling the page. Measured right before painting: measuring earlier would lay the page out twice. */
  function reveal() {
    const on = pills.querySelector('[aria-current]'); if (on && pills.clientWidth) pills.scrollLeft = Math.max(0, on.offsetLeft - pills.offsetLeft - 40);
    const row = navEl.querySelector('.hn-nsec.current a[data-id][aria-current]');
    if (row?.offsetParent && getComputedStyle(row.parentNode).position !== 'fixed') { const r = row.getBoundingClientRect(), n = navEl.getBoundingClientRect(); if (r.top < n.top || r.bottom > n.bottom) navEl.scrollTop += r.top - n.top - n.height / 2; }
  }
  function setActive(id) { active = id ?? null; paintActive(); }
  function setBadge(id, value) {
    if (value === undefined || value === null || value === 0) badges.delete(id); else badges.set(id, String(value));
    el.querySelectorAll(`[data-count="${CSS.escape(id)}"]`).forEach(c => { c.textContent = badges.get(id) ?? ''; });
    const sec = sections.find(x => x.items.some(i => i.id === id)); if (sec) navEl.querySelector(`[data-rail="${CSS.escape(sec.id)}"] .hn-count`).textContent = railCount(sec);
  }
  // the rail icon opens the page of its section that was used last
  s.on(navEl, 'click', e => {
    const rail = e.target.closest('.hn-rail');
    if (rail) { const sec = sections.find(x => x.id === rail.dataset.rail), it = sec?.items.find(i => i.id === (keep('sessionStorage', `${prefix}.nav.last`) || {})[sec.id] && !i.disabled); if (it && !unsafe(it.href)) rail.setAttribute('href', it.href); }
    if (e.target.closest('a[href]')) { fly(null); drawer(false); }
  });
  // a product with its own router gets the plain clicks on the frame's links; a new tab, a download or another origin stays with the browser
  s.on(el, 'click', e => {
    const a = e.target.closest('.hn-nav a[href], .hn-pills a[href], a.hn-brand');
    if (!cfg.navigate || !a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || a.origin !== location.origin) return;
    const from = location.href;
    e.preventDefault(); cfg.navigate(a.getAttribute('href')); if (cfg.routing) { told = `${from} ${location.href}`; sync(); }
  });

  // ── Ember fly-outs: pointer or keyboard, Escape closes, never outside the window
  let open = null, closing = 0;
  const railMode = () => getLayout() === 'ember' && !phone.matches;
  function fly(sec) {
    clearTimeout(closing);
    if (open === sec) return;
    open?.classList.remove('open'); open = sec;
    if (!sec) return;
    const list = sec.querySelector('.hn-nsec-l'), r = sec.getBoundingClientRect(), hgt = list.offsetHeight;
    sec.classList.toggle('long', list.scrollHeight > innerHeight - 16);
    list.style.setProperty('--y', `${Math.round(Math.max(8, Math.min(r.top + r.height / 2 - hgt / 2, innerHeight - hgt - 8)))}px`);
    sec.classList.add('open');
  }
  s.on(navEl, 'pointerover', e => { if (e.pointerType !== 'touch' && railMode()) { const n = e.target.closest('.hn-nsec'); if (n) fly(n); } });
  s.on(navEl, 'pointerout', e => { if (open && !open.contains(e.relatedTarget)) { clearTimeout(closing); closing = setTimeout(() => { if (!open?.querySelector(':focus-visible')) fly(null); }, open.classList.contains('long') ? 400 : 140); } });
  s.on(navEl, 'focusin', e => { if (railMode() && e.target.matches(':focus-visible')) fly(e.target.closest('.hn-nsec')); });
  s.on(navEl, 'focusout', e => { if (!navEl.contains(e.relatedTarget)) fly(null); });
  s.on(navEl, 'scroll', () => fly(null));
  s.add(() => { clearTimeout(closing); cancelAnimationFrame(aim); });
  // arrow keys: between icons on the rail, between pages elsewhere; → enters the fly-out, ← returns to its icon
  s.on(navEl, 'keydown', e => {
    const a = e.target.closest('a'); if (!a) return;
    const sec = a.closest('.hn-nsec'), step = { ArrowDown: 1, ArrowUp: -1 }[e.key], rail = a.classList.contains('hn-rail');
    let to = null;
    if (step) { const all = [...(railMode() ? (rail ? navEl.querySelectorAll('.hn-rail') : sec.querySelectorAll('.hn-nsec-l a')) : navEl.querySelectorAll('.hn-nsec-l a'))]; to = all[(all.indexOf(a) + step + all.length) % all.length]; }
    else if (railMode() && e.key === 'ArrowRight' && rail) to = sec.querySelector('.hn-nsec-l a');
    else if (railMode() && e.key === 'ArrowLeft' && !rail) to = sec.querySelector('.hn-rail');
    if (to) { e.preventDefault(); if (railMode() && rail && e.key === 'ArrowRight') fly(sec); to.focus(); }
  });

  // ── drawer (phone) and folded menu (Classic)
  function drawer(on) {
    if (el.classList.contains('nav-open') === on) return;
    el.classList.toggle('nav-open', on); menuBtn.setAttribute('aria-expanded', String(on)); frame.inert = on;
    if (on) (navEl.querySelector('.hn-nsec-l a[aria-current]') || navEl.querySelector('.hn-nsec-l a'))?.focus();
    else if (side.contains(document.activeElement)) menuBtn.focus();
  }
  function toggleMenu() {
    if (phone.matches) return drawer(!el.classList.contains('nav-open'));
    const folded = el.classList.toggle('folded'); keep('localStorage', `${prefix}.nav`, folded ? 'rail' : 'full'); menuBtn.setAttribute('aria-expanded', String(!folded));
  }
  el.classList.toggle('folded', keep('localStorage', `${prefix}.nav`) === 'rail');
  const expanded = () => menuBtn.setAttribute('aria-expanded', String(phone.matches ? el.classList.contains('nav-open') : !el.classList.contains('folded')));
  s.on(phone, 'change', () => { drawer(false); fly(null); expanded(); });
  s.on(window, 'hn:design', () => { fly(null); paintActive(); });

  // ── look picker: the four modes
  let pop = null;
  const lookBtn = h('button.hn-btn.ghost.icon', { type: 'button', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', onclick: () => (pop ? closeLook(true) : openLook()) }, icon('look'));
  const themeBtn = h('button.hn-btn.ghost.icon', { type: 'button', onclick: () => HNTheme.toggle() });
  const paintTheme = () => { const dark = HNTheme.current() === 'dark', tip = L(dark ? 'toLight' : 'toDark'); themeBtn.title = tip; themeBtn.setAttribute('aria-label', tip); themeBtn.replaceChildren(icon(dark ? 'sun' : 'moon')); pop?.paint(); };
  function closeLook(focus) { if (!pop) return; pop.el.remove(); pop.s.destroy(); pop = null; lookBtn.setAttribute('aria-expanded', 'false'); if (focus) lookBtn.focus(); }
  function openLook() {
    const ps = scope(), press = (n, on) => n.setAttribute('aria-pressed', String(on)), note = h('p.hn-pop-n', { role: 'status' });
    const choose = async d => { note.textContent = ''; if (await setDesign(d) === false) note.textContent = L('lookFailed'); };
    const designs = getDesigns().map(d => h('button.hn-look', { type: 'button', 'data-look': d, onclick: () => choose(d) }, h(`span.hn-thumb.${d}`, { 'aria-hidden': 'true' }, h('i'), h('i'), h('i')), h('span', h('b', L(d)), h('small', L(`${d}Note`)))));
    const system = !!cfg.lookPicker?.system, themes = ['light', 'dark', ...(system ? ['system'] : [])].map(t => h('button', { type: 'button', 'data-look': t, onclick: () => setTheme(t) }, L(t)));
    const box = h('div.hn-pop', { role: 'dialog', 'aria-label': L('look') }, h('div.hn-pop-h', h('b', L('look')), h('button.hn-btn.ghost.icon.sm', { type: 'button', 'aria-label': L('close'), onclick: () => closeLook(true) }, icon('close', 'sm'))),
      designs.length > 1 ? [designs, note] : null, h('div.hn-pop-r', h('span', L('brightness')), h('div.hn-seg', themes)));
    pop = { el: box, s: ps, paint() { designs.forEach(n => press(n, n.dataset.look === getDesign())); themes.forEach(n => press(n, n.dataset.look === (system ? getThemeChoice() : HNTheme.current()))); } };
    const r = lookBtn.getBoundingClientRect(); box.style.right = `${Math.max(8, innerWidth - r.right)}px`; box.style.top = `${r.bottom + 8}px`; box.style.maxHeight = `calc(100dvh - ${Math.round(r.bottom) + 16}px)`;
    ps.on(document, 'pointerdown', e => { if (!box.contains(e.target) && !lookBtn.contains(e.target)) closeLook(false); });
    pop.paint(); el.append(box); lookBtn.setAttribute('aria-expanded', 'true');
    box.querySelector('[aria-pressed="true"]')?.focus({ preventScroll: true });
  }
  s.on(window, 'hn:theme', paintTheme); s.add(() => closeLook(false));
  tools.append(...(cfg.lookPicker === false ? [] : [themeBtn, lookBtn])); words();

  // ── keys: only what the shell itself opened, and the search shortcut the product asked for. Never inside data-hn-keys="own" (terminals, editors)
  s.on(document, 'keydown', e => {
    const own = e.target.closest?.('[data-hn-keys="own"]'), key = cfg.search?.shortcut?.toLowerCase();
    if (!e.key || e.isComposing) return;          // the browser's autofill sends keydown without a key; an input method uses Escape itself
    if (e.key === 'Escape') { if (pop) { e.stopPropagation(); closeLook(true); } else if (el.classList.contains('nav-open')) drawer(false); else if (open && !own) { if (open.contains(document.activeElement)) open.querySelector('.hn-rail')?.focus(); fly(null); } return; }
    // with the Korean keyboard on, e.key of the K key is a Korean letter: the place of the key counts too
    if (key && !own && !e.defaultPrevented && (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key.toLowerCase() === key || (/[^\0-\x7f]/.test(e.key) && e.code === `Key${key.toUpperCase()}`))) { e.preventDefault(); cfg.search.onOpen(); }
  });

  // ── parts the product updates
  /** What this screen reads and changes: { name, note, state, icon, onOpen } or null. Always visible in the top bar. */
  function setTarget(t) {
    put('target', t);
    const alarm = t?.state === 'warn' || t?.state === 'crit', tip = t ? L('target', { n: t.name }) + (alarm ? ` · ${L(t.state)}` : '') : '';
    const make = (tag, ...kids) => h(`${t.onOpen ? 'button' : 'div'}.${tag}`, { type: t.onOpen ? 'button' : null, title: tip, 'aria-label': t.onOpen ? tip : null, 'data-state': t.state, onclick: t.onOpen }, ...kids);
    refill(card, ...(t ? [make('hn-server-card', h('span.ic', icon(t.icon || 'server', 'sm')), h('span', h('b', t.name), t.note ? h('small', t.note) : null))] : []));
    refill(chip, ...(t ? [make('hn-target', h('b', t.name), t.note ? h('span', t.note) : null, alarm ? [icon('alert', 'sm'), t.onOpen ? null : h('i.hn-sr', L(t.state))] : null)] : []));
  }
  /** { name, onLogout } or an element of the product (its own account menu), which is left alone while it is the same one */
  function setUser(u) {
    put('user', u); foot.hidden = !u;
    if (u instanceof Node) { if (foot.firstChild !== u) foot.replaceChildren(u); return; }
    refill(foot, ...(u ? [h('span.hn-avatar', { 'aria-hidden': 'true' }, [...(u.name || '?')][0].toUpperCase()), h('span.who', { title: u.name }, u.name), u.onLogout ? h('button.hn-btn.ghost.icon.sm', { type: 'button', title: L('logout'), 'aria-label': L('logout'), onclick: u.onLogout }, icon('logout', 'sm')) : null].filter(Boolean) : []));
  }
  function setStatus(...nodes) { const list = nodes.flat().filter(n => n !== null && n !== undefined); status.replaceChildren(...list); status.hidden = !list.length; el.classList.toggle('no-status', !list.length); }
  function setImmersive(on) { drawer(false); fly(null); closeLook(false); el.dataset.immersive = String(!!on); }

  // ── which page: hash, path or told by the product
  function sync() {
    const here = cfg.routing === 'path' ? location.pathname : location.hash.split('?')[0], all = sections.flatMap(x => x.items).filter(i => i.href && !i.disabled);
    const path = i => (cfg.routing === 'path' ? new URL(i.href, location.href).pathname : i.href.split('?')[0]);
    const hit = all.filter(i => here === path(i) || here.startsWith(`${path(i).replace(/\/$/, '')}/`)).sort((x, y) => path(y).length - path(x).length)[0];
    if (hit || cfg.routing === 'hash') setActive(hit?.id);
    cfg.onRoute?.(hit || null);
  }

  /** New parts of the adapter (changed words, menu, target …) without building the frame again: <main>, badges, the open page and the
   *  keyboard position stay. Call it without arguments after <html lang> changed. main, routing, storagePrefix and lookPicker are read once. */
  function update(changes = {}) {
    const has = k => k in changes, on = document.activeElement; for (const k in changes) put(k, changes[k]);
    if (lookBtn.title !== L('look')) closeLook(!!pop?.el.contains(on)); words();
    if (has('brand') && drawn.brand !== text(cfg.brand)) { const b = makeBrand(); brand.replaceWith(b); if (on === brand) b.focus(); brand = b; }
    finds = finds.map(f => { const n = makeSearch(); if (f === document.activeElement) queueMicrotask(() => n.focus?.()); f.replaceWith(n); return n; });
    if (has('actions')) refill(actions, ...makeActions());
    if (has('status')) setStatus(cfg.status);
    if (has('active')) active = cfg.active ?? null;
    setTarget(cfg.target); setUser(cfg.user);
    if (has('can') || (has('nav') && drawn.nav !== text(cfg.nav))) setNav(cfg.nav || []); else paintActive();
  }

  for (const p of validateAdapter(cfg)) console.warn(`[hn-shell] ${p}`);
  active = cfg.active ?? null;
  setTarget(cfg.target); setUser(cfg.user); setStatus(cfg.status); setNav(cfg.nav || []);
  mount.replaceChildren(el); expanded();
  const shell = { el, main, update, sync, setActive, setNav, setBadge, setTarget, setStatus, setUser, setImmersive,
    destroy() {        // a <main> that the product brought goes back where it was, as it was
      if (s.destroyed) return;
      s.destroy(); el.remove(); main.classList.remove('hn-main'); if (frames.get(mount) === shell) frames.delete(mount);
      if (cfg.main) { if (!main.className) main.removeAttribute('class'); if (!given.id) main.removeAttribute('id'); if (given.tabindex === null) main.removeAttribute('tabindex'); given.parent?.insertBefore(main, given.next?.parentNode === given.parent ? given.next : null); }
    } };
  frames.set(mount, shell);
  if (cfg.routing === 'hash') s.on(window, 'hashchange', e => { if (told !== `${e.oldURL} ${e.newURL}`) sync(); told = ''; });      // a click that navigate() took was told already
  if (cfg.routing === 'path' && cfg.navigate) s.on(window, 'popstate', sync);
  if (cfg.routing === 'hash' || cfg.routing === 'path') queueMicrotask(() => { if (!s.destroyed) sync(); });     // after the caller has the shell in hand
  return shell;
}
