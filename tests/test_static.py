"""Checks that need nothing but Python 3.10+: run on a fresh clone with  python3 -m unittest tests.test_static"""
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import check_contrast  # noqa: E402

HADS = ROOT / "tests/fixtures/hads-1.0.0"
SHIPPED = [p for d in ("src", "dist") for p in (ROOT / d).rglob("*") if p.is_file()]
BUDGET = {"hn-foundation.css": (69_800, 12_500), "hn-foundation.js": (53_800, 18_700), "hn-tokens.css": (9_500, 2_700), "hn-boot.js": (1_600, 880), "skins/arena.css": (9_000, 2_600), "skins/dense.css": (5_700, 1_850)}      # raw, gzip -9


def nocomment(s: str) -> str:
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def bare(selector: str) -> str:
    """A selector without its :where(…) parts: what is left has the weight."""
    while (i := selector.find(":where(")) >= 0:
        depth, j = 1, i + 7
        while depth:
            depth += {"(": 1, ")": -1}.get(selector[j], 0)
            j += 1
        selector = selector[:i] + selector[j:]
    return " ".join(selector.split())


def each(selector: str) -> list[str]:
    """.a:is(.b, .c) → .a.b and .a.c"""
    m = re.search(r":is\(([^()]*)\)", selector)
    return [selector.replace(m[0], x.strip(), 1) for x in m[1].split(",")] if m else [selector]


def run(*a, cwd=ROOT):
    return subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, cwd=cwd)


class Build(unittest.TestCase):
    def test_dist_is_what_src_produces(self):
        r = run("tools/build.py", "--check")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_size_budget(self):
        for f, (raw, gz) in BUDGET.items():
            b = (ROOT / "dist" / f).read_bytes()
            self.assertLessEqual(len(b), raw, f)
            self.assertLessEqual(len(gzip.compress(b, 9)), gz, f + " gzip")

    def test_types_name_exactly_what_there_is(self):
        index, types = (ROOT / "src/js/index.js").read_text(), (ROOT / "src/js/hn-foundation.esm.d.ts").read_text()
        names = {n.strip() for group in re.findall(r"export \{([^}]*)\}", index) for n in group.split(",") if n.strip()} | set(re.findall(r"export (?:const|function) (\w+)", index))
        self.assertEqual(names | {"version"}, set(re.findall(r"^export (?:const|function) (\w+)", types, re.M)))
        self.assertGreaterEqual(len(names), 40)

    def test_the_esm_file_loads_without_a_browser(self):
        """A server that renders React imports it too: importing must not touch window or document."""
        node = shutil.which("node")
        if not node:
            self.skipTest("no node")
        r = subprocess.run([node, "--input-type=module", "-e", f"const m = await import({json.dumps((ROOT / 'dist/hn-foundation.esm.js').as_uri())}); console.log(typeof m.createShell)"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, ["function"]), r.stderr)

    def test_tokens_json_follows_the_cascade(self):
        m = json.loads((ROOT / "dist/tokens.json").read_text())["modes"]
        self.assertEqual(sorted(m), ["classic-dark", "classic-light", "ember-dark", "ember-light"])
        self.assertEqual([m[k]["bg-page"] for k in sorted(m)], ["#101013", "#f6f6f9", "#151311", "#eeebe6"])
        self.assertEqual(m["ember-dark"]["r-panel"], "20px")
        self.assertNotIn("var(", json.dumps(m))


class Neutral(unittest.TestCase):
    """Nothing of LAC, no product, no server: what may never be in the package."""
    FORBIDDEN = {
        "LAC API, header, event, key or class": r"/api/|X-LAC|X-CSRF|['\"`]lac[.:]|\blac-|lac/static|lac\.core|\.wm-a",
        "privileged or system code": r"\bsudo\b|systemctl|systemd|/usr/local|/etc/|subprocess|lac-helper|sudoers|polkit",
        "network access": r"fetch\((?!url, \{ signal \}\))|XMLHttpRequest|WebSocket|EventSource|sendBeacon|https?://(?!www\.w3\.org/2000/svg)",
        "mascot or product asset": r"prompt-\d|Prompt\b|\.png|#059669|#34d399",
        "HTML from strings or code from strings": r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function",
        "secrets": r"password|passwd|BEGIN [A-Z ]*PRIVATE KEY|ghp_|github_pat_|api[_-]?key",
    }

    def test_shipped_files(self):
        for p in SHIPPED:
            s = p.read_text()
            code = nocomment(s)
            if p.suffix == ".js":
                code = re.sub(r"(?<!:)//[^\n]*", "", code)
            for what, rx in self.FORBIDDEN.items():
                hit = re.search(rx, code)
                self.assertIsNone(hit, f"{p.relative_to(ROOT)}: {what}: {hit and hit[0]}")

    def test_no_binary_besides_the_fonts(self):
        ls = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, cwd=ROOT)
        files = [ROOT / f for f in ls.stdout.split("\n") if f] if ls.returncode == 0 and ls.stdout else [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]
        odd = [str(p.relative_to(ROOT)) for p in files if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".db", ".sqlite", ".pem", ".key", ".env"} or (p.suffix == ".woff2" and "fonts" not in p.parts)]
        self.assertEqual(odd, [])

    def test_only_four_modes(self):
        self.assertIn("DESIGNS = ['ember', 'classic']", (ROOT / "src/js/hn-look.js").read_text())
        for p in SHIPPED:
            if p.suffix == ".css":
                self.assertNotIn("orbit", p.read_text().lower(), p.name)
                self.assertLessEqual(set(re.findall(r'data-design="(\w+)"', p.read_text())), {"ember", "classic"}, p.name)

    def test_the_looks_with_a_file_of_their_own_are_the_same_everywhere(self):
        """The list stands in four places, because hn-boot.js runs before anything else and the tools have no browser."""
        look, boot = (ROOT / "src/js/hn-look.js").read_text(), (ROOT / "src/js/hn-boot.js").read_text()
        want = ", ".join(f"{k}: '{v}'" for k, v in build.SKINS.items())
        self.assertIn(f"SKINS = Object.freeze({{ {want} }})", look)
        self.assertIn(f"skins = {{ {want} }}", boot)
        self.assertEqual(sorted(p.stem for p in (ROOT / "src/css/skins").glob("*.css")), sorted(build.SKINS))


class Css(unittest.TestCase):
    def test_no_colour_literals_outside_tokens(self):
        for p in (ROOT / "src/css").glob("*.css"):
            if "tokens" not in p.name:
                self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", nocomment(p.read_text())), [], p.name)

    def test_every_token_used_is_defined(self):
        css = "".join(nocomment(p.read_text()) for p in (ROOT / "src/css").glob("*.css"))
        self.assertEqual(set(re.findall(r"var\((--hn-[\w-]+)", css)) - set(re.findall(r"(--hn-[\w-]+)\s*:", css)), set())

    def test_state_and_brand_colours_are_not_set_by_a_layout(self):
        s = nocomment((ROOT / "src/css/hn-tokens-modes.css").read_text())
        self.assertEqual(re.findall(r"--hn-(?:ok|warn|err|info|perm|brand)(?:-[\w]+)?\s*:", s), [])

    def test_ember_rules_cannot_reach_classic(self):
        s = re.sub(r"@media[^{]*\{", "", nocomment((ROOT / "src/css/hn-ember.css").read_text()))
        for sel in re.findall(r"([^{}]+)\{[^{}]*\}", s):
            for one in re.split(r",(?![^(]*\))", sel):
                self.assertTrue(one.strip().startswith('[data-design="ember"]'), one.strip())

    def test_classic_rules_need_the_choice_of_classic_and_add_no_weight(self):
        """hn-classic.css may not reach Ember or a page without data-design (HADS 1.0.0), and what a product wrote on top must still win."""
        s = re.sub(r"@media[^{]*\{", "", nocomment((ROOT / "src/css/hn-classic.css").read_text()))
        found = [one.strip() for sel in re.findall(r"([^{}]+)\{[^{}]*\}", s) for one in re.split(r",(?![^(]*\))", sel)]
        self.assertGreater(len(found), 40)
        for one in found:
            self.assertRegex(one, r'^:where\(\[data-design="classic"\](?: \[data-hn-shell\])?\) ')
            self.assertNotIn('data-design', one.split(")", 1)[1], one)
        plain = lambda f: [one.strip() for sel in re.findall(r"([^{}]+)\{[^{}]*\}", re.sub(r"@media[^{]*\{", "", nocomment((ROOT / "src/css" / f).read_text()))) for one in re.split(r",(?![^(]*\))", bare(sel))]
        there = {one for f in ("hn-components.css", "hn-additions.css", "hn-status.css", "hn-shell.css") for one in plain(f)}
        there |= {"a.hn-metric:focus-visible"}                      # must beat `.hn :focus-visible`; it only moves the ring inside
        heavier = [one for sel in plain("hn-classic.css") for one in each(sel) if len(re.findall(r"[.\[]|(?<!:):(?!:)", one)) > 1 and one not in there and not any(one in each(o) for o in there)]
        self.assertEqual(heavier, [], "heavier than the rule it refines: put the condition into :where()")
        frame = r"\.hn-(?:frame|topbar|statusbar|main|target|side|brand|wordmark|server-card|menu-btn|crumb|nav|nav-label|nsec|rail|avatar|pills)(?![a-z-])"
        self.assertEqual([one for one in found if re.search(frame, one) and "data-hn-shell" not in one], [])

    def test_type_steps_are_whole_pixels_and_few(self):
        m = json.loads((ROOT / "dist/tokens.json").read_text())["modes"]
        for mode, t in m.items():
            steps = {t[k] for k in ("fs-2xs", "fs-xs", "fs-sm", "fs-md", "fs-lg", "fs-xl", "fs-2xl")}
            self.assertLessEqual(len(steps), 6, mode)
            self.assertTrue(all(re.fullmatch(r"\d+px", v) and int(v[:-2]) >= 12 for v in steps), (mode, steps))

    def test_frame_classes_of_ember_are_scoped_to_the_frame(self):
        s = re.sub(r"@media[^{]*\{", "", nocomment((ROOT / "src/css/hn-ember.css").read_text()))
        frame = r"\.hn-(?:frame|topbar|statusbar|main|target|side|brand|wordmark|server-card|menu-btn|crumb|nav|nsec|rail|avatar|pills)(?![a-z])"
        self.assertEqual([one.strip() for sel in re.findall(r"([^{}]+)\{[^{}]*\}", s) for one in re.split(r",(?![^(]*\))", sel) if re.search(frame, one) and "data-hn-shell" not in one], [])

    def test_contrast_of_all_modes_and_sample_brands(self):
        for brand in (None, ROOT / "examples/brands/sample-a.css", ROOT / "examples/brands/sample-b.css", ROOT / "examples/brands/sample-primary.css"):
            self.assertEqual(check_contrast.check(brand)[0], [])

    def test_the_contrast_check_refuses_a_bad_brand(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.css"
            p.write_text(':root, [data-theme="light"] { --hn-brand: #ffee88; --hn-brand-text: #ffee88; --hn-ok: #ff0000; }')
            bad = " ".join(check_contrast.check(p)[0])
        self.assertIn("--hn-ok does not belong", bad)
        self.assertIn("brand-text on bg-panel", bad)

    def test_the_main_button_slots_come_together_and_in_both_themes(self):
        good = (ROOT / "examples/brands/sample-primary.css").read_text()
        light, dark = good.split('[data-theme="dark"]')
        cases = [("missing in light: --hn-on-primary", good.replace("--hn-on-primary: #ffffff;", "")), ("missing in dark", light), ("missing in dark: --hn-on-primary, --hn-primary-hover", light + '[data-theme="dark"] { --hn-primary: #7fd0d4 }'),
                 ("on-primary on primary", good.replace("--hn-primary: #2f6f73", "--hn-primary: #7fb0b3")), ("--hn-ok does not belong", good + ":root { --hn-ok: #ff00ff }"), ("brand-text on", ":root { --hn-brand-text: #ffff00 }"),
                 ("write it as #rrggbb", good.replace("--hn-primary: #2f6f73", "--hn-primary: rgb(1 2 3)"))]
        for said, css in cases:
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "b.css").write_text(css)
                self.assertIn(said, " ".join(check_contrast.check(Path(d) / "b.css")[0]), said)


class Skins(unittest.TestCase):
    """The looks that are a stylesheet of their own: they may reach a page only while the person chose them, and they belong to no product."""
    @staticmethod
    def rules(name):
        """(selector at the top level, its whole block) with @media and @supports opened"""
        s, out = nocomment((ROOT / f"src/css/skins/{name}.css").read_text()), []

        def walk(s):
            i = 0
            while (a := s.find("{", i)) >= 0:
                depth, j = 1, a + 1
                while depth:
                    depth += {"{": 1, "}": -1}.get(s[j], 0)
                    j += 1
                sel, block, i = s[i:a].strip(), s[a + 1:j - 1], j
                walk(block) if sel.startswith("@") else out.append((sel, block))
        walk(s)
        return out

    def test_every_rule_needs_the_choice(self):
        for name in build.SKINS:
            rules = self.rules(name)
            self.assertGreater(len(rules), 4)
            for sel, _ in rules:
                self.assertTrue(sel.startswith(f':root[data-skin="{name}"]') and "," not in sel.split(" ")[0], sel)

    def test_the_file_says_its_name_and_browsers_of_2023_read_all_of_it(self):
        """js/hn-look.js finds --hn-skin and knows that the file came. A nested rule that starts with a tag name is dropped by the first browsers with nesting, with what follows."""
        for name in build.SKINS:
            self.assertIn(f"--hn-skin: {name};", self.rules(name)[0][1])
            nested = [sel.strip() for _, block in self.rules(name) for sel in re.findall(r"(?:^|[;{}])\s*([^;{}]+?)\s*(?=\{)", block)]
            self.assertGreater(len(nested), 20)
            self.assertEqual([s for s in nested if re.match(r"[A-Za-z]", s)], [], name)

    def test_values_have_the_common_prefix_are_defined_and_are_the_only_place_of_colours(self):
        known = "".join(nocomment(p.read_text()) for p in (ROOT / "src/css").glob("*.css"))
        for name in build.SKINS:
            css = nocomment((ROOT / f"src/css/skins/{name}.css").read_text())
            self.assertEqual([v for v in re.findall(r"(?<![\w-])(--[\w-]+)", css) if not v.startswith("--hn-")], [], name)
            self.assertEqual(set(re.findall(r"var\((--hn-[\w-]+)", css)) - set(re.findall(r"(--hn-[\w-]+)\s*:", known + css)), set(), name)
            self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", re.sub(r"--hn-[\w-]+\s*:[^;}]*", "", css)), [], name)

    def test_the_brand_stays_the_products_and_a_state_means_the_same(self):
        for name in build.SKINS:
            for sel, block in self.rules(name):
                for k, v in re.findall(r"(--hn-(?:brand|primary|on-primary)[\w-]*)\s*:\s*([^;}]+)", block):
                    self.assertTrue(k == "--hn-brand-soft" or v.startswith("var(--hn-frame-brand"), (name, k, v))
                own = re.sub(r"[^;{}]*\{[^{}]*\}", "", block)          # what stands in the block itself: values for the whole page
                self.assertEqual(re.findall(r"--hn-(?:ok|warn|err|info|perm|brand)(?:-\w+)?\s*:", own), [], (name, sel))
            derived = re.findall(r"--hn-(?:frame-brand|rail-on)\s*:\s*(oklch\([^;}]*)", nocomment((ROOT / f"src/css/skins/{name}.css").read_text()))
            self.assertTrue(derived and all(v.startswith("oklch(from var(--hn-brand)") for v in derived), name)

    def test_values_win_wherever_the_file_stands(self):
        """:root[data-skin] weighs as much as [data-design][data-theme]: what both set would depend on the order in <head>."""
        both = {k for sel, block in re.findall(r"([^{}]+)\{([^{}]*)\}", nocomment((ROOT / "src/css/hn-tokens-modes.css").read_text())) if sel.count("[") > 1 for k in re.findall(r"(--hn-[\w-]+)\s*:", block)}
        for name in build.SKINS:
            for sel, block in self.rules(name):
                if sel == f':root[data-skin="{name}"]':
                    self.assertEqual(both & set(re.findall(r"(--hn-[\w-]+)\s*:", re.sub(r"[^;{}]*\{[^{}]*\}", "", block))), set(), name)


class Hads(unittest.TestCase):
    def test_reused_files_are_the_originals(self):
        for a, b in (("src/css/hn-tokens.css", "css/hn-tokens.css"), ("src/css/hn-components.css", "css/hn-components.css"), ("src/css/hn-fonts.css", "css/hn-fonts.css"), ("src/css/brands/_template.css", "css/brands/_template.css"), ("src/js/hn-gauge.js", "js/hn-gauge.js")):
            self.assertEqual((ROOT / a).read_bytes(), (HADS / b).read_bytes(), a)

    def test_the_gauge_differs_only_in_its_transition(self):
        a, b = ((p / "hn-gauge.css").read_text().splitlines() for p in (ROOT / "src/css", HADS / "css"))
        self.assertEqual([("transition" in x) for x, y in zip(a, b) if x != y], [True])


class Vendor(unittest.TestCase):
    def test_copy_check_edit_update(self):
        with tempfile.TemporaryDirectory() as d:
            to = Path(d) / "static/hn"
            to.mkdir(parents=True)
            (to / "product.css").write_text("own")
            self.assertEqual(run("tools/vendor.py", to, "--no-fonts").returncode, 0)
            self.assertEqual(run("tools/vendor.py", to, "--check").returncode, 0)
            css = to / "dist/hn-foundation.css"
            css.write_text(css.read_text() + "/* edit */")
            self.assertEqual(run("tools/vendor.py", to, "--check").returncode, 1)
            self.assertIn("edited by hand", run("tools/vendor.py", to, "--no-fonts").stdout)
            self.assertTrue(css.read_text().endswith("/* edit */"))
            self.assertEqual((to / "product.css").read_text(), "own")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "LICENSE").write_text("the product's own")
            self.assertEqual(run("tools/vendor.py", d, "--no-fonts").returncode, 1)
            self.assertEqual([p.name for p in Path(d).iterdir()], ["LICENSE"])


if __name__ == "__main__":
    unittest.main()
