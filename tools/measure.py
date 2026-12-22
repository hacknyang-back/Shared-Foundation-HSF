#!/usr/bin/env python3
"""Compare two copies of this repository on this machine: first paint, layout shift, work in the page, return to the tab, memory, size.

  git worktree add /tmp/hsf-1.0.0 v1.0.0          (or unpack a release)
  python3 tools/measure.py /tmp/hsf-1.0.0 .  [--part load|page] [--runs 7]

The variants alternate, results are medians [min–max]. Compare only numbers of one run: another machine, or this one with other work on it, gives
others. The pages are invented (60 lines of text, 20 menu entries); a product measures itself with tools/audit_page.py."""
from __future__ import annotations

import argparse
import gzip
import http.server
import os
import statistics
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

TEXT = "<main id=page><h1>접수 현황</h1>" + "".join(f"<p>항목 {i} 처리 중인 요청입니다</p>" for i in range(60)) + "</main>"
ADAPTER = "{brand:{name:'x'},active:'1-1',storagePrefix:'t',nav:Array.from({length:5},(_,i)=>({id:'s'+i,label:'구역'+i,icon:'home',items:Array.from({length:4},(_,k)=>({id:i+'-'+k,label:'화면 '+k,href:'#/'+i+k}))}))"
APP = {"page from the server": f"HN.createShell(document.getElementById('app'),{ADAPTER},main:document.getElementById('page')}});HN.mark('interactive')",
       "empty page (SPA)": f"HN.createShell(document.getElementById('app'),{ADAPTER}}}).main.append(...Array.from({{length:60}},(_,i)=>HN.h('p','항목 '+i+' 처리 중인 요청입니다')));HN.mark('interactive')"}
BODY = {"page from the server": TEXT + "<div id=app></div>", "empty page (SPA)": "<div id=app></div>"}
CSS, JS = "<link rel=stylesheet href=/{r}/dist/hn-foundation.css>", "src=/{r}/dist/hn-foundation.js data-hn-auto data-hn-prefix=t"
HEAD, TAIL = f"<script {JS}></script>{CSS}", "<script src=/app{a}.js></script>"
BOOT = f"<script src=/{{r}}/dist/hn-boot.js data-hn-prefix=t></script>{CSS}<script defer {JS}></script><script defer src=/app{{a}}.js></script>"
BOOT_END = f"<script src=/{{r}}/dist/hn-boot.js data-hn-prefix=t></script>{CSS}", f"<script {JS}></script><script src=/app{{a}}.js></script>"
VARIANTS = {"old": ("old", HEAD, TAIL), "new, tags of the old": ("new", HEAD, TAIL), "new, boot + defer": ("new", BOOT, ""), "new, boot + end of body": ("new", *BOOT_END)}
CONDITIONS = {"loopback": (None, 1), "10 Mbit/s, 40 ms": ((10e6 / 8, 40), 1), "loopback, CPU ÷4": (None, 4)}
SHIFT = "new PerformanceObserver(l => { for (const e of l.getEntries()) window.cls = (window.cls || 0) + e.value; }).observe({ type: 'layout-shift', buffered: true });"


def serve(roots: dict[str, Path]) -> str:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            part = self.path.split("?")[0].strip("/").split("/")
            kind, body = "text/html", b""
            if part[0] == "v":
                r, head, tail = list(VARIANTS.values())[int(part[1])]
                body = f"<!DOCTYPE html><html lang=ko><head><meta charset=utf-8><title>t</title>{head}</head><body class=hn>{list(BODY.values())[int(part[2])]}{tail}</body></html>".replace("{r}", r).replace("{a}", part[2]).encode()
            elif part[0].startswith("app"):
                kind, body = "text/javascript", list(APP.values())[int(part[0][3])].encode()
            elif part[0] in roots and ".." not in part and (f := roots[part[0]].joinpath(*part[1:])).is_file():
                kind, body = {".css": "text/css", ".js": "text/javascript", ".html": "text/html"}.get(f.suffix, "application/octet-stream"), f.read_bytes()
            body = gzip.compress(body, 6)
            self.send_response(200)
            for h in (("Content-Type", kind), ("Content-Encoding", "gzip"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")):
                self.send_header(*h)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


def show(values: list[float], digits: int = 0) -> str:
    return f"{statistics.median(values):.{digits}f} [{min(values):.{digits}f}–{max(values):.{digits}f}]"


def load(browser, url: str, runs: int) -> None:
    print("\n| | | first paint, ms | usable, ms | layout shift |\n|---|---|---|---|---|")
    for cond, (net, cpu) in CONDITIONS.items():
        got = {(b, v): [] for b in range(len(BODY)) for v in range(len(VARIANTS))}
        for run in range(runs + 1):
            for b, v in got:
                ctx = browser.new_context(viewport={"width": 1366, "height": 768})
                ctx.add_init_script(SHIFT)
                p = ctx.new_page()
                c = ctx.new_cdp_session(p)
                c.send("Network.enable")
                if net:
                    c.send("Network.emulateNetworkConditions", {"offline": False, "latency": net[1], "downloadThroughput": net[0], "uploadThroughput": net[0]})
                if cpu > 1:
                    c.send("Emulation.setCPUThrottlingRate", {"rate": cpu})
                p.goto(f"{url}/v/{v}/{b}")
                p.wait_for_function("performance.getEntriesByName('first-contentful-paint').length && performance.getEntriesByName('hn:interactive').length")
                p.wait_for_timeout(50)
                if run:                                       # the first round warms the browser up
                    got[b, v].append(p.evaluate("[performance.getEntriesByName('first-contentful-paint')[0].startTime, performance.getEntriesByName('hn:interactive')[0].startTime, window.cls || 0]"))
                ctx.close()
        for (b, v), r in got.items():
            print(f"| {cond} · {list(BODY)[b]} | {list(VARIANTS)[v]} | {show([x[0] for x in r])} | {show([x[1] for x in r])} | {statistics.median(x[2] for x in r):.3f} |")


HIDDEN = "v => { Object.defineProperty(document, 'hidden', { value: v, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); }"
BUILD = f"""async () => {{ const at = document.getElementById('app'), t = []; for (let i = 0; i < 40; i++) {{ const a = performance.now(), s = HN.createShell(at, {ADAPTER}}}); s.main.offsetHeight; t.push(performance.now() - a); s.destroy(); await 0; }} return t.slice(10); }}"""
SWITCH = f"""async () => {{ const s = HN.createShell(document.getElementById('app'), {ADAPTER}}}), t = []; for (let i = 0; i < 40; i++) {{ const a = performance.now(); HN.setDesign(i % 2 ? 'ember' : 'classic'); s.main.offsetHeight; t.push(performance.now() - a); await new Promise(r => setTimeout(r)); }} s.destroy(); return t.slice(10); }}"""
LIVE = """() => { const m = HN.metrics([1, 2, 3, 4, 5, 6].map(i => ({ id: 'm' + i, label: 'm' + i, kind: 'usage' }))), v = HN.verdict(), f = HN.freshness({ staleAfter: 9e3 }); document.getElementById('app').append(m.el, v.el, f.el); let n = 0;
  HN.every(200, () => { n++; for (let i = 1; i < 7; i++) m.set('m' + i, { value: i < 6 ? 40 + i : 30 + n % 9, note: 'note' }); v.set([1, 2, 3, 4, 5, 6].map(i => ({ label: 'c' + i, state: 'ok', value: 40 + i }))); f.ok({ at: Date.now() }); }); }"""


def page(browser, url: str, runs: int) -> None:
    out: dict[str, dict[str, list[float]]] = {}
    for run in range(max(3, runs // 2)):
        for r in ("old", "new"):
            def add(what, *v):
                out.setdefault(what, {}).setdefault(r, []).extend(v)
            ctx = browser.new_context(viewport={"width": 1366, "height": 768})
            p = ctx.new_page()
            p.goto(f"{url}/{r}/tests/harness.html")
            c = ctx.new_cdp_session(p)
            c.send("Performance.enable")

            def now(collect=True):
                for _ in range(3 * collect):
                    c.send("HeapProfiler.collectGarbage")
                return {x["name"]: x["value"] for x in c.send("Performance.getMetrics")["metrics"]}
            add("build the frame and lay it out, ms", *p.evaluate(BUILD))
            add("change the layout, ms", *p.evaluate(SWITCH))
            a = now()
            p.evaluate(BUILD)
            p.evaluate(BUILD)
            b = now()
            add("nodes left by 80 more frames", b["Nodes"] - a["Nodes"])
            add("listeners left by 80 more frames", b["JSEventListeners"] - a["JSEventListeners"])
            add("heap after them, KB", b["JSHeapUsedSize"] / 1024)
            p.evaluate(LIVE)
            a = now(False)                                    # collecting garbage is work too, and not the dashboard's
            p.wait_for_timeout(3000)
            b = now(False)
            add("CPU of a dashboard that is drawn 5 times a second, % of a core", (b["TaskDuration"] - a["TaskDuration"]) / 3 * 100)
            ctx.close()
            ctx = browser.new_context()
            p = ctx.new_page()
            p.goto(f"{url}/{r}/tests/harness.html")
            p.evaluate("() => { window.asked = []; for (let i = 0; i < 12; i++) HN.every([1000, 2000, 4000, 15000][i % 4], () => { asked.push(performance.now()); return new Promise(ok => setTimeout(ok, 30)); }); }")
            p.wait_for_timeout(1100)
            p.evaluate(HIDDEN, True)
            p.wait_for_timeout(1500)
            p.evaluate("asked.length = 0")
            p.evaluate(HIDDEN, False)
            p.wait_for_timeout(900)
            t = p.evaluate("asked")
            add("12 timers, tab away for 1.5 s: reads in the first 50 ms", sum(x - t[0] < 50 for x in t))
            add("… and in 0.9 s", len(t))
            ctx.close()
    print("\n| | old | new |\n|---|---|---|")
    for what, x in out.items():
        d = 1 if ", ms" in what or "%" in what else 0
        print(f"| {what} | {show(x['old'], d)} | {show(x['new'], d)} |")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("old", type=Path)
    a.add_argument("new", type=Path)
    a.add_argument("--part", choices=["load", "page"])
    a.add_argument("--runs", type=int, default=7)
    o = a.parse_args()
    roots = {"old": o.old.resolve(), "new": o.new.resolve()}
    names = {k: (p / "VERSION").read_text().strip() for k, p in roots.items()}
    print(f"old = {names['old']}, new = {names['new']} · {time.strftime('%Y-%m-%d %H:%M')} · {os.cpu_count()} CPUs, load {os.getloadavg()[0]:.1f} at the start")
    print("\n| dist/ | old, bytes (gzip) | new, bytes (gzip) |\n|---|---|---|")
    for f in ("hn-foundation.css", "hn-foundation.js", "hn-foundation.esm.js", "hn-tokens.css", "hn-boot.js"):
        size = lambda p: f"{p.stat().st_size:,} ({len(gzip.compress(p.read_bytes(), 9)):,})" if p.exists() else "—"
        print(f"| {f} | " + " | ".join(size(p / "dist" / f) for p in roots.values()) + " |")
    url = serve(roots)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        if o.part != "page":
            load(b, url, o.runs)
        if o.part != "load":
            page(b, url, o.runs)
        b.close()
    print(f"\nload {os.getloadavg()[0]:.1f} at the end")


if __name__ == "__main__":
    main()
