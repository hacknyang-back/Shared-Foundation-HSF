"""Looks that are a stylesheet of their own (js/hn-look.js SKINS): offered only when a product says where the files are, loaded only when chosen, one at a time."""
import sys
import time

import pytest
from conftest import ROOT, stored

sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402

KIT = (ROOT / "tests/kit.js").read_text()
STATE = "() => ({ ...document.documentElement.dataset, files: [...document.querySelectorAll('link[data-hn-skin]')].map(l => l.dataset.hnSkin), now: HN.getDesign() })"
OF = {"arena": "ember", "dense": "classic"}


@pytest.fixture
def product(page, url):
    """examples/looks.html: product A with one attribute more on its script tag."""
    def go(design=None, theme="light", at="#/dashboard"):
        if design:
            stored(page, "sample-looks", design, theme)
        page.goto(f"{url}/examples/looks.html{at}"); page.wait_for_selector(".hn-page h1"); page.wait_for_load_state("load")
        return page
    return go


def test_a_product_that_does_not_ask_sees_two_layouts(page):
    stored(page, "sample-a", "arena", "light"); page.goto((ROOT / "examples/product-a.html").as_uri())
    assert page.evaluate("[HN.getDesigns(), HN.getDesign(), document.querySelectorAll('link[data-hn-skin]').length]") == [["ember", "classic"], "ember", 0]


@pytest.mark.parametrize("skin", OF)
def test_chosen_in_the_picker_and_kept(product, skin):
    p = product(); assert p.evaluate(STATE)["files"] == []                       # nothing of the looks is loaded before a choice
    p.click("button[aria-haspopup=dialog]"); assert p.eval_on_selector_all(".hn-look", "a => a.map(x => x.dataset.look)") == ["ember", "classic", "arena", "dense"]
    p.click(f".hn-look[data-look={skin}]"); p.wait_for_function("s => document.documentElement.dataset.skin === s", arg=skin)
    want = {"design": OF[skin], "skin": skin, "theme": "light", "files": [skin], "now": skin}
    assert p.evaluate(STATE) == want and p.get_attribute(f".hn-look[data-look={skin}]", "aria-pressed") == "true"
    p.reload(); p.wait_for_selector(".hn-page h1"); assert p.evaluate(STATE) == want
    p.evaluate("HN.setDesign('classic')"); assert "skin" not in p.evaluate(STATE) and p.evaluate(STATE)["files"] == []


def test_the_last_of_many_quick_choices_counts(product):
    p = product()
    assert p.evaluate("Promise.all(['arena', 'dense', 'arena', 'classic', 'dense', 'arena', 'ember', 'dense'].map(d => HN.setDesign(d)))") == [True] * 8
    p.wait_for_timeout(300); s = p.evaluate(STATE); assert (s["skin"], s["design"], s["files"]) == ("dense", "classic", ["dense"])


def test_a_file_that_does_not_come_changes_nothing(product, page):
    p = product("classic"); p.route("**/skins/arena.css", lambda r: r.fulfill(status=404, body="")); before = p.evaluate(STATE)
    p.click("button[aria-haspopup=dialog]"); p.click(".hn-look[data-look=arena]"); p.wait_for_function("() => document.querySelector('.hn-pop-n').textContent")
    assert p.evaluate(STATE) == before and p.evaluate("localStorage.getItem('sample-looks.design')") == "classic"
    p.evaluate("localStorage.setItem('sample-looks.design', 'arena')"); p.reload(); p.wait_for_function("() => !document.documentElement.dataset.skin")      # chosen earlier, gone now: the layout under it
    s = p.evaluate(STATE); assert (s["design"], s["files"]) == ("ember", [])
    page.problems[:] = [x for x in page.problems if "404" not in x and "arena.css" not in x]


@pytest.mark.parametrize("skin", OF)
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [320, 768, 1024, 1440])
def test_nothing_overflows(product, page, skin, theme, width):
    page.set_viewport_size({"width": width, "height": 800})
    for at in ("#/dashboard", "#/nodes", "#/states"):
        page.goto("about:blank"); p = product(skin, theme, at); p.wait_for_function("s => document.documentElement.dataset.skin === s", arg=skin)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('.hn-main').scrollWidth <= document.querySelector('.hn-main').clientWidth"), at
        assert p.eval_on_selector_all(".hn-main :is(a, button), .hn-topbar :is(a, button)", "a => a.map(e => [e.textContent.trim(), e.getBoundingClientRect().height]).filter(([, h]) => h > 1 && h < 27.5)") == [], at


@pytest.mark.parametrize("skin", OF)
def test_another_tab_and_blocked_storage(product, page, url, skin):
    p = product("classic"); other = p.context.new_page(); other.goto(f"{url}/examples/looks.html"); other.wait_for_selector(".hn-page h1")
    p.evaluate("s => HN.setDesign(s)", skin); other.wait_for_function("s => document.documentElement.dataset.skin === s", arg=skin)
    assert other.evaluate(STATE)["files"] == [skin]
    p.evaluate("HN.setDesign('ember')"); other.wait_for_function("() => !document.documentElement.dataset.skin"); assert other.evaluate(STATE)["files"] == []; other.close()
    page.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError'); } })")
    p.reload(); p.wait_for_selector(".hn-page h1"); assert p.evaluate("s => HN.setDesign(s)", skin) and p.evaluate(STATE)["skin"] == skin          # for this page only


def test_no_leak_after_many_changes(product, page):
    p = product("classic"); cdp = p.context.new_cdp_session(p); cdp.send("Performance.enable")

    def counts():
        for _ in range(3):
            cdp.send("HeapProfiler.collectGarbage")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return m["Nodes"], m["JSEventListeners"], p.evaluate("document.styleSheets.length")

    def rounds(n):
        p.evaluate("""async n => { for (let i = 0; i < n; i++) for (const d of ['arena', 'dense', 'ember', 'classic']) { await HN.setDesign(d); document.querySelector('button[aria-haspopup=dialog]').click(); HN.toggleTheme(); await new Promise(r => requestAnimationFrame(r)); document.querySelector('button[aria-haspopup=dialog]').click(); } }""", n)
    rounds(3); first = counts(); rounds(25); last = counts()
    assert last[0] - first[0] <= 5 and last[1] <= first[1] + 2 and last[2] == first[2], (first, last)


@pytest.mark.parametrize("boot", [False, True])
@pytest.mark.parametrize("skin", OF)
def test_no_flash_of_the_layout_under_it(product, page, url, skin, boot):
    """The file comes 400 ms late: the first paint waits for it, with hn-boot.js and with hn-foundation.js in <head> alone."""
    page.route("**/skins/*.css", lambda r: (time.sleep(.4), r.continue_()))
    if boot:
        page.route("**/examples/looks.html", lambda r: r.fulfill(response=(a := r.fetch()), body=a.text().replace('<script src="../dist/hn-foundation.js" data-hn-auto', '<script src="../dist/hn-boot.js" data-hn-prefix="sample-looks" data-hn-skins="../dist/skins/{}.css"></script><script src="../dist/hn-foundation.js" data-hn-auto', 1)))
    page.add_init_script("window.grounds = []; (function f() { if (document.body) { const c = getComputedStyle(document.documentElement).getPropertyValue('--hn-bg-page'); if (grounds.at(-1) !== c) grounds.push(c); } requestAnimationFrame(f); })()")
    p = product(skin); p.wait_for_timeout(200)
    assert page.evaluate("document.scripts[0].src.endsWith('hn-boot.js')") is boot
    assert page.evaluate("grounds") == [build.tokens("light", skin)["bg-page"]]
    first, there = p.evaluate("[performance.getEntriesByName('first-contentful-paint')[0].startTime, performance.getEntriesByType('resource').find(e => e.name.includes('/skins/')).responseEnd]")
    assert first >= there


def test_the_bar_of_a_plate_is_on_the_plate(product):
    """arena: the 4 px at the left of each number. Without a positioned plate they were drawn at the edge of the page."""
    p = product("arena"); p.wait_for_function("document.documentElement.dataset.skin === 'arena'"); r = p.locator(".hn-m").nth(1).bounding_box()
    read = "async b => { const c = document.createElement('canvas').getContext('2d'); c.drawImage(await createImageBitmap(new Blob([new Uint8Array(b)])), 0, 0); return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); }"
    colour = lambda x: p.evaluate(read, list(p.screenshot(clip={"x": x, "y": r["y"] + r["height"] - 6, "width": 1, "height": 1})))
    want = lambda token: [int(build.tokens("light", "arena")[token][i:i + 2], 16) for i in (1, 3, 5)]
    assert [colour(r["x"] + 1), colour(r["x"] + 6), colour(1), colour(82)] == [want("line-strong"), want("bg-panel"), want("rail"), want("bg-page")]


STYLES = """() => [...document.querySelectorAll('html, body, .hn-shell *')].map(e => { const s = getComputedStyle(e), b = getComputedStyle(e, '::before'); return [e.className || e.tagName, [...s].filter(k => !k.startsWith('--')).map(k => k + ':' + s.getPropertyValue(k)).join(';') + '|' + b.content + b.background + b.inset + b.width]; })"""


@pytest.mark.parametrize("width", [1300, 390])
@pytest.mark.parametrize("skin", OF)
def test_the_place_of_the_file_does_not_matter(page, url, skin, width):
    """After a reload hn-boot.js puts the file in front of the foundation, a choice in the picker puts it behind: every computed value is the same."""
    page.set_viewport_size({"width": width, "height": 900}); page.goto(url + "/tests/harness.html")
    assert page.evaluate("skin => { HN.initLook({ prefix: 't', skins: '/dist/skins/{}.css' }); return HN.setDesign(skin); }", skin)
    page.evaluate(KIT); page.wait_for_timeout(60); behind = page.evaluate(STYLES)
    page.evaluate("async () => { const l = document.querySelector('link[data-hn-skin]'), again = new Promise(r => { l.onload = r; }); document.head.prepend(l); await again; }"); page.wait_for_timeout(60)
    assert page.evaluate("document.styleSheets[0].href.includes('/skins/')")
    odd = [(a[0], [x for x, y in zip(a[1].split(";"), b[1].split(";")) if x != y][:4]) for a, b in zip(behind, page.evaluate(STYLES)) if a != b]
    assert odd == []


# Known since 1.2.0 and left, because a product that changes nothing must look the same (docs/VERIFICATION.md):
# Ember light, "주의" beside a "위험", and a red button of the top bar while the pointer is on it
KNOWN = {("ember", "light"): {("li > hn-check > b", 4.33), ("hn-topbar > hn-actions > hn-btn.danger", 4.09)}}


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("look", ["ember", "classic", *OF])
def test_every_word_can_be_read(page, url, look, theme):
    """Every part of the package on one page (kit.js): the colour of each word and icon against what is really behind it, also in the dark frame of dense and under the pointer."""
    bad = set()
    for brand in (None, "sample-a", "sample-b", "sample-primary"):
        page.set_viewport_size({"width": 1300, "height": 900}); page.goto(url + "/tests/harness.html")
        if brand:
            page.add_style_tag(url=f"{url}/examples/brands/{brand}.css")
        assert page.evaluate("([look, theme]) => { HN.initLook({ prefix: 't', skins: '/dist/skins/{}.css' }); HN.setTheme(theme); return HN.setDesign(look); }", [look, theme])
        page.evaluate(KIT); page.wait_for_timeout(60)
        for width in (1300, 390):
            page.set_viewport_size({"width": width, "height": 900}); bad |= {tuple(x) for x in page.evaluate("bad()")}
            for part in (".hn-topbar .hn-btn", ".hn-topbar .hn-btn.danger", ".hn-panel-body .hn-btn.danger", ".hn-nav a:not(.hn-rail)", "tbody tr", "a.hn-m", "a.hn-check"):
                if (e := page.locator(part + ":visible").first).count():
                    e.hover(); bad |= {tuple(x) for x in page.evaluate("bad()")}
    assert bad == KNOWN.get((look, theme), set())


NUMBERS = [["128", ""], ["12.5K", ""], ["1,204", "건"], ["98.7", "Mbps"], ["정상", ""], ["동기화됨", ""], ["연결 끊김", ""], ["128시간 5분", ""], ["Synced", ""], ["1,234,567", "건"], ["10.0.0.128", ""], ["비활성화되어있음", ""]]
CELLS = """async ([values, look, base, widths]) => { const d = document.documentElement.dataset; d.design = base; if (look !== base) d.skin = look; await document.fonts.load('800 38px "Pretendard Variable"', '가1'); const over = [];
  for (const W of widths) for (const n of [1, 2, 3, 4, 6, 8]) for (const [value, unit] of values) {
    const m = HN.metrics(Array.from({ length: n }, (_, i) => ({ id: 'm' + i, label: '이름', kind: 'value', unit }))), box = HN.h('div', m.el); box.style.width = W + 'px'; document.body.replaceChildren(box);
    for (let i = 0; i < n; i++) m.set('m' + i, { value, state: 'ok' });
    const card = m.el.getBoundingClientRect().right;
    for (const e of m.el.querySelectorAll('.hn-m')) { const r = document.createRange(), c = e.getBoundingClientRect().right; r.selectNodeContents(e.querySelector('.hn-m-num')); const by = Math.max(r.getBoundingClientRect().right - c + parseFloat(getComputedStyle(e).paddingRight), c - card); if (by > .5) { over.push([W, n, value + unit, Math.round(by)]); break; } }
  } return over; }"""


@pytest.mark.parametrize("window", [1440, 390])
@pytest.mark.parametrize("look", ["ember", "classic", *OF])
def test_a_number_stays_in_its_cell(page, url, look, window):
    """Up to 1.2.0 a long word ("비활성화되어있음") ran over the next number of Ember. One to eight cells in cards of all widths, with the real font."""
    page.set_viewport_size({"width": window, "height": 900}); page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    if look in OF:
        page.add_style_tag(url=f"{url}/dist/skins/{look}.css")
    assert page.evaluate(CELLS, [NUMBERS, look, OF.get(look, look), [292, 362] if window < 700 else [220, 280, 340, 460, 620, 900, 1300]]) == []
