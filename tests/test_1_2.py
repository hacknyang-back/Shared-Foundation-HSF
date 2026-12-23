"""What looking at 1.2.0-rc.1 in a browser found, and what an independent review of rc.2 found (docs/VERIFICATION.md). Some cases guard what was
right: pages without data-design, a top bar with room, Ember's fly-outs."""
import pytest
from conftest import ROOT, stored
from test_browser import harness

EX = (ROOT / "examples").as_uri()
PARTS = """() => { const h = HN.h, box = h('div', h('button.hn-btn', 'a'), h('button.hn-btn.sm', 'a'), h('div.hn-seg', h('button', 'a')), h('div.hn-crumbs', h('button', 'a')), h('div.hn-panel.hn-metric', h('div.value', '1', h('small', '%')), h('div.foot', 'a')),
    h('span.hn-badge', 'a'), h('span.hn-chip', 'a'), h('span.hn-kbd', 'a'), h('table.hn-table', h('tr', h('th', 'a'), h('td', 'a')))); document.body.append(box);
    return [...box.querySelectorAll('*')].map(e => [e.className || e.tagName, parseFloat(getComputedStyle(e).fontSize)]).filter(([, s]) => s % 1 || s < 12).map(([n]) => n); }"""


@pytest.mark.parametrize("design", ["ember", "classic", None])
def test_type_has_no_half_pixels_in_either_layout(page, url, design):
    page.goto(url + "/tests/harness.html"); page.evaluate("d => { if (d) document.documentElement.dataset.design = d; else delete document.documentElement.dataset.design; }", design)
    odd = page.evaluate(PARTS)
    assert odd == [] if design else "hn-btn sm" in odd                          # guard: a page without data-design (HADS 1.0.0) keeps its steps


def test_classic_state_marks_have_no_outline(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { HN.setDesign('classic'); const line = c => { const e = HN.h('span.' + c, 'a'); document.body.append(e); return getComputedStyle(e).borderTopColor; }; return ['hn-badge', 'hn-badge.ok', 'hn-badge.warn', 'hn-badge.err', 'hn-chip', 'hn-prov'].map(line); }""")
    assert r[:5] == ["rgba(0, 0, 0, 0)"] * 5 and r[5] != r[0]                   # the source chip keeps its outline: it has a meaning


def test_words_under_a_metric_break_between_words(page):
    page.set_viewport_size({"width": 320, "height": 800}); stored(page, "sample-a", "ember", "light"); page.goto(EX + "/product-a.html"); page.wait_for_selector(".hn-metrics [data-state=warn]")
    r = page.evaluate("""() => { const t = [...document.querySelectorAll('.hn-m .foot')].at(-1).firstChild, s = t.data, top = i => { const r = document.createRange(); r.setStart(t, i); r.setEnd(t, i + 1); return r.getBoundingClientRect().top; };
      const lines = [...s].map((_, i) => i).filter(i => i && s[i] !== ' ' && s[i - 1] !== ' ' && top(i) > top(i - 1) + 4); return [s.length > 15, lines.map(i => s.slice(0, i))]; }""")
    assert r == [True, []]


@pytest.mark.parametrize("width", [320, 390])
@pytest.mark.parametrize("design", ["ember", "classic"])
@pytest.mark.parametrize("path,prefix", [("product-a.html", "sample-a"), ("reference-js/index.html", "ref-js")])
def test_phone_top_bar_names_page_and_target_and_leaves_room_for_the_focus_ring(page, design, width, path, prefix):
    page.set_viewport_size({"width": width, "height": 800}); stored(page, prefix, design, "light")
    for pg, name in (("dashboard", "대시보드"), ("nodes", "노드")):
        page.goto("about:blank"); page.goto(f"{EX}/{path}#/{pg}"); page.wait_for_selector(".hn-page h1")
        r = page.evaluate("""() => { const b = document.querySelector('.hn-crumb b'), at = [...document.querySelectorAll('.hn-topbar button')].map(e => e.getBoundingClientRect()).filter(r => r.width);
          return [b.textContent, [b, document.querySelector('.hn-target b')].every(e => e.scrollWidth <= e.clientWidth), Math.min(...at.map(r => r.top)) >= 4, Math.max(...at.map(r => r.right)) <= innerWidth - 4]; }""")
        assert r == [name, True, True, True], pg


@pytest.mark.parametrize("design,width", [("classic", 1200), ("classic", 390), ("ember", 390), ("ember", 1200)])      # ember 1200: a guard, its fly-outs were right
def test_focus_ring_in_the_menu_is_whole(page, url, design, width):
    page.set_viewport_size({"width": width, "height": 800}); harness(page, url, design=design)
    if width < 860:
        page.click(".hn-menu-btn")
    page.keyboard.press("Tab")
    page.focus(".hn-nav [data-rail=one]" if design == "ember" and width > 860 else ".hn-nsec-l a[data-id=b]")
    cut = page.evaluate("""() => { const e = document.activeElement, s = getComputedStyle(e), o = parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset), r = e.getBoundingClientRect(), n = document.querySelector('.hn-nav').getBoundingClientRect();
      return [s.outlineStyle, r.left - o >= n.left && r.right + o <= n.right]; }""")
    assert cut == ["solid", True]


def test_chart_legend_keeps_its_colours_in_high_contrast(chromium):
    ctx = chromium.new_context(forced_colors="active"); p = ctx.new_page(); p.goto(EX + "/product-a.html"); p.wait_for_selector(".ex-legend i")
    assert len(set(p.eval_on_selector_all(".ex-legend i", "a => a.map(e => getComputedStyle(e).backgroundColor)"))) == 2; ctx.close()


@pytest.mark.parametrize("design", ["ember", "classic"])
def test_open_drawer_is_the_only_place_tab_goes(page, design):
    """The page behind it is inert, so the skip link had nowhere to lead; Escape there closed the drawer and left the focus behind."""
    page.set_viewport_size({"width": 320, "height": 720}); stored(page, "sample-a", design, "light"); page.goto(EX + "/product-a.html"); page.wait_for_selector(".hn-metrics [data-state=warn]"); page.click(".hn-menu-btn")
    where = "(e => e === document.body ? 'browser' : e.closest('.hn-side') ? 'menu' : e.className)(document.activeElement)"
    seen = []
    for _ in range(24):
        page.keyboard.press("Tab"); seen.append(page.evaluate(where))
    assert set(seen) <= {"menu", "browser"} and seen[-1] == "menu"
    page.keyboard.press("Escape"); assert page.evaluate("document.activeElement.classList.contains('hn-menu-btn')")
    page.keyboard.press("Shift+Tab"); assert page.evaluate("document.activeElement.className") == "hn-skip"          # closed: the link is back


def test_metrics_of_one_card_are_divided_in_high_contrast(chromium):
    """The dividing line is a shadow, and forced colours drop shadows. In 1.1.0 every metric had a border of its own."""
    for forced, width in (("active", "1px"), ("none", "0px")):
        ctx = chromium.new_context(forced_colors=forced); p = ctx.new_page(); stored(p, "sample-a", "classic", "light"); p.goto(EX + "/product-a.html"); p.wait_for_selector(".hn-metrics [data-state=warn]")
        assert p.eval_on_selector_all(".hn-metric", "a => a.map(e => getComputedStyle(e).borderLeftWidth)") == [width] * 3; ctx.close()


# ── found by the review of rc.2 ──────────────────────────────────────────────
SLAB = """([design, theme]) => { HN.setDesign(design); HN.setTheme(theme); const h = HN.h;
  const body = h('div.hn-panel-body', h('button.hn-btn', 'a'), h('button.hn-btn.primary', 'a'), h('button.hn-btn.ghost', 'a'), h('button.hn-btn.danger', 'a'), h('span.hn-badge', 'a'), h('span.hn-badge.err', 'a'), h('span.hn-chip', 'a'),
    h('input.hn-input', { value: 'a' }), h('div.hn-seg', h('button', { 'aria-pressed': 'true' }, 'a'), h('button', 'a')), HN.block('empty', { title: 'a' }));
  document.body.replaceChildren(h('section.hn-panel.hn-slab', body));
  const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), over = (s, b) => { for (const f of [b, s]) { c.fillStyle = f; c.fillRect(0, 0, 1, 1); } return `rgb(${[...c.getImageData(0, 0, 1, 1).data].slice(0, 3)})`; };
  const lum = s => s.match(/\\d+/g).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
  const ground = e => { let b = '#fff'; const up = []; for (; e; e = e.parentElement) up.unshift(e); for (const x of up) b = over(getComputedStyle(x).backgroundColor, b); return b; };
  return [...body.querySelectorAll('button, .hn-badge, .hn-chip, input, .hn-block > .hn-i')].map(e => { const b = ground(e), [x, y] = [lum(b), lum(over(getComputedStyle(e).color, b))].sort((p, q) => q - p); return [e.getAttribute('class') || 'segment', (x + .05) / (y + .05)]; }).filter(r => r[1] < 4.5); }"""


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("design", ["ember", "classic"])
def test_controls_on_the_dark_card_can_be_read(page, url, design, theme):
    page.goto(url + "/tests/harness.html")
    assert page.evaluate(SLAB, [design, theme]) == []


def test_css_of_the_product_wins_over_classic(page, url):
    """The selectors a product would write, no heavier than what won in 1.1.0."""
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { HN.setDesign('classic'); const h = HN.h, box = h('div.x-page');
      const own = new CSSStyleSheet(); document.adoptedStyleSheets = [own];
      own.replaceSync('.hn-panel-body { padding: 0 } .x-page .hn-table td { border-bottom: 2px solid } .hn-metric { padding: 4px; min-height: 50px; border: 2px solid } .hn-input { border-color: rgb(1, 2, 3) }');
      box.append(h('section.hn-panel', h('div.hn-panel-body', 'map')), h('table.hn-table', h('tbody', h('tr', h('td', 'a')))), h('div.hn-panel.hn-metric.hn-m', 'a')); document.body.append(box);
      const s = q => getComputedStyle(box.querySelector(q)), m = s('.hn-metric'); return [s('.hn-panel-body').paddingTop, s('td').borderBottomWidth, m.paddingTop, m.minHeight, m.borderTopWidth]; }""")
    assert r == ["0px", "2px", "4px", "50px", "2px"]


def test_a_card_body_keeps_its_distance_from_what_is_above(page, url):
    page.goto(url + "/tests/harness.html")
    assert page.evaluate("""() => { HN.setDesign('classic'); const h = HN.h; return ['div.hn-panel-head', 'div.hn-tabs', null].map(above => { const b = h('div.hn-panel-body', 'a'); document.body.append(h('section.hn-panel', above && h(above, 'a'), b)); return getComputedStyle(b).paddingTop; }); }""") == ["4px", "20px", "20px"]


def test_the_focus_differs_from_the_mark_of_the_current_page_in_high_contrast(chromium):
    ctx = chromium.new_context(forced_colors="active", viewport={"width": 1200, "height": 800}); p = ctx.new_page(); stored(p, "sample-a", "classic", "light"); p.goto(EX + "/product-a.html"); p.wait_for_selector(".hn-nsec-l [aria-current]")
    look = "() => { const s = getComputedStyle(document.querySelector('.hn-nsec-l [aria-current]')); return [s.outlineStyle, s.outlineWidth]; }"
    before = p.evaluate(look); p.keyboard.press("Tab"); p.focus(".hn-nsec-l [aria-current]")
    assert (before, p.evaluate(look)) == (["solid", "2px"], ["double", "4px"]); ctx.close()


def test_text_from_data_never_becomes_code(page, url):
    page.goto(url + "/tests/harness.html")
    r = page.evaluate("""() => { const h = HN.h, run = 'window.hit = 1', a = h('a', { href: ' java\\nscript:window.hit=1' }, 'a'), csv = h('a', { href: 'data:text/csv,a', download: 'a.csv' }, 'a'); let ok = 0;
      const all = [h('button', { onclick: run }), h('button', { onClick: run }), h('button', { ONCLICK: run }), h('button', { onclick: () => ok++ }), a]; document.body.append(...all, HN.block('error', { action: { label: 'a', run } })); all.forEach(e => e.click()); document.querySelector('.hn-block .hn-btn').click();
      return [window.hit ?? null, ok, a.hasAttribute('href'), csv.getAttribute('href')]; }""")
    assert r == [None, 1, False, "data:text/csv,a"]
