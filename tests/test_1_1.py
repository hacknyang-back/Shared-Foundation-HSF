"""What 1.1.0 corrected and added. Run against the files of 1.0.0, 65 of the 92 fail there; the others guard widths, languages and
behaviour that 1.0.0 already had right (docs/VERIFICATION.md)."""
import pytest
from conftest import ROOT, stored
from test_browser import HIDE, NAV, harness

LONG = "[{id:'s',label:'s',icon:'home',items:Array.from({length:24},(_,i)=>({id:'p'+i,label:'화면 '+i,href:'#/p'+i}))},{id:'z',label:'z',icon:'box',href:'#/z'}]"
COUNT = """const add = EventTarget.prototype.addEventListener, rm = EventTarget.prototype.removeEventListener; window.live = 0; const g = t => t === window || t === document || t instanceof MediaQueryList;
  EventTarget.prototype.addEventListener = function (...a) { if (g(this)) live++; return add.apply(this, a); }; EventTarget.prototype.removeEventListener = function (...a) { if (g(this)) live--; return rm.apply(this, a); };"""


def clock(page, url, lang=None):
    page.goto(url + "/tests/harness.html"); page.clock.install()
    if lang:
        page.evaluate("l => { document.documentElement.lang = l; }", lang)


def back(page, away):
    page.evaluate(HIDE, True); page.clock.run_for(away); page.evaluate(HIDE, False)


# ───────────────────────────── timers and the return to a tab
def test_returning_does_not_ask_again_while_the_answer_is_on_its_way(page, url):
    clock(page, url)
    page.evaluate("() => { window.n = 0; HN.every(1000, () => { n++; return new Promise(() => {}); }); }")
    page.clock.run_for(1100)
    for _ in range(5):
        back(page, 2000)
    assert page.evaluate("n") == 1
    back(page, 40000); assert page.evaluate("n") == 2                             # stuck for ever: asked again


def test_a_glance_at_another_tab_keeps_a_young_value(page, url):
    clock(page, url)
    page.evaluate("() => { window.n = 0; HN.every(15000, () => { n++; }); }")
    page.clock.run_for(15100); back(page, 300); assert page.evaluate("n") == 1
    page.clock.run_for(14700); assert page.evaluate("n") == 2                     # still read when it is due, not a full interval after the return
    page.clock.run_for(15000); assert page.evaluate("n") == 3


def test_due_timers_come_back_one_after_another(page, url):
    clock(page, url)
    page.evaluate("() => { window.t = []; window.stops = Array.from({ length: 12 }, (_, i) => HN.every(2000 + i * 500, () => { t.push([i, performance.now()]); })); }")
    page.clock.run_for(9000); page.evaluate(HIDE, True); page.clock.run_for(60000); page.evaluate("t.length = 0"); page.evaluate(HIDE, False)
    assert page.evaluate("t.length") == 1                                         # the first at once
    page.clock.run_for(1200)
    got = page.evaluate("t.filter(([i], k) => t.findIndex(x => x[0] === i) === k)")
    assert [i for i, _ in got] == list(range(12)) and min(b[1] - a[1] for a, b in zip(got, got[1:])) >= 90
    page.evaluate(HIDE, True); page.clock.run_for(60000); page.evaluate("t.length = 0"); page.evaluate(HIDE, False); page.clock.run_for(250); page.evaluate("stops.forEach(f => f()); t.length = 0")
    page.clock.run_for(5000); assert page.evaluate("t") == []                     # stopped while waiting for its turn


def test_own_onshow_runs_on_every_return_and_false_never(page, url):
    clock(page, url)
    page.evaluate("() => { window.a = window.b = 0; HN.every(60000, () => {}, { onShow: () => { a++; } }); HN.every(60000, () => { b++; }, { onShow: false }); }")
    for _ in range(3):
        back(page, 500)
    assert page.evaluate("[a, b]") == [3, 0]


def test_a_timer_made_in_a_background_tab_reads_when_it_is_first_shown(page, url):
    clock(page, url)
    page.evaluate(HIDE, True); page.evaluate("() => { window.n = 0; HN.every(5000, () => { n++; }); }"); page.clock.run_for(1000); assert page.evaluate("n") == 0
    page.evaluate(HIDE, False); assert page.evaluate("n") == 1


def test_an_error_neither_ends_the_timer_nor_disappears(page, url):
    said = []; page.on("console", lambda m: said.append((m.type, m.text)))
    clock(page, url)
    page.evaluate("() => { window.n = 0; HN.every(1000, () => { n++; if (n === 1) throw new Error('on return'); return n === 3 ? Promise.reject(new Error('refused')) : n === 4 ? Promise.reject(new DOMException('left', 'AbortError')) : undefined; }); }")
    page.evaluate(HIDE, True); page.clock.run_for(3000)
    page.evaluate("() => { try { Object.defineProperty(document, 'hidden', { value: false, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); } catch {} }")
    page.clock.run_for(5100); assert page.evaluate("n") == 6
    assert page.problems == ["script error: on return"]; page.problems.clear()
    assert [t for t in said if "every()" in t[1]] == [("warning", next(t for _, t in said if "refused" in t))]           # a page that was left is not an error


# ───────────────────────────── layout and brightness
def test_brightness_that_is_not_stored_survives_a_layout_change(page, url):
    harness(page, url)
    r = page.evaluate("""() => { const d = document.documentElement.dataset; HN.HNTheme.set('dark', false); const b = document.querySelector('.hn-tools button'), tip = b.title; HN.setDesign('classic'); const kept = d.theme; b.click(); return [tip, kept, d.theme]; }""")
    assert r == ["라이트 모드로 전환", "dark", "light"]


def test_the_system_can_be_followed_again(chromium, url):
    ctx = chromium.new_context(color_scheme="dark"); p = ctx.new_page(); p.goto(url + "/tests/harness.html")
    now = lambda: p.evaluate("[document.documentElement.dataset.theme, HN.getThemeChoice(), localStorage.getItem('t.theme')]")
    assert now() == ["dark", "system", None]
    p.evaluate("HN.setTheme('light')"); assert now() == ["light", "light", "light"]
    p.evaluate("HN.setTheme('system')"); assert now() == ["dark", "system", None]
    p.emulate_media(color_scheme="light"); p.wait_for_timeout(100); assert now()[0] == "light"
    p.evaluate("HN.setTheme('dark'); localStorage.clear(); window.dispatchEvent(new StorageEvent('storage', { key: null }))"); assert now() == ["light", "system", None]
    ctx.close()


def test_picker_can_offer_the_system(page, url):
    harness(page, url, "lookPicker: { system: true }"); looks = "() => [...document.querySelectorAll('.hn-pop .hn-seg [data-look]')].map(b => [b.dataset.look, b.getAttribute('aria-pressed')])"
    page.click("button[aria-haspopup=dialog]"); assert page.evaluate(looks) == [["light", "true"], ["dark", "false"], ["system", "false"]]
    page.click("[data-look=system]"); assert page.evaluate(looks) == [["light", "false"], ["dark", "false"], ["system", "true"]] and page.evaluate("localStorage.getItem('t.theme')") is None


def test_a_page_restored_by_back_reads_the_choice_again(page, url):
    page.goto(url + "/tests/harness.html")
    page.evaluate("() => { HN.setTheme('dark'); localStorage.setItem('t.theme', 'light'); window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); }")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_boot_script_gives_the_same_answer_as_the_foundation(chromium, url, scheme):
    ctx = chromium.new_context(color_scheme=scheme); p = ctx.new_page(); p.goto(url + "/tests/harness.html")
    r = p.evaluate("""async () => { const bad = [], src = n => new Promise(ok => { const s = document.createElement('script'); s.src = '/dist/' + n[0]; Object.assign(s.dataset, n[1]); s.onload = s.onerror = ok; document.head.append(s); }), d = document.documentElement; let cases = 0;
      for (const design of [null, 'ember', 'classic', 'orbit', 'neon']) for (const theme of [null, 'light', 'dark', 'x']) for (const o of [{}, { hnPrefix: 'p' }, { hnPrefix: 'p', hnDesign: 'classic' }, { hnDesigns: 'classic' }, { hnDesigns: 'nope, ember', hnDesign: 'classic' }, { hnThemeKey: 'old.t', hnDesignKey: 'old.d' }]) {
        localStorage.clear(); const pre = o.hnPrefix || 'hn', dk = o.hnDesignKey || pre + '.design', tk = o.hnThemeKey || pre + '.theme'; if (design) localStorage.setItem(dk, design); if (theme) localStorage.setItem(tk, theme);
        const seen = []; for (const f of ['hn-boot.js', 'hn-foundation.js']) { delete d.dataset.design; delete d.dataset.theme; await src([f, { ...o, hnAuto: '' }]); seen.push(d.dataset.design + ' ' + d.dataset.theme); }
        cases++; if (seen[0] !== seen[1]) bad.push([design, theme, o, seen]); }
      return [cases, bad]; }""")
    assert r == [120, []]
    ctx.close()


# ───────────────────────────── the frame: life cycle
def test_a_second_shell_on_the_same_place_ends_the_first(page, url):
    page.add_init_script(COUNT); page.goto(url + "/tests/harness.html")
    r = page.evaluate(f"""() => {{ const at = document.getElementById('app'), main = document.createElement('main'); main.append('kept'); document.body.append(main); const before = live, mk = () => HN.createShell(at, {{ brand: {{ name: 'x' }}, nav: {NAV}, routing: 'hash', main }});
      const first = mk(), one = live - before; let last; for (let i = 0; i < 30; i++) last = mk(); const many = live - before; first.destroy(); const there = main.isConnected && last.main === main && main.parentNode.className; last.destroy(); last.destroy();
      return [one === many, there, live - before, at.children.length, main.outerHTML, main.parentNode === document.body]; }}""")
    assert r == [True, "hn-frame", 0, 0, "<main>kept</main>", True]                # and the product's main is exactly what it was


def test_hundred_lives_leave_nothing(page, url):
    page.add_init_script(COUNT); page.goto(url + "/tests/harness.html"); cdp = page.context.new_cdp_session(page); cdp.send("Performance.enable")

    def rounds(n):
        page.evaluate(f"""async n => {{ for (let i = 0; i < n; i++) {{ const s = HN.createShell(document.getElementById('app'), {{ brand: {{ name: 'x' }}, nav: {NAV}, routing: 'hash', search: {{ shortcut: 'k', onOpen() {{}} }}, target: {{ name: 't', onOpen() {{}} }}, user: {{ name: 'u' }} }});
          s.update({{ target: {{ name: 't2' }} }}); s.setBadge('b', i); document.querySelector('button[aria-haspopup=dialog]').click(); document.querySelector('.hn-rail').focus(); location.hash = '#/b' + (i % 2 ? '' : '?x'); await 0; s.destroy(); }} await new Promise(r => setTimeout(r, 50)); }}""", n)
        for _ in range(3):
            cdp.send("HeapProfiler.collectGarbage")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return m["Nodes"], m["JSEventListeners"], page.evaluate("live")
    first = rounds(20); last = rounds(100)
    assert last[0] - first[0] <= 5 and last[1] <= first[1] and last[2] == first[2], (first, last)


def test_missing_place_is_said_plainly(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate(f"() => {{ const m = document.createElement('main'); document.body.append(m); try {{ HN.createShell(null, {{ brand: {{ name: 'x' }}, nav: {NAV}, main: m }}); }} catch (e) {{ return [e.name, e.message, m.parentNode === document.body]; }} }}")
    assert r[0] == "TypeError" and "element" in r[1] and r[2]


def test_update_renews_the_words_and_keeps_everything_else(page, url):
    harness(page, url, "user: { name: '담당자', onLogout() {} }, search: { shortcut: 'k', onOpen() {} }, target: { name: 'n1' }", design="classic")
    page.evaluate("() => { location.hash = '#/b'; shell.setBadge('d', 7); shell.main.append('본문'); window.moved = 0; new MutationObserver(l => moved += l.length).observe(shell.main, { childList: true, subtree: true }); }"); page.wait_for_timeout(50)
    page.focus(".hn-nsec-l a[data-id=b]")
    page.evaluate("""() => { document.documentElement.lang = 'en'; shell.update({ nav: [{ id: 'one', label: 'One', icon: 'home', items: [{ id: 'a', label: 'A', href: '#/a' }, { id: 'b', label: 'B', href: '#/b' }] }, { id: 'two', label: 'Two', icon: 'server', items: [{ id: 'd', label: 'D', href: '#/d' }] }], brand: { name: 'Trial' } }); }""")
    assert page.evaluate("[document.querySelector('.hn-skip').textContent, document.querySelector('.hn-menu-btn').title, document.querySelector('.hn-nav').ariaLabel, document.querySelector('button[aria-haspopup=dialog]').title, document.querySelector('.hn-side .hn-search > span').textContent, document.querySelector('.hn-side-foot button').title, document.querySelector('.hn-target').title]") == ["Skip to content", "Open or close the menu", "Menu", "Appearance", "Search", "Sign out", "Current target: n1"]
    assert page.evaluate("[document.activeElement.dataset.id, document.querySelector('.hn-crumb').textContent, document.querySelector('.hn-wordmark').textContent, document.querySelector('.hn-nsec-l [data-count=d]').textContent, moved, shell.main.textContent, document.querySelectorAll('.hn-shell').length]") == ["b", "One /B", "Trial", "7", 0, "본문", 1]


def test_update_does_not_write_into_the_products_adapter(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate(f"""async () => {{ const a = Object.freeze({{ brand: {{ name: 'x' }}, nav: {NAV}, target: {{ name: 'one' }} }}); const s = HN.createShell(document.getElementById('app'), a); s.update({{ target: {{ name: 'two' }} }}); s.setTarget({{ name: 'three' }}); const shown = document.querySelector('.hn-target b').textContent; s.destroy();
      const later = {{ brand: {{ name: 'x' }}, nav: {NAV}, routing: 'hash' }}; HN.createShell(document.getElementById('app'), later); let got = 'none'; later.onRoute = i => {{ got = i; }}; await new Promise(r => setTimeout(r, 20)); return [shown, a.target.name, got]; }}""")
    assert r == ["three", "one", None]                                            # as in 1.0.0, onRoute may be set after the call


def test_a_products_router_gets_the_plain_clicks(page, url):
    harness(page, url, "navigate: href => { window.went = (window.went || []).concat(href); history.pushState(null, '', href); }, brand: { name: 'x', href: '#/a' }, onRoute: i => { window.at = i && i.id; }", nav="[{id:'one',label:'하나',icon:'home',items:[{id:'a',label:'가',href:'#/a'},{id:'b',label:'나',href:'#/b'}]},{id:'out',label:'밖',icon:'box',href:'https://example.invalid/'}]")
    page.evaluate("document.addEventListener('click', e => { window.stopped = e.defaultPrevented; e.preventDefault(); })")
    page.click("[data-rail=one]"); page.click(".hn-pills a[data-id=b]"); assert page.evaluate("[went, at, stopped]") == [["#/a", "#/b"], "b", True]
    page.click(".hn-brand"); assert page.evaluate("[went.length, at]") == [3, "a"]
    page.click(".hn-pills a[data-id=b]", modifiers=["Control"]); assert page.evaluate("[went.length, stopped]") == [3, False]          # a new tab is the browser's
    page.click("[data-rail=s-out]"); assert page.evaluate("[went.length, stopped]") == [3, False]
    page.go_back(); page.wait_for_timeout(50); assert page.evaluate("at") == "b"


def test_account_area_of_the_product(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate(f"""() => {{ const own = document.createElement('div'), field = document.createElement('input'); own.append(field); const s = HN.createShell(document.getElementById('app'), {{ brand: {{ name: 'x' }}, nav: {NAV}, user: own }}); field.focus(); s.update(); const kept = document.activeElement === field && document.querySelector('.hn-side-foot').firstChild === own;
      s.setUser({{ name: '' }}); const empty = document.querySelector('.hn-avatar').textContent; s.setUser(null); return [kept, empty, document.querySelector('.hn-side-foot').hidden]; }}""")
    assert r == [True, "?", True]


def test_update_leaves_the_keyboard_where_it_is(page, url):
    harness(page, url, "target: { name: 'n1' }, brand: { name: 'x', href: '#/a' }"); page.evaluate("location.hash = '#/a'"); page.wait_for_timeout(50)
    page.focus(".hn-pills a[data-id=b]"); page.evaluate("shell.update(); shell.update({ target: { name: 'n2' } })"); assert page.evaluate("document.activeElement.closest('.hn-pills') && document.activeElement.dataset.id") == "b"
    page.evaluate("shell.update({ nav: [{ id: 'one', label: 'One', icon: 'home', items: [{ id: 'a', label: 'A', href: '#/a' }, { id: 'b', label: 'B', href: '#/b' }] }] })"); assert page.evaluate("document.activeElement.textContent") == "B"
    page.focus(".hn-brand"); page.evaluate("shell.update({ brand: { name: 'y', href: '#/a' } })"); assert page.evaluate("document.activeElement.className") == "hn-brand"
    page.click("button[aria-haspopup=dialog]"); page.evaluate("shell.update({ target: { name: 'n3' } })"); assert page.locator(".hn-pop").is_visible() and page.evaluate("!!document.activeElement.closest('.hn-pop')")
    page.evaluate("() => { document.documentElement.lang = 'en'; shell.update(); }"); assert page.locator(".hn-pop").count() == 0 and page.evaluate("document.activeElement.title") == "Appearance"          # other words: closed, focus back on its button


def test_update_sees_a_change_in_the_same_object(page, url):
    harness(page, url)
    r = page.evaluate("""() => { const nav = [{ id: 'one', label: 'One', icon: 'home', items: [{ id: 'a', label: 'A', href: '#/a' }] }]; shell.update({ nav }); nav[0].items[0].label = 'changed'; shell.update({ nav });
      const loop = [{ id: 'one', label: 'Loop', icon: 'home', items: [{ id: 'a', label: 'in a loop', href: '#/a' }] }]; const first = document.querySelector('.hn-nsec-l a .lbl').textContent; loop[0].self = loop; shell.update({ nav: loop }); return [first, document.querySelector('.hn-nsec-l a .lbl').textContent]; }""")
    assert r == ["changed", "in a loop"]


def test_the_functions_of_an_adapter_keep_their_this(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate(f"""async () => {{ class A {{ #n = 0; brand = {{ name: 'x' }}; nav = {NAV}; routing = 'hash'; can() {{ this.#n += 10; return true; }} onRoute() {{ this.#n++; this.seen = (this.seen || 0) + 1; }} get n() {{ return this.#n; }} }}
      const a = new A(); HN.createShell(document.getElementById('app'), a); await 0; return [a.n % 10, a.seen]; }}""")
    assert r == [1, 1]


def test_navigate_and_hash_routing_tell_a_page_once(page, url):
    harness(page, url, "brand: { name: 'x', href: '#/a' }, navigate: h => { if (window.push) history.pushState(null, '', h); else location.hash = h; }, onRoute: i => { (window.told ||= []).push(i && i.id); }"); page.wait_for_timeout(50); page.evaluate("told.length = 0")
    page.click("[data-rail=one]"); page.wait_for_timeout(50); page.click(".hn-pills a[data-id=b]"); page.wait_for_timeout(50); page.click(".hn-brand"); page.wait_for_timeout(50); assert page.evaluate("told") == ["a", "b", "a"]
    page.go_back(); page.wait_for_timeout(50); page.go_forward(); page.wait_for_timeout(50); assert page.evaluate("told") == ["a", "b", "a", "b", "a"]
    page.evaluate("() => { told.length = 0; window.push = 1; }"); page.click(".hn-pills a[data-id=b]"); page.wait_for_timeout(50); page.evaluate("location.hash = '#/a'"); page.wait_for_timeout(50); assert page.evaluate("told") == ["b", "a"]


@pytest.mark.parametrize("design", ["ember", "classic"])
def test_empty_parts_take_no_room(page, url, design):
    harness(page, url, "status: null, user: null", design=design); assert page.evaluate("['.hn-statusbar', '.hn-side-foot'].map(s => document.querySelector(s).offsetHeight)") == [0, 0]
    page.evaluate("shell.setStatus(HN.h('b', 'x')); shell.setUser({ name: 'u' })"); assert page.evaluate("['.hn-statusbar', '.hn-side-foot'].every(s => document.querySelector(s).offsetHeight > 20)")


@pytest.mark.parametrize("design", ["ember", "classic"])
def test_what_a_product_puts_into_an_empty_part_is_seen(page, url, design):
    """1.0.0 marked these parts hidden and showed them all the same, so products could add to them without passing user or status
    (except the status bar in Ember, which had no row then either)."""
    harness(page, url, "status: null, user: null", design=design)
    page.evaluate("['.hn-statusbar', '.hn-side-foot'].forEach(s => document.querySelector(s).append(HN.h('button.hn-btn', { type: 'button' }, 'own')))")
    assert page.evaluate("['.hn-statusbar', '.hn-side-foot'].map(s => { const b = document.querySelector(s + ' button').getBoundingClientRect(); return b.width > 10 && b.height > 10 && b.bottom <= innerHeight + 1; })") == [design == "classic", True]


# ───────────────────────────── the frame: menu and keys
def test_flyout_leaves_with_the_pointer_and_escape_stays_out_of_forms(page, url):
    harness(page, url)
    page.click("[data-rail=two]"); box = page.locator("[data-rail=two]").bounding_box(); page.mouse.move(box["x"] + 22, box["y"] + 22); page.mouse.move(box["x"] + 5, box["y"] + 22)          # icon → its circle
    assert page.locator("[data-sec=two] .hn-nsec-l").is_visible(); page.mouse.move(900, 600); page.wait_for_timeout(300); assert not page.locator("[data-sec=two] .hn-nsec-l").is_visible()
    page.evaluate("() => { const i = document.createElement('input'); i.id = 'inp'; shell.main.append(i); i.focus(); }"); page.hover("[data-rail=one]"); page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.id") == "inp" and not page.locator("[data-sec=one] .hn-nsec-l").is_visible()


def test_a_flyout_longer_than_the_window_scrolls(page, url):
    page.set_viewport_size({"width": 1200, "height": 560}); harness(page, url, nav=LONG); page.hover("[data-rail=s]"); fly = page.locator("[data-sec=s] .hn-nsec-l"); box = fly.bounding_box()
    assert box["y"] >= 0 and box["y"] + box["height"] <= 560
    page.hover("[data-sec=s] a[data-id=p3]"); page.wait_for_timeout(450); page.mouse.wheel(0, 2000); page.wait_for_timeout(50)
    page.click("[data-sec=s] .hn-nsec-l a[data-id=p23]"); assert page.evaluate("location.hash") == "#/p23"


def test_code_addresses_open_nowhere(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const bad = ['javascript:window.hit=1', 'java\\nscript:window.hit=1', '\\u0001javascript:window.hit=1', 'DATA:text/html,x'];
      HN.createShell(document.getElementById('app'), { brand: { name: 'x', href: bad[0] }, nav: [{ id: 's', label: 's', icon: 'home', items: bad.map((href, i) => ({ id: 'x' + i, label: 'x', href })).concat({ id: 'good', label: 'g', href: '#/g' }) }, { id: 't', label: 't', icon: 'home', items: [{ id: 'only', label: 'o', href: bad[1] }, { id: 'only2', label: 'o', href: bad[1] }] }] });
      const v = HN.verdict(), m = HN.metrics(bad.map((href, i) => ({ id: 'm' + i, label: 'm', kind: 'value', href }))); v.set(bad.map(href => ({ label: 'v', state: 'ok', href }))); document.body.append(v.el, m.el);
      document.querySelectorAll('[data-rail], .hn-brand').forEach(a => a.click()); return [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).filter(x => x !== '#hn-main'); }""")
    page.wait_for_timeout(50); assert set(r) == {"#/g"} and page.evaluate("window.hit") is None


def test_search_key_with_the_korean_keyboard(page, url):
    harness(page, url, "search: { shortcut: 'k', onOpen() { window.n = (window.n || 0) + 1; } }")
    key = lambda o: page.evaluate("o => { document.body.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, ctrlKey: true, ...o })); return window.n || 0; }", o)
    assert [key({"key": "k", "code": "KeyK"}), key({"key": "ㅏ", "code": "KeyK"}), key({"key": "t", "code": "KeyK"}), key({"key": "ㅏ", "code": "KeyL"}), key({"key": "k", "code": "KeyK", "isComposing": True})] == [1, 2, 2, 2, 2]
    page.evaluate("() => { const e = new Event('keydown', { bubbles: true }); e.ctrlKey = true; document.body.dispatchEvent(e); }")            # autofill: no key at all


def test_badges_reach_the_rail(page, url):
    harness(page, url); rail = lambda: page.locator("[data-rail=two] .hn-count").text_content()
    page.evaluate("shell.setBadge('d', 3); shell.setBadge('e', 4)"); assert rail() == "7"
    page.evaluate("shell.setBadge('e', 98)"); assert rail() == "99+" and page.locator(".hn-nsec-l [data-count=e]").text_content() == "98"
    page.evaluate("shell.setBadge('e', '새')"); assert rail() == "•"
    page.evaluate("shell.setBadge('d'); shell.setBadge('e', 0)"); assert rail() == ""


def test_a_target_in_trouble_says_so_in_words(page, url):
    harness(page, url, "target: { name: 'node-1', state: 'crit' }"); chip = page.locator(".hn-target")
    assert "위험" in chip.get_attribute("title") and "위험" in chip.text_content() and chip.locator("svg").is_visible()
    page.evaluate("shell.setTarget({ name: 'node-1', state: 'ok', onOpen() {} })"); assert chip.locator("svg").count() == 0 and "정상" not in chip.get_attribute("title")
    page.focus(".hn-target"); page.evaluate("shell.setTarget({ name: 'node-2', state: 'warn', onOpen() {} })"); assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "현재 대상: node-2 · 주의"


# ───────────────────────────── narrow screens, two languages
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("design", ["ember", "classic"])
@pytest.mark.parametrize("width", [320, 360, 390, 600, 861, 1024])
def test_every_button_of_the_top_bar_can_be_reached(page, url, width, design, lang):
    page.set_viewport_size({"width": width, "height": 780})
    words = {"ko": ("새 접수", "내보내기", "검색"), "en": ("New ticket", "Export report", "Search")}[lang]
    page.add_init_script("window.seg = () => { const d = document.createElement('div'); d.className = 'hn-seg'; for (const t of ['한국어', 'EN']) { const b = document.createElement('button'); b.textContent = t; d.append(b); } return d; }")
    page.add_init_script(f"document.addEventListener('DOMContentLoaded', () => {{ document.documentElement.lang = '{lang}'; }})")
    harness(page, url, f"active: 'a', routing: undefined, target: {{ name: 'production-node-01', state: 'crit' }}, search: {{ label: '{words[2]}', onOpen() {{}} }}, actions: [{{ label: '{words[0]}', icon: 'ticket', primary: true, run() {{}} }}, {{ label: '{words[1]}', run() {{}} }}, seg()], status: [HN.h('span', 'status')]", design=design)
    r = page.evaluate("""() => { const out = [], seen = []; for (const b of document.querySelectorAll('.hn-topbar button')) { const r = b.getBoundingClientRect(); if (!r.width) continue; const n = b.getAttribute('aria-label') || b.textContent, hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); seen.push(n);
        if (r.right > innerWidth + .5 || r.left < 0) out.push(n + ' outside'); if (Math.min(r.width, r.height) < 24) out.push(n + ' small'); if (!b.contains(hit)) out.push(n + ' covered'); }
      const top = document.querySelector('.hn-topbar').getBoundingClientRect(), main = shell.main.getBoundingClientRect(), bar = document.querySelector('.hn-statusbar').getBoundingClientRect(); if (main.top < top.bottom - 1) out.push('page under the bar'); if (bar.bottom > innerHeight + 1 || bar.height < 20) out.push('status bar'); if (document.documentElement.scrollWidth > innerWidth) out.push('sideways'); return [out, seen]; }""")
    assert r[0] == [] and {words[0], words[1], "EN"} <= set(r[1])
    if width <= 860:
        assert page.evaluate("(e => { const r = e.getBoundingClientRect(); return r.width > 40; })([...document.querySelectorAll('.hn-actions .lbl')][1])")       # an action without an icon keeps its words


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_look_picker_at_400_percent_zoom(page, url, lang):
    page.set_viewport_size({"width": 320, "height": 256}); harness(page, url, design="classic"); page.evaluate("l => { document.documentElement.lang = l; shell.update(); }", lang); page.click("button[aria-haspopup=dialog]")
    box = page.locator(".hn-pop").bounding_box(); assert box["x"] >= 0 and box["x"] + box["width"] <= 320 and box["y"] + box["height"] <= 256
    page.click(".hn-pop [data-look=dark]"); assert page.evaluate("document.documentElement.dataset.theme") == "dark"


@pytest.mark.parametrize("width", [320, 390, 820, 1180, 1440])
@pytest.mark.parametrize("design", ["ember", "classic"])
def test_nothing_overflows_in_english(page, design, width):
    page.set_viewport_size({"width": width, "height": 800}); stored(page, "sample-a", design, "light")
    page.add_init_script("new MutationObserver((l, o) => { if (document.documentElement) { document.documentElement.lang = 'en'; o.disconnect(); } }).observe(document, { childList: true })")
    for pg in ("dashboard", "states"):
        page.goto("about:blank"); page.goto((ROOT / "examples").as_uri() + f"/product-a.html#/{pg}"); page.wait_for_selector(".hn-page h1")
        assert page.evaluate("[document.documentElement.scrollWidth <= innerWidth, (m => m.scrollWidth <= m.clientWidth)(document.querySelector('main')), document.querySelector('.hn-skip').textContent]") == [True, True, "Skip to content"], pg


def test_korean_breaks_between_words(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const v = HN.verdict(), cut = []; v.set([{ label: '관리 서버와의 암호화 연결 상태 점검', state: 'ok' }]);
      const d = document.createElement('div'); d.style.width = '172px'; d.append(HN.block('empty', { title: '조건에 맞는 접수 요청이 없습니다', detail: '다른 조건으로 다시 찾아보거나 관리자에게 문의하십시오' }), HN.result({ status: 'failed', title: '방화벽 정책 적용', reason: '원격 장비가 요청을 거부했습니다 ' + 'x'.repeat(60) }), v.el); document.body.append(d);
      const w = document.createTreeWalker(d, NodeFilter.SHOW_TEXT); for (let t; (t = w.nextNode());) { let last = null; for (let i = 0; i < t.length; i++) { const g = document.createRange(); g.setStart(t, i); g.setEnd(t, i + 1); const q = g.getClientRects()[0]; if (!q || !q.width) continue; const y = Math.round(q.top); if (last !== null && Math.abs(y - last) > 4 && /[가-힣]/.test(t.data[i]) && !/\\s/.test(t.data[i - 1])) cut.push(t.data.slice(i - 3, i + 3)); last = y; } }
      return [cut, d.scrollWidth]; }""")
    assert r == [[], 172]


@pytest.mark.parametrize("name", ["LAC", "FAC Example", "SOC Nexus Example"])
def test_a_long_product_name_is_readable(page, url, name):
    harness(page, url, f"brand: {{ family: 'HackNyang', name: '{name}' }}", design="classic"); brand = page.locator(".hn-brand").bounding_box()
    r = page.evaluate("(b => { const r = b.getBoundingClientRect(); return [b.scrollWidth <= b.clientWidth + 1, r.right, r.bottom]; })(document.querySelector('.hn-wordmark b'))")
    assert r[0] and r[1] <= brand["x"] + brand["width"] + 1 and r[2] <= brand["y"] + brand["height"] + 1


# ───────────────────────────── honest state
def test_time_of_a_value(page, url):
    clock(page, url, "ko")
    page.evaluate("() => { window.f = HN.freshness({ staleAfter: 5000 }); }"); ok = lambda o: page.evaluate("s => { f.ok((0, eval)('(' + s + ')')); return [f.state, f.el.textContent]; }", o)
    assert ok("{ at: '2020-01-01T00:00:00Z' }")[0] == "stale" and "2020" in ok("{ at: '2020-01-01T00:00:00Z' }")[1]
    assert ok("{ at: new Date().toISOString() }")[0] == "live" and ok("{ at: new Date(), now: new Date() }")[0] == "live"
    assert ok("{ at: 'soon' }") == ["stale", ok("{ at: 'soon' }")[1]] and page.evaluate("f.reason") == "값의 측정 시각을 알 수 없습니다"
    assert page.evaluate("(g => { g.ok({ at: undefined, now: 'x' }); return g.state; })(HN.freshness())") == "error"
    assert ok("{ at: Date.now() + 3600e3 }")[0] == "live"; page.clock.run_for(5100); assert page.evaluate("f.state") == "stale"          # a clock one hour ahead does not make it live for an hour


def test_a_time_gets_its_date_when_the_day_ends(page, url):
    page.goto(url + "/tests/harness.html"); page.clock.install(time="2026-03-02T23:59:00"); page.evaluate("() => { document.documentElement.lang = 'ko'; window.f = HN.freshness({ staleAfter: 1000 }); f.ok(); }")
    page.clock.run_for(2000); before = page.evaluate("f.el.textContent"); page.clock.run_for(70_000); after = page.evaluate("f.el.textContent")
    assert "2026" not in before and "2026" in after and page.evaluate("f.state") == "stale"
    page.evaluate("f.destroy()")


def test_an_answer_that_comes_after_the_page_is_gone_starts_no_timer(page, url):
    """The usual order in a product: leave the page, then the last request answers. The timer would hold the whole page until midnight."""
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const set = window.setTimeout, clear = window.clearTimeout, live = new Set(); window.setTimeout = (...a) => { const id = set(...a); live.add(id); return id; }; window.clearTimeout = id => { live.delete(id); clear(id); };
      const count = after => { const f = HN.freshness({ staleAfter: 50 }); f.ok(); f.destroy(); after(f); const n = live.size; live.clear(); return n; };
      const out = [count(() => {}), count(f => f.ok()), count(f => f.fail('x')), count(f => f.ok({ at: 1 })), count(f => document.dispatchEvent(new Event('visibilitychange')))]; window.setTimeout = set; window.clearTimeout = clear; return out; }""")
    assert r == [0, 0, 0, 0, 0]


def test_loose_times(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("() => [[{ at: null }], [{ at: String(Date.now()), now: String(Date.now()) }], [{ at: '' }], [undefined], [{}]].map(a => { const f = HN.freshness(); f.ok(...a); return f.state; })")
    assert r == ["error", "live", "error", "live", "live"]


@pytest.mark.parametrize("browser,lang,number,word", [("ko-KR", "en", "1,234.5", "AM"), ("en-US", "ko", "1,234.5", "오"), ("de-DE", "en", "1,234.5", "M"), ("en-US", "ko_KR", "1,234.5", "M")])
def test_dates_and_numbers_speak_the_language_of_the_page(chromium, url, browser, lang, number, word):
    ctx = chromium.new_context(locale=browser, timezone_id="Asia/Seoul"); p = ctx.new_page(); p.goto(url + "/tests/harness.html")
    r = p.evaluate("""l => { document.documentElement.lang = l; const m = HN.metrics([{ id: 'x', label: 'x', kind: 'value' }]), f = HN.freshness({ staleAfter: 1 }), t = new Date(); t.setHours(0, 0, 1); m.set('x', { value: 1234.5 }); f.ok({ at: t }); return [m.el.querySelector('.hn-m-num').textContent, f.el.textContent]; }""", lang)
    assert r[0] == number and word in r[1]; ctx.close()


def test_metrics_do_not_contradict_themselves(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const m = HN.metrics([{ id: 'u', label: 'CPU', kind: 'usage' }, { id: 'v', label: 'v', kind: 'value' }]), c = m.el.firstChild, get = () => [c.dataset.state, c.querySelector('.hn-m-num').textContent, c.querySelector('.state b').textContent, c.querySelector('.hn-track').getAttribute('aria-valuenow'), c.querySelector('.hn-track').getAttribute('aria-valuetext')], out = [];
      for (const o of [{ value: 89.6 }, { value: 95, judge: HN.sustained([]) }, { value: 130 }, { value: 89.4 }]) { m.set('u', o); out.push(get()); } m.set('v', { value: '—', state: 'perm' }); out.push(m.el.lastChild.querySelector('.state').textContent); return out; }""")
    assert r == [["warn", "89%", "주의", "89", "89% — 주의"], ["unknown", "95%", "판정 전", "95", "95% — 판정 전"], ["crit", "130%", "위험", "100", "130% — 위험"], ["warn", "89%", "주의", "89", "89% — 주의"], "권한 없음"]


def test_verdict_counts_what_is_unknown(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const v = HN.verdict(), t = (...s) => (v.set(s.map((state, i) => ({ label: 'c' + i, state }))), [v.el.dataset.state, v.el.querySelector('h2').textContent]); return [t('crit', undefined, 'x'), t('warn', undefined), t('perm', 'perm'), t('perm', 'ok'), t('perm', 'warn')]; }""")
    assert r == [["crit", "위험 항목 1개 · 확인하지 못한 항목 2개"], ["warn", "확인할 항목 1개 · 확인하지 못한 항목 1개"], ["unknown", "확인하지 못한 항목 2개"], ["ok", "모든 항목이 정상입니다"], ["warn", "확인할 항목 1개"]]


def test_a_refresh_leaves_focus_and_rows_alone(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const v = HN.verdict(), text = () => v.el.querySelector('ul').innerText; document.body.append(v.el); v.set([{ label: 'a', state: 'ok', href: '#a', value: 1 }, { label: 'b', state: 'ok', href: '#b' }]); const b = v.el.querySelectorAll('a')[1]; b.focus(); let moves = 0; const o = new MutationObserver(l => { moves += l.length; }); o.observe(v.el, { childList: true, subtree: true, attributes: true, characterData: true });
      v.set([{ label: 'a', state: 'ok', href: '#a', value: 1 }, { label: 'b', state: 'ok', href: '#b' }]); moves += o.takeRecords().length; const same = moves; v.set([{ label: 'a', state: 'crit', href: '#a', value: 2 }, { label: 'b', state: 'ok', href: '#b' }, { label: 'c', state: 'warn' }]); const kept = document.activeElement === b, three = v.el.querySelectorAll('li').length, first = v.el.querySelector('li').textContent; v.set([{ label: 'z', state: 'ok' }]); return [same, kept, three, first, v.el.querySelectorAll('li').length, v.el.querySelector('a')]; }""")
    assert r == [0, True, 3, "a2 · 위험", 1, None]


def test_rows_that_move_keep_the_keyboard(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const v = HN.verdict(), c = (label, state = 'ok') => ({ label, state, href: '#' + label[0] }), seen = [], say = () => seen.push([document.activeElement.textContent, [...v.el.querySelectorAll('li')].map(x => x.textContent).join()]); document.body.append(v.el); v.set([c('a'), c('b'), c('c')]); v.el.querySelectorAll('a')[1].focus();
      v.set([c('new'), c('a'), c('b'), c('c')]); say(); v.set([c('b'), c('c')]); say(); v.set([c('b 82%'), c('c')]); say(); return seen; }""")
    assert r == [["b", "new,a,b,c"], ["b", "b,c"], ["b 82%", "b 82%,c"]]


def test_a_note_may_be_an_element_as_before(page, url):
    page.goto(url + "/tests/harness.html")
    assert page.evaluate("() => { const m = HN.metrics([{ id: 'x', label: 'x', kind: 'value' }]), note = t => HN.h('i', t); m.set('x', { value: 1, state: 'ok', note: note('one') }); m.set('x', { value: 1, state: 'ok', note: note('two') }); return m.el.querySelector('i').textContent; }") == "two"


# ───────────────────────────── parts
@pytest.mark.parametrize("width", [400, 1200])
def test_rules_of_the_frame_stay_in_the_frame(page, url, width):
    """A product that draws its own bar with some of the same class names keeps it, as with 1.0.0."""
    page.set_viewport_size({"width": width, "height": 700}); stored(page, "t", "ember", "light"); page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const b = HN.h('div', HN.h('button.hn-btn.icon.hn-menu-btn', 'm'), HN.h('div.hn-actions', HN.h('button.hn-btn', HN.h('span.lbl', 'Save changes'))), HN.h('a.hn-rail', { href: '#' }, 'rail'), HN.h('div.hn-nsec-l', 'list')); document.body.append(b); const css = s => getComputedStyle(b.querySelector(s));
      return [css('.hn-menu-btn').display, b.querySelector('.hn-actions .hn-btn').offsetWidth > 60, css('.lbl').position, css('.hn-nsec-l').position]; }""")
    assert r == ["inline-flex", True, "static", "static"]


@pytest.mark.parametrize("design", ["ember", "classic"])
def test_parts_hold_what_they_are_given(page, url, design):
    stored(page, "t", design, "light"); page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const box = document.createElement('div'); document.body.append(box); const t = document.createElement('textarea'); t.className = 'hn-input'; t.rows = 5; const seg = HN.h('div', HN.h('div.hn-seg', HN.h('button', '진행 중'), HN.h('button', '완료 처리'))), heads = HN.h('div', HN.h('div.hn-panel-head', HN.h('h2', 'x')), HN.h('div.hn-panel-head', HN.h('h3', 'x')));
      const m = HN.metrics(['평균 처리', '최대', '대기'].map((label, i) => ({ id: 'm' + i, label, kind: 'value' }))); m.el.style.width = '760px'; seg.style.width = '96px'; box.append(t, seg, heads, m.el); m.set('m0', { value: '37시간 40분' }); m.set('m1', { value: '128시간 5분' }); m.set('m2', { value: 12 });
      const right = c => { const g = document.createRange(); g.selectNodeContents(c.querySelector('.hn-m-num')); return Math.round(c.getBoundingClientRect().right - g.getBoundingClientRect().right); }, font = e => (s => [s.fontSize, s.fontWeight, s.marginTop].join())(getComputedStyle(e));
      return { area: t.getBoundingClientRect().height > 80, seg: [...seg.querySelectorAll('button')].every(b => b.scrollHeight < 32), heads: font(heads.querySelector('h2')) === font(heads.querySelector('h3')), room: [...m.el.children].every(c => right(c) >= 0) }; }""")
    assert r == {"area": True, "seg": True, "heads": True, "room": True}


def test_forced_colours_show_what_is_chosen(chromium, url):
    ctx = chromium.new_context(forced_colors="active"); p = ctx.new_page(); p.goto(url + "/tests/harness.html")
    r = p.evaluate("""() => { const b = HN.h('div', HN.h('div.hn-seg', HN.h('button', { 'aria-pressed': 'true' }, 'a'), HN.h('button', { 'aria-pressed': 'false' }, 'a')), HN.h('div.hn-tabs', HN.h('button', { 'aria-selected': 'true' }, 'a'), HN.h('button', { 'aria-selected': 'false' }, 'a'))); document.body.append(b); return [...b.querySelectorAll('button')].map(e => getComputedStyle(e).outlineStyle); }""")
    assert r == ["solid", "none", "solid", "none"]; ctx.close()


def test_main_button_takes_the_colours_of_the_product(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const b = HN.h('button.hn-btn.primary', 'x'), d = document.documentElement; b.style.transition = 'none'; document.body.append(b); const c = () => [getComputedStyle(b).backgroundColor, getComputedStyle(b).color], out = [];
      for (const [design, theme] of [['ember', 'light'], ['ember', 'dark'], ['classic', 'light'], ['classic', 'dark']]) { HN.setDesign(design); HN.setTheme(theme); const v = k => { const e = document.createElement('i'); e.style.color = getComputedStyle(d).getPropertyValue(k); document.body.append(e); const r = getComputedStyle(e).color; e.remove(); return r; }; out.push(c().join() === [v('--hn-ink'), v('--hn-on-ink')].join()); }
      d.style.setProperty('--hn-primary', 'rgb(1, 2, 3)'); d.style.setProperty('--hn-on-primary', 'rgb(4, 5, 6)'); out.push(c()); return out; }""")
    assert r == [True, True, True, True, ["rgb(1, 2, 3)", "rgb(4, 5, 6)"]]
