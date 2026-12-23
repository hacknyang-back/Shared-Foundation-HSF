"""The audit tool passes a good page and finds each mistake of a bad one."""
import sys

from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import audit_page  # noqa: E402
from audit_page import audit  # noqa: E402


def test_good_page(chromium):
    r = audit(chromium, (ROOT / "examples/product-a.html").as_uri(), "sample-a", ["#/dashboard", "#/states", "#/nodes"], seconds=3)
    assert r["failed"] == [] and r["requests"]["hidden"] == 0 and {"data", "interactive", "fcp"} <= set(r["start_ms_median_of_5"])


def test_good_page_in_the_looks_with_a_file(chromium, monkeypatch):
    monkeypatch.setattr(audit_page, "MODES", [])          # the test above has them
    r = audit(chromium, (ROOT / "examples/looks.html").as_uri(), "sample-looks", ["#/dashboard"], seconds=1, skins=True)          # the other pages and the leaks: test_skins.py
    assert r["failed"] == []


def test_a_product_that_does_not_offer_the_looks_is_told_so(chromium, monkeypatch):
    monkeypatch.setattr(audit_page, "MODES", []); monkeypatch.setattr(audit_page, "WIDTHS", [1280])
    said = audit(chromium, (ROOT / "examples/product-b.html").as_uri(), "sample-b", seconds=1, skins=True)["failed"]
    assert "arena-light: the page shows ['ember', 'light'] (is --prefix right?)" in said


def test_bad_page(chromium, url):
    said = "\n".join(audit(chromium, url + "/tests/bad-page.html", "bad", ["#/a", "#/b"], seconds=2)["failed"])
    for word in ("px wide", "control without a name", "a hidden tab made", "listeners behind"):
        assert word in said, word
    assert 'id="floating"' in said and 'type="checkbox"' in said and "aria-labelledby" not in said
