"""Run with a local server on port 8000. Optional playwright installation."""

import json
import os
from time import perf_counter

from playwright.sync_api import sync_playwright


def check(t, w, h):
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    t.set_default_timeout(7000)
    t.goto("http://127.0.0.1:8000/")
    t.wait_for_selector("article")
    assert "0.5309" in t.inner_text("#panel")
    for i in range(13):
        t.click(f'nav button[data-page="{i}"]')
        if i in (1, 2, 3):
            t.wait_for_selector("#out > *")
        if i == 1:
            t.fill("#q", "Как работает двоичный поиск?")
            t.click("form button")
            t.wait_for_selector(".hit")
            t.locator(".hit summary").first.click()
            assert "Σ" in t.locator(".hit").first.inner_text()
            t.select_option("#k", "3")
            t.wait_for_selector('#out:has-text("RR@3")')
            t.fill("#q", "<i>неизвестный текст</i>")
            t.click("form button")
            t.wait_for_selector('#out:has-text("отсутствует эталонная")')
            assert not t.locator("#out i").count()
        if i == 3:
            t.click("#swap")
            t.wait_for_selector("#out table")
        if i == 4:
            t.fill("#filter", "леммы")
            assert t.locator("#rows tbody tr").count() == 8
            t.click('[data-sort="ms"]')
            with t.expect_download() as download:
                t.click('a[download],a[href*="/export"]')
            assert download.value.path().stat().st_size > 0
        if i == 10:
            t.wait_for_selector(".research")
            assert t.locator(".research").count() >= 8
            with t.expect_download() as download:
                t.locator("#panel section button").first.click()
            assert download.value.path().stat().st_size > 0
        if i == 11:
            t.wait_for_selector("#hold svg")
        if i == 12:
            for j in range(10):
                if j:
                    t.click('[data-demo="1"]')
                t.wait_for_selector("#demoOut table")
                assert "NaN" not in t.inner_text("#demoOut")
            for j in [0, 2]:
                t.click(f'[data-demo="{j}"]')
                t.wait_for_selector("#demoOut table")
            t.click('[data-demo="3"]')
            t.wait_for_selector("#out .hit")
        if t.locator("#metric").count():
            t.select_option("#metric", "MAP")
        assert t.evaluate("document.documentElement.scrollWidth") <= w, (w, i)
        assert not t.inner_text("#status"), t.inner_text("#status")
        if i == 5:
            t.click("#theme")
    t.click('nav button[data-page="0"]')
    for ds, marker in [
        ("external", "60 док."),
        ("extended", "300 док."),
        ("original", "24 док."),
        ("extended_v2", "500 док."),
    ]:
        t.select_option("#dataset", ds)
        t.wait_for_selector('#panel:has-text("' + marker + '")')
    assert not errors, errors
    return dict(width=w, height=h, pages=13, demos=10, errors=errors)


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        for w, h in [(1366, 768), (1920, 1080), (1440, 900), (1024, 768), (768, 1024), (390, 844)]:
            t = b.new_page(viewport=dict(width=w, height=h))
            s = perf_counter()
            print(json.dumps(dict(**check(t, w, h), seconds=perf_counter() - s)), flush=True)
            t.close()
        b.close()
