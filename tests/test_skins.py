"""Looks that are a stylesheet of their own (js/hn-look.js SKINS): offered only when a product says where the files are, loaded only when chosen, one at a time."""
import pytest
from conftest import ROOT, stored

OPT = 'data-hn-skins="/dist/skins/{}.css" data-hn-prefix='
STATE = "() => ({ ...document.documentElement.dataset, files: [...document.querySelectorAll('link[data-hn-skin]')].map(l => l.dataset.hnSkin), now: HN.getDesign() })"
OF = {"arena": "ember", "dense": "classic"}


@pytest.fixture
def product(page, url):
    """Product A of the examples with one attribute more on its script tags."""
    def html(route):
        r = route.fetch(); route.fulfill(response=r, body=r.text().replace("data-hn-prefix=", OPT))
    page.route("**/examples/product-a.html*", html)

    def go(design=None, theme="light", at="#/dashboard"):
        if design:
            stored(page, "sample-a", design, theme)
        page.goto(f"{url}/examples/product-a.html{at}"); page.wait_for_selector(".hn-page h1"); page.wait_for_load_state("load")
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
    assert p.evaluate(STATE) == before and p.evaluate("localStorage.getItem('sample-a.design')") == "classic"
    p.evaluate("localStorage.setItem('sample-a.design', 'arena')"); p.reload(); p.wait_for_function("() => !document.documentElement.dataset.skin")      # chosen earlier, gone now: the layout under it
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
