"""The two reference products (plain JavaScript and React) do the same things, checked by the same tests. The React one needs its build:
   cd examples/reference-react && npm ci && npm run build && npm run build:dev      (without it those tests are skipped, and said so)"""
import re
import subprocess

import pytest
from conftest import ROOT, watch
from test_1_1 import COUNT
from test_browser import HIDE

REACT = ROOT / "examples/reference-react"
KINDS = ["js", "react", "react-dev"]                              # react-dev: the development build, where StrictMode runs every effect twice


@pytest.fixture(params=KINDS)
def ref(request, page, url):
    kind = request.param
    if kind != "js" and not (REACT / ("build-dev" if kind == "react-dev" else "build") / "main.js").exists():
        pytest.skip("examples/reference-react is not built (npm ci && npm run build && npm run build:dev)")
    if kind == "react-dev":
        page.route(re.compile(r"/reference-react/build/"), lambda r: r.continue_(url=r.request.url.replace("/build/", "/build-dev/")))
    page.kind = kind
    page.at = f"{url}/examples/reference-{kind[:5].rstrip('-')}/index.html"
    page.link = lambda p: (f"#/{p}" if kind == "js" else f"?page={p}")
    return page


def open_(p, where="dashboard"):
    p.goto(p.at + p.link(where)); p.wait_for_selector(".hn-page h1, .hn-block")


def h1(p, text):
    p.wait_for_function("t => document.querySelector('.hn-page h1')?.textContent === t", arg=text)


def test_first_screen(ref):
    said = []; ref.on("console", lambda m: "[hn" in m.text and said.append(m.text)); open_(ref)
    ref.wait_for_selector(".hn-metrics [data-state=warn]")                        # the disk: 81 %
    assert ref.evaluate("[document.querySelectorAll('.hn-shell').length, document.querySelectorAll('main').length, document.querySelectorAll('.hn-metric, .hn-m').length > 0, document.title.length > 3]") == [1, 1, True, True]
    assert ref.locator(".hn-pills [aria-current=page], .hn-nav [aria-current=page]").count() >= 1
    assert ref.locator("[data-count=jobs]").first.text_content() == "3"
    assert said == []; r = ref.evaluate("reference.HN.startupReport()"); assert {"data", "interactive"} <= set(r["marks"])


def test_walk_with_the_menu_the_pills_and_the_browser(ref):
    open_(ref); ref.evaluate("() => { window.same = true; }")
    ref.click(".hn-pills a[data-id=states]"); h1(ref, "상태 표현"); assert ref.locator(".hn-block").count() == 3
    ref.hover("[data-rail=work]"); ref.click(".hn-nav a[data-id=jobs]"); h1(ref, "작업"); assert ref.locator("td").first.text_content() == "작업-1"
    ref.go_back(); h1(ref, "상태 표현"); ref.go_back(); h1(ref, "대시보드"); ref.go_forward(); h1(ref, "상태 표현")
    ref.keyboard.press("Control+k"); h1(ref, "노드")
    assert ref.evaluate("window.same") is True and ref.locator(".hn-pills a[aria-current=page]").get_attribute("data-id") == "nodes"           # never a page load
    ref.goto("about:blank"); open_(ref, "nowhere"); assert ref.locator(".hn-block").text_content() == "없는 화면입니다"


def test_language(ref):
    open_(ref); ref.click("#lang [lang=en]"); h1(ref, "Dashboard")
    assert ref.evaluate("[document.documentElement.lang, document.querySelector('.hn-skip').textContent, document.querySelector('.hn-wordmark').textContent.endsWith('example'), document.activeElement.lang, document.title.startsWith('Dashboard')]") == ["en", "Skip to content", True, "en", True]
    ref.wait_for_selector(".hn-metrics [data-state=warn]"); assert "Caution" in ref.locator(".hn-metrics").text_content() and not re.search("[가-힣]", ref.locator(".hn-shell").inner_text().replace("한국어", ""))
    ref.reload(); h1(ref, "Dashboard"); ref.click("#lang [lang=ko]"); h1(ref, "대시보드"); assert ref.evaluate("document.querySelector('.hn-skip').textContent") == "본문으로 건너뛰기"


def test_look(ref):
    open_(ref, "settings"); now = lambda: ref.evaluate("[document.documentElement.dataset.design, document.documentElement.dataset.theme, document.querySelector('[data-choice][aria-pressed=true]').dataset.choice]")
    assert now() == ["ember", "light", "system"]
    ref.click("[data-choice=dark]"); ref.wait_for_function("() => document.querySelector('[data-choice=dark]').getAttribute('aria-pressed') === 'true'"); assert now() == ["ember", "dark", "dark"]
    ref.click("button[aria-haspopup=dialog]"); ref.click(".hn-pop [data-look=classic]"); ref.click(".hn-pop [data-look=system]"); ref.wait_for_function("() => document.querySelector('[data-choice=system]').getAttribute('aria-pressed') === 'true'")
    ref.emulate_media(color_scheme="dark"); ref.wait_for_function("() => document.documentElement.dataset.theme === 'dark'"); assert now() == ["classic", "dark", "system"]
    ref.reload(); ref.wait_for_selector("[data-choice]"); assert now() == ["classic", "dark", "system"]


def test_broken_connection_and_honest_results(ref):
    open_(ref); ref.wait_for_selector(".hn-fresh[data-state=live]"); ref.on("dialog", lambda d: d.accept())
    ref.click("#restart"); ref.wait_for_selector(".hn-result[data-status=success]"); assert "running" in ref.locator(".hn-result").text_content()
    ref.click("#broken"); ref.wait_for_selector(".hn-fresh[data-state=error], .hn-fresh[data-state=stale]", timeout=5000)
    ref.click("#restart"); ref.wait_for_selector(".hn-result[data-status=failed]"); assert "connection lost" in ref.locator(".hn-result").text_content()
    ref.click("#broken"); ref.wait_for_selector(".hn-fresh[data-state=live]", timeout=5000)


def test_nothing_runs_in_a_hidden_tab_and_little_at_the_return(ref):
    ref.clock.install(); open_(ref); ref.clock.run_for(3000); ref.evaluate(HIDE, True); ref.clock.run_for(500)
    before = ref.evaluate("reference.source.calls"); ref.clock.run_for(60000); assert ref.evaluate("reference.source.calls") == before
    ref.evaluate(HIDE, False); ref.clock.run_for(1000); assert ref.evaluate("reference.source.calls") - before == 1


def test_whole_window_and_back(ref):
    open_(ref, "console"); ref.fill("textarea", "한글 abc"); ref.click("#full"); assert not ref.locator(".hn-side").is_visible() and not ref.locator(".hn-topbar").is_visible()
    ref.click("#full"); assert ref.locator(".hn-topbar").is_visible() and ref.input_value("textarea") == "한글 abc"
    ref.click("#full"); ref.keyboard.press("Control+k"); h1(ref, "노드"); assert ref.locator(".hn-topbar").is_visible()          # whoever leaves the page gets the menu back


def test_start_and_end_again_and_again(ref):
    ref.add_init_script(COUNT); open_(ref); cdp = ref.context.new_cdp_session(ref); cdp.send("Performance.enable")

    def rounds(n):
        ref.evaluate("""async n => { const wait = ms => new Promise(r => setTimeout(r, ms)), until = async f => { for (let i = 0; i < 200 && !f(); i++) await wait(5); if (!f()) throw new Error('did not happen'); };
          for (let i = 0; i < n; i++) { reference.end(); await until(() => !document.querySelector('.hn-shell')); if (document.getElementById('root').children.length) throw new Error('something is left'); reference.show(); await until(() => document.querySelector('.hn-shell main .hn-page')); } await wait(100); }""", n)
        for _ in range(3):
            cdp.send("HeapProfiler.collectGarbage")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return m["Nodes"], m["JSEventListeners"], ref.evaluate("live")
    first = rounds(5); last = rounds(25)
    assert last[0] - first[0] <= 60 and last[1] - first[1] <= 4 and last[2] == first[2], (first, last)
    ref.click(".hn-pills a[data-id=states]"); h1(ref, "상태 표현")                  # and it still works


@pytest.mark.parametrize("lang,first", [("ko", 320), ("en", 1440)])
def test_fits(ref, lang, first):
    """Opened at one width, then resized: the layout is CSS only. Korean is opened on the narrowest screen, English on the widest."""
    ref.set_viewport_size({"width": first, "height": 780}); ref.add_init_script(f"for (const k of ['ref-js', 'ref-react']) try {{ localStorage.setItem(k + '.lang', '{lang}'); }} catch {{}}")
    for where in ("dashboard", "states", "nodes"):
        open_(ref, where)
        for width in (320, 390, 820, 1440):
            ref.set_viewport_size({"width": width, "height": 780})
            for design in ("ember", "classic"):
                ref.evaluate("d => reference.HN.setDesign(d)", design)
                r = ref.evaluate("""() => [document.documentElement.scrollWidth <= innerWidth, (m => m.scrollWidth <= m.clientWidth + 1)(document.querySelector('main')), [...document.querySelectorAll('.hn-topbar button')].filter(b => { const r = b.getBoundingClientRect(); return r.width && (r.right > innerWidth + .5 || r.left < 0); }).map(b => b.textContent)]""")
                assert r == [True, True, []], (design, where, width)


def test_plain_page_opens_from_a_file(chromium):
    ctx = chromium.new_context(); p = ctx.new_page(); p.problems = []; watch(p)
    p.goto((ROOT / "examples/reference-js/index.html").as_uri()); p.wait_for_selector(".hn-metrics [data-state=warn]"); assert p.problems == []; ctx.close()


def react(page, url, code):
    """Bundles code (JSX, as if it stood in examples/reference-react/src) and runs it on an empty page."""
    if not (REACT / "node_modules/react-dom").exists():
        pytest.skip("examples/reference-react has no packages (npm ci)")
    js = subprocess.run([str(REACT / "node_modules/.bin/esbuild"), "--bundle", "--jsx=automatic", "--loader=tsx", '--define:process.env.NODE_ENV="development"'], input=code, cwd=REACT / "src", capture_output=True, text=True, check=True).stdout
    page.route("**/case.js", lambda r: r.fulfill(body=js, content_type="text/javascript")); page.goto(url + "/tests/harness.html")
    page.evaluate("() => new Promise(ok => { const s = document.createElement('script'); s.src = '/case.js'; s.onload = ok; document.head.append(s); })"); page.wait_for_selector(".hn-shell")


def test_react_frame_follows_its_props(page, url):
    """Everything given anew on every render, as people write it: nothing is built again, nothing is lost, nothing old stays."""
    react(page, url, """import { StrictMode, useEffect, useState } from 'react'; import { createRoot } from 'react-dom/client'; import { HnShell } from './hn-react';
      function Page({ up }) { useEffect(() => { window.mounts = (window.mounts || 0) + 1; up(n => n + 1); }, []); return <input id="typed" />; }
      function App() { const [, up] = useState(0), [p, set] = useState({ badges: { a: 3, b: 1 }, status: <button id="st">s</button>, target: 'n1', name: 'x', account: null }); window.set = c => set(o => ({ ...o, ...c }));
        return <HnShell brand={{ name: p.name }} nav={[{ id: 's', label: 's', icon: 'home', items: [{ id: 'a', label: 'a', href: '?a' }, { id: 'b', label: 'b', href: '?b' }] }]} active="a" navigate={() => {}} lang="ko" lookPicker={{ system: true }} badges={p.badges} status={p.status} account={p.account} target={{ name: p.target }}><Page up={up} /></HnShell>; }
      createRoot(document.getElementById('app')).render(<StrictMode><App /></StrictMode>);""")
    page.wait_for_selector("#typed"); page.fill("#typed", "typed"); mounts = page.evaluate("mounts"); assert mounts <= 4
    page.evaluate("() => { window.frame = document.querySelector('.hn-shell'); set({ target: 'n2', name: 'y' }); }"); page.wait_for_function("() => document.querySelector('.hn-target b').textContent === 'n2'")
    assert page.evaluate("[mounts, document.querySelector('.hn-shell') === frame, document.getElementById('typed').value, document.querySelector('.hn-wordmark').textContent]") == [mounts, True, "typed", "y"]
    count = "[...document.querySelectorAll('.hn-nsec-l [data-count]')].map(e => e.textContent)"; assert page.evaluate(count) == ["3", "1"]
    page.evaluate("set({ badges: { b: 2 } })"); page.wait_for_timeout(50); assert page.evaluate(count) == ["", "2"]
    page.focus("#st"); page.evaluate("set({ target: 'n3' })"); page.wait_for_timeout(50); assert page.evaluate("document.activeElement.id") == "st"
    foot = "document.querySelector('.hn-side-foot').offsetHeight"; assert page.evaluate(foot) == 0
    page.evaluate("set({ account: 'admin' })"); page.wait_for_timeout(50); assert page.evaluate(foot) > 10 and page.locator(".hn-side-foot").text_content() == "admin"
    page.evaluate("set({ status: false })"); page.wait_for_timeout(50); assert not page.locator(".hn-statusbar").is_visible()
    page.evaluate("set({ status: 'back' })"); page.wait_for_timeout(50); assert page.locator(".hn-statusbar").inner_text() == "back"


def test_react_frame_follows_the_language_alone(page, url):
    """A product whose menu does not depend on the language: the words of the frame itself still have to change."""
    react(page, url, """import { useState } from 'react'; import { createRoot } from 'react-dom/client'; import { HnShell } from './hn-react';
      const brand = { name: 'x' }, nav = [{ id: 'a', label: 'a', icon: 'home', href: '?a' }], target = { name: 'n' }, go = () => {};
      function App() { const [lang, set] = useState('ko'); window.set = l => { document.documentElement.lang = l; set(l); }; return <HnShell brand={brand} nav={nav} target={target} active="a" navigate={go} lang={lang}>page</HnShell>; }
      createRoot(document.getElementById('app')).render(<App />);""")
    words = "[document.querySelector('.hn-skip').textContent, document.querySelector('button[aria-haspopup=dialog]').title]"; before = page.evaluate(words)
    page.evaluate("set('en')"); page.wait_for_timeout(50); after = page.evaluate(words); assert after == ["Skip to content", "Appearance"] and before != after


def test_what_goes_wrong_when_react_gives_its_own_main_away(page, url):
    """Why docs/INTEGRATION.md forbids main: in React. An element that React rendered and the frame moved cannot be removed by React any more."""
    react(page, url, """import { useEffect, useRef } from 'react'; import { createRoot } from 'react-dom/client'; import * as HN from '../../../dist/hn-foundation.esm.js';
      function Old() { const at = useRef(null), main = useRef(null); useEffect(() => { const s = HN.createShell(at.current, { brand: { name: 'x' }, nav: [{ id: 'a', label: 'a', icon: 'home', href: '#/a' }], main: main.current }); return () => s.destroy(); }, []); return <><div ref={at} /><main ref={main}>page</main></>; }
      const root = createRoot(document.getElementById('app'), { onUncaughtError: e => { window.said = String(e); } }); root.render(<Old />); window.end = () => root.render(null);""")
    page.evaluate("end()"); page.wait_for_function("() => window.said"); assert "removeChild" in page.evaluate("said")
