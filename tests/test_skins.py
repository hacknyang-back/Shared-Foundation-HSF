"""Looks that are a stylesheet of their own (js/hn-look.js SKINS): offered only when a product says where the files are, loaded only when chosen, one at a time."""
import sys
import time

import pytest
from conftest import ROOT, stored, watch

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


BOOT = '<script src="../dist/hn-boot.js" data-hn-prefix="sample-looks" data-hn-skins="%s"></script>'
ANSWERS = {"404": {"status": 404, "content_type": "text/css", "body": ".x { color: red }"}, "the start page": {"status": 200, "content_type": "text/html", "body": "<!DOCTYPE html><p>app"},
           "a page called css": {"status": 200, "content_type": "text/css", "body": "<!DOCTYPE html><p>app"}, "nothing": {"status": 200, "content_type": "text/css", "body": ""}, "closed": None}


def tags(page, boot, skins="../dist/skins/{}.css"):
    """examples/looks.html with hn-boot.js in front, or with another address for the looks."""
    page.route("**/examples/looks.html", lambda r: r.fulfill(response=(a := r.fetch()), body=a.text().replace("../dist/skins/{}.css", skins).replace('<script src="../dist/hn-foundation.js" data-hn-auto', (BOOT % skins if boot else "") + '<script src="../dist/hn-foundation.js" data-hn-auto', 1)))


@pytest.mark.parametrize("boot", [False, True])
@pytest.mark.parametrize("answer", ANSWERS)
def test_an_answer_that_is_not_the_look_changes_nothing(product, page, answer, boot):
    """Whatever comes instead of the file: the page, the stored choice and the next visit are as they were, at once and not after a time limit."""
    tags(page, boot); page.route("**/skins/arena.css", lambda r: r.fulfill(**ANSWERS[answer]) if ANSWERS[answer] else r.abort("connectionclosed"))
    p = product(); before = p.evaluate(STATE)
    assert p.evaluate("HN.setDesign('arena')") is False and p.evaluate(STATE) == before and p.evaluate("localStorage.getItem('sample-looks.design')") is None
    p.evaluate("localStorage.setItem('sample-looks.design', 'arena')")
    for _ in range(3):
        p.reload(); p.wait_for_selector(".hn-page h1"); p.wait_for_load_state("load"); p.wait_for_function("() => !document.documentElement.dataset.skin", timeout=2000)
        assert p.evaluate(STATE) == before and p.evaluate("localStorage.getItem('sample-looks.design')") == "arena"
    page.unroute("**/skins/arena.css"); assert p.evaluate("HN.setDesign('arena')") and p.evaluate(STATE)["skin"] == "arena"          # the file is back
    page.problems[:] = [x for x in page.problems if "arena.css" not in x and "Failed to load resource" not in x and "MIME" not in x]


@pytest.mark.parametrize("boot", [False, True])
def test_a_product_with_nothing_to_add_to_a_look(product, page, boot):
    """Two addresses, the second file holds only a comment: a good answer. One that is missing is not."""
    tags(page, boot, "../dist/skins/{}.css ../own/{}.css"); page.route("**/own/*.css", lambda r: r.fulfill(status=200, content_type="text/css", body="/* nothing yet */"))
    p = product(); assert p.evaluate("HN.setDesign('dense')"); want = {"design": "classic", "skin": "dense", "theme": "light", "files": ["dense", "dense"], "now": "dense"}
    assert p.evaluate(STATE) == want
    p.reload(); p.wait_for_selector(".hn-page h1"); p.wait_for_load_state("load"); assert p.evaluate(STATE) == want
    page.unroute("**/own/*.css"); assert p.evaluate("HN.setDesign('arena')") is False and p.evaluate(STATE) == want
    page.problems[:] = [x for x in page.problems if "own/arena.css" not in x and "404" not in x]


def test_a_file_that_never_comes_is_given_up(product, page):
    p = product("classic"); page.route("**/skins/arena.css", lambda r: None); page.clock.install(); before = p.evaluate(STATE)
    p.evaluate("() => { window.said = null; HN.setDesign('arena').then(x => { window.said = x; }); }"); page.clock.run_for(4900); assert p.evaluate("said") is None
    page.clock.run_for(200); assert p.evaluate("said") is False and p.evaluate(STATE) == before
    page.problems[:] = [x for x in page.problems if "arena.css" not in x]


def test_the_newest_choice_of_two_tabs_counts(product, page, url):
    p = product(); held = []; page.route("**/skins/arena.css", lambda r: held.append(r)); other = p.context.new_page(); other.goto(f"{url}/examples/looks.html"); other.wait_for_selector(".hn-page h1")
    p.evaluate("() => { window.first = HN.setDesign('arena'); }"); p.wait_for_function("() => document.querySelector('link[data-hn-skin]')")
    other.evaluate("HN.setDesign('classic')"); p.wait_for_function("() => HN.getDesign() === 'classic'")
    while not held:
        p.wait_for_timeout(20)
    held[0].continue_(); p.evaluate("first"); p.wait_for_timeout(50)
    for x in (p, other):
        assert x.evaluate(STATE) == {"design": "classic", "theme": "light", "files": [], "now": "classic"}
    page.unroute("**/skins/arena.css"); page.route("**/skins/dense.css", lambda r: r.fulfill(status=404, body=""))          # missing in this tab, chosen in the other; and later there again
    other.evaluate("HN.setDesign('dense')"); p.wait_for_function("() => performance.getEntriesByType('resource').some(e => e.name.includes('dense.css')) && !document.querySelector('link[data-hn-skin]')"); assert "skin" not in p.evaluate(STATE)
    page.unroute("**/skins/dense.css"); other.evaluate("HN.setDesign('ember')"); p.wait_for_function("() => HN.getDesign() === 'ember'"); other.evaluate("HN.setDesign('dense')"); p.wait_for_function("() => document.documentElement.dataset.skin === 'dense'")
    other.close(); page.problems[:] = [x for x in page.problems if "404" not in x and "dense.css" not in x]


def test_a_tab_whose_storage_was_full_follows_the_others_again(product, page, url):
    p = product("classic"); other = p.context.new_page(); other.goto(f"{url}/examples/looks.html"); other.wait_for_selector(".hn-page h1")
    p.evaluate("() => { const set = Storage.prototype.setItem; Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError'); }; HN.setDesign('ember'); HN.setTheme('dark'); Storage.prototype.setItem = set; }"); assert p.evaluate(STATE)["theme"] == "dark"
    other.evaluate("HN.setTheme('dark'); HN.setTheme('light'); HN.setDesign('ember'); HN.setDesign('classic')")
    p.wait_for_function("() => HN.getTheme() === 'light' && HN.getDesign() === 'classic' && document.documentElement.dataset.theme === 'light'", timeout=3000); other.close()


def test_a_page_that_was_busy_too_long_still_gets_its_look(product, page):
    """The time limit is for a file that does not come. After a long script the timer is due and the file is there: the file counts."""
    held = []; p = product("classic"); page.route("**/skins/dense.css", lambda r: held.append(r)); page.clock.install()
    p.evaluate("() => { window.said = null; HN.setDesign('dense').then(x => { window.said = x; }); }")
    while not held:
        p.wait_for_timeout(20)
    page.clock.fast_forward(5600); assert p.evaluate("said") is None          # one jump, as after 5.6 s of work: what was due runs once
    held[0].continue_()
    for _ in range(100):
        if p.evaluate("said") is not None:
            break
        p.wait_for_timeout(20)
    assert p.evaluate("said") is True and p.evaluate(STATE)["skin"] == "dense"


def test_an_attribute_of_the_products_own_and_a_full_storage(product, page, url):
    page.goto(url + "/tests/harness.html"); page.evaluate("() => { document.documentElement.dataset.skin = 'blue'; HN.initLook({ prefix: 't' }); HN.setDesign('classic'); HN.toggleTheme(); }")
    assert page.evaluate("document.documentElement.dataset.skin") == "blue"          # since 1.3.0 the foundation uses this name too, for its own two values
    p = product("classic"); p.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError'); }; }")
    assert p.evaluate("HN.setDesign('arena')") and p.evaluate(STATE)["skin"] == "arena" and p.evaluate("HN.setTheme('dark'), HN.getTheme()") == "dark"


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
    page.route("**/skins/*.css", lambda r: (time.sleep(.4), r.continue_())); tags(page, boot)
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


MENU = {"개요": ["대시보드", "AI 탑승 센터"], "정책": ["방화벽 정책", "주소 객체", "NAT", "QoS"], "네트워크": ["네트워크 토폴로지", "실습 랩", "라우팅"], "Tools": ["Packet flow simulator", "Packet capture", "CLI console", "Ruleset viewer"], "System": ["Configuration", "Security & Trust", "Engines", "Network packet troubleshooting assistant"]}
SHELL = """async menu => { await document.fonts.load('400 13px "Pretendard Variable"', '가a'); window.sh = HN.createShell(document.getElementById('app'), { brand: { family: 'HackNyang', name: 'DAC' }, active: '0-0', storagePrefix: 't', target: { name: 'db-prod-01', note: 'PostgreSQL 18', onOpen() {} }, search: { label: 'Search or go to', shortcut: 'k', onOpen() {} }, user: { name: 'admin', onLogout() {} },
    nav: Object.entries(menu).map(([label, items], i) => ({ id: 's' + i, label, icon: 'server', items: items.map((t, k) => ({ id: i + '-' + k, label: t, href: '#/' + i + k })) })), actions: [HN.h('button.hn-btn', 'Uncommitted changes'), HN.h('button.hn-btn.primary', 'Run a health check')] });
  Object.values(menu).forEach((items, i) => items.forEach((t, k) => (i + k) % 3 === 1 && sh.setBadge(i + '-' + k, 128))); }"""


def test_names_and_counts_of_the_menu_are_whole(page, url):
    """dense puts the menu in two columns: a name that is longer takes a line of its own, and nothing is cut or scrolls sideways."""
    page.set_viewport_size({"width": 1440, "height": 900}); page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    assert page.evaluate("() => { HN.initLook({ prefix: 't', skins: '/dist/skins/{}.css' }); return HN.setDesign('dense'); }"); page.evaluate(SHELL, MENU); page.wait_for_timeout(80)
    cut = page.evaluate("""() => { const n = document.querySelector('.hn-nav'), edge = n.getBoundingClientRect().right, out = n.scrollWidth > n.clientWidth ? ['the menu scrolls sideways'] : [];
      for (const a of document.querySelectorAll('.hn-nsec-l a')) { const l = a.querySelector('.lbl'), c = a.querySelector('.hn-count').getBoundingClientRect(); if (l.scrollWidth > l.clientWidth && l.textContent.length < 25) out.push(l.textContent); if (c.width && c.right > Math.min(edge, a.getBoundingClientRect().right) + .5) out.push('count of ' + l.textContent); } return out; }""")
    assert cut == [] and page.evaluate("[...document.querySelectorAll('.hn-nsec-l a')].filter((a, i, all) => all[i + 1]?.offsetTop === a.offsetTop).length") >= 3          # still in two columns


@pytest.mark.parametrize("skin", OF)
def test_the_way_out_of_a_look_is_always_in_the_window(page, url, skin):
    """The button of the look picker beside a target, the search and two actions with long names."""
    page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    assert page.evaluate("s => { HN.initLook({ prefix: 't', skins: '/dist/skins/{}.css' }); return HN.setDesign(s); }", skin); page.evaluate(SHELL, MENU)
    for width in (320, 390, 700, 860, 861, 880, 920, 1000, 1100, 1179, 1180, 1240, 1440):
        page.set_viewport_size({"width": width, "height": 800}); page.wait_for_timeout(40)
        at = page.evaluate("[...document.querySelectorAll('.hn-topbar button')].filter(b => b.checkVisibility()).map(b => b.getBoundingClientRect()).filter(r => r.right > innerWidth || r.left < 0 || r.bottom > document.querySelector('.hn-topbar').getBoundingClientRect().bottom + 1).length")
        assert at == 0 and page.locator(".hn-topbar button[aria-haspopup=dialog]").is_visible(), width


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


NUMBERS = [["128", ""], ["12.5K", ""], ["1,204", "건"], ["98.7", "Mbps"], ["정상", ""], ["동기화됨", ""], ["연결 끊김", ""], ["128시간 5분", ""], ["Synced", ""], ["1,234,567", "건"], ["10.0.0.128", ""], ["비활성화되어있음", ""],
           ["Connected", ""], ["Synchronized", ""], ["Not configured", ""], ["PostgreSQL 18.1", ""], ["1,204", "req/s"], ["12.5K", "queries/s"], ["99,999", "connections"], ["1,234,567", "connections"], ["192.168.111.100", ""], ["정상·주의", ""], ["—", ""]]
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



@pytest.mark.parametrize("look", ["ember", "arena"])
def test_a_number_stays_in_its_cell_at_the_widths_between(page, url, look):
    """The seven widths above missed 4 px in arena with any browser. These are the widths where a sweep of 158 found the most, before 1.3.0 left room for rounded letters."""
    page.set_viewport_size({"width": 1440, "height": 900}); page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    if look in OF:
        page.add_style_tag(url=f"{url}/dist/skins/{look}.css")
    assert page.evaluate(CELLS, [[*NUMBERS, ["1,111", "connections"], ["Mbps", ""]], look, "ember", [249, 704, 792, 886, 893, 1033, 1243]]) == []


OWN = [('[data-design="ember"] .hn-m .hn-m-num { font-size: 48px; }', "fontSize", "48px"), ('[data-design="ember"] .hn-metrics .hn-m-num { font-size: 3rem; }', "fontSize", "48px"), ('[data-design="ember"] .hn-m .hn-m-num { white-space: nowrap; }', "whiteSpace", "nowrap"),
       (".hn-m .hn-m-num { white-space: nowrap; }", "whiteSpace", "nowrap"), (".hn-m .hn-m-num small { display: none; }", "small.display", "none"), (".hn-m-num small { margin-right: 6px; }", "small.marginRight", "6px"), ('[data-design="ember"] .hn-m .hn-m-num small { font-size: 18px; }', "small.fontSize", "18px")]


@pytest.mark.parametrize("own, prop, want", OWN)
def test_what_a_product_wrote_for_its_numbers_still_wins(page, url, own, prop, want):
    """Each rule won with 1.2.0, loaded after the foundation. 1.3.0 divides the room between number and unit without outweighing them."""
    page.set_viewport_size({"width": 1440, "height": 900}); page.goto(url + "/tests/harness.html")
    got = page.evaluate("""([own, prop]) => { const s = new CSSStyleSheet(); s.replaceSync(own); document.adoptedStyleSheets = [s]; document.documentElement.dataset.design = 'ember'; const m = HN.metrics([['a', '건'], ['b', 'ms']].map(([id, unit]) => ({ id, label: id, kind: 'value', unit }))), box = HN.h('div', m.el); box.style.width = '860px'; document.body.replaceChildren(box); m.set('a', { value: 1204 }); m.set('b', { value: 12.5 });
      return [...m.el.querySelectorAll(prop.startsWith('small.') ? '.hn-m-num small' : '.hn-m-num')].map(e => getComputedStyle(e)[prop.split('.').pop()]); }""", [own, prop])
    assert got == [want, want]


def test_a_long_number_written_by_hand_keeps_its_size(page, url):
    """HADS markup without js/hn-status.js: nobody calculated its width, so it has the size of 1.2.0."""
    page.set_viewport_size({"width": 1440, "height": 900}); page.goto(url + "/tests/harness.html")
    assert page.evaluate("""() => { document.documentElement.dataset.design = 'ember'; document.body.innerHTML = '<div><div class="hn-metrics"><div class="hn-m"><b class="hn-m-num long">37시간 40분</b></div><div class="hn-m"><b class="hn-m-num">128</b></div></div></div>'; document.body.firstChild.style.width = '240px'; return [...document.querySelectorAll('.hn-m-num')].map(e => getComputedStyle(e).fontSize); }""") == ["30px", "64px"]


@pytest.mark.parametrize("look", ["ember", *OF])
def test_a_long_unit_does_not_take_the_place_of_the_number(page, url, look):
    """A narrow card of a product's own grid: the unit goes below or stays small, the number stays large enough to read and neither leaves the card."""
    page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    if look in OF:
        page.add_style_tag(url=f"{url}/dist/skins/{look}.css")
    small = page.evaluate("""async ([look, base]) => { const d = document.documentElement.dataset, out = []; d.design = base; if (look !== base) d.skin = look; await document.fonts.load('800 38px "Pretendard Variable"', '가1');
      for (let W = 150; W <= 330; W += 10) for (const [value, unit] of [[128, 'connections'], [42, 'sessions'], ['12.5K', 'queries/s'], [98.7, 'Mbps'], [12, 'packets/s'], [3, '개 항목'], ['정상', '']]) {
        const m = HN.metrics([{ id: 'a', label: '이름', kind: 'value', unit }]), box = HN.h('div', m.el); box.style.width = W + 'px'; document.body.replaceChildren(box); m.set('a', { value, state: 'ok' });
        const n = m.el.querySelector('.hn-m-num'), r = document.createRange(), size = parseFloat(getComputedStyle(n).fontSize), unitSize = unit ? parseFloat(getComputedStyle(n.querySelector('small')).fontSize) : 99; r.selectNodeContents(n);
        if (size < (base === 'ember' && look === base ? 40 : 20) || unitSize < 11 || r.getBoundingClientRect().right > box.getBoundingClientRect().right) out.push([W, value + unit, size, unitSize]); }
      return out; }""", [look, OF.get(look, look)])
    assert small == []


def test_what_a_number_needs_is_known_from_the_font(pw, url):
    """js/hn-status.js calculates the width of a text instead of measuring the page. The table must be the font's: too narrow breaks a word in two, too wide moves numbers that had room.
    A browser without hinting: with it every letter is rounded to whole pixels, and this would compare the table with the machine and not with the font."""
    chromium = pw.chromium.launch(args=["--font-render-hinting=none"]); page = chromium.new_page(); page.problems = []; watch(page)
    page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    off = page.evaluate("""async () => { await document.fonts.load('400 100px "Pretendard Variable"', '가a'); const c = document.createElement('canvas').getContext('2d'), m = HN.metrics([{ id: 'a', label: 'a', kind: 'value' }]), out = []; c.font = '400 100px "Pretendard Variable"';
      for (const x of [...Array.from({ length: 94 }, (_, i) => String.fromCharCode(33 + i)).filter(x => !/\\d/.test(x)), '가', '힣', '·']) { m.set('a', { value: x }); const d = parseFloat(m.el.firstChild.style.getPropertyValue('--hn-num-em')) + .055 - c.measureText(x).width / 100; if (Math.abs(d) > .011) out.push([x, d]); } return out; }""")
    chromium.close(); assert off == [] and page.problems == []


def test_words_that_have_room_stay_beside_each_other(page, url):
    """Ember, as with 1.2.0: a word that fits in its cell does not take more, in English too."""
    page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css")
    rows = page.evaluate("""async () => { document.documentElement.dataset.design = 'ember'; await document.fonts.load('400 38px "Pretendard Variable"', '가1'); return [['Connected', 880], ['Degraded', 880], ['Running', 880], ['동기화됨', 1000], ['12.5K', 1000]].map(([w, W]) => { const m = HN.metrics([0, 1, 2, 3].map(i => ({ id: 'm' + i, label: '이름', kind: 'value' }))), box = HN.h('div', m.el);
      box.style.width = W + 'px'; document.body.replaceChildren(box); [w, 11, 12, 13].forEach((value, i) => m.set('m' + i, { value, state: 'ok' })); return new Set([...m.el.children].map(e => e.offsetTop)).size; }); }""")
    assert rows == [1, 1, 1, 1, 1]


def test_a_long_label_does_not_run_under_the_ring(page, url):
    page.goto(url + "/tests/harness.html"); page.add_style_tag(url=url + "/dist/hn-fonts.css"); assert page.evaluate("() => { HN.initLook({ prefix: 't', skins: '/dist/skins/{}.css' }); return HN.setDesign('dense'); }")
    over = page.evaluate("""async () => { await document.fonts.load('400 12px "Pretendard Variable"', '가a'); const m = HN.metrics(['Connection pool usage (primary)', '데이터베이스 연결 사용률 (최근 5분)', 'CPU'].map((label, i) => ({ id: 'm' + i, label, kind: 'usage' }))), box = HN.h('div', m.el); box.style.width = '700px'; document.body.replaceChildren(box); [1, 2, 3].forEach((v, i) => m.set('m' + i, { value: v }));
      return [...m.el.children].map(e => { const r = document.createRange(); r.selectNodeContents(e.querySelector('.label')); return Math.round(r.getBoundingClientRect().right - e.querySelector('.hn-gauge').getBoundingClientRect().left); }).filter(x => x > 0); }""")
    assert over == []
