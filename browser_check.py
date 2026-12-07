"""Check the real rendered demo, navigation, filtering and layout."""
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
from playwright.sync_api import sync_playwright
from demo_report import make_demo

with TemporaryDirectory() as tmp:
    path = Path(tmp)/"demo.html"
    make_demo(path)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width":1280,"height":900})
        page.route("**/*",lambda route:route.continue_() if route.request.url.startswith("file:") else route.abort())
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(path.as_uri())
        page.get_by_role("heading",name="Film catalogue analysis").wait_for()
        assert "Invented demonstration data" in page.locator("body").inner_text()
        assert "2,400" in page.locator("body").inner_text()
        assert page.locator(".frame-mark").is_visible()
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(17, 18, 20)"
        assert page.get_by_role("heading",name="Data completeness").is_hidden()
        for name,w,h,view in [("desktop",1280,900,"Overview"),("mobile",390,844,"Overview"),
                              ("genres",1280,900,"Genres"),("genres_mobile",390,844,"Genres"),("cohorts",1280,900,"Cohorts"),("cohorts_mobile",390,844,"Cohorts"),("ratings",1280,900,"Ratings"),("ratings_mobile",390,844,"Ratings"),("quality",1280,900,"Data quality"),("quality_mobile",390,844,"Data quality")]:
            page.set_viewport_size({"width":w,"height":h})
            page.get_by_role("button",name=view,exact=True).click()
            assert page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+2")
            if view == "Overview":
                assert page.get_by_role("region",name="Release counts by decade").is_visible()
                region = page.get_by_role("region",name="Release counts by decade")
                if w <= 720:
                    assert region.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
                    assert region.locator(".column").count() == 8
                    assert region.locator(".column span").last.inner_text() == "2020"
                    assert region.locator(".column-track i").first.evaluate("(el) => el.getBoundingClientRect().width > 0")
            if view == "Genres":
                region = page.get_by_role("region",name="All genre comparisons")
                assert region.evaluate("(el) => el.scrollHeight > el.clientHeight")
                if w <= 720:
                    assert region.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
                region.focus()
                assert region.evaluate("(el) => document.activeElement === el")
                page.get_by_role("searchbox",name="Find a genre").fill("drama")
                assert page.locator("#genre-count").inner_text()=="1 of 18 genres"
                assert region.get_by_role("rowheader",name="Drama",exact=True).is_visible()
                assert region.get_by_role("rowheader",name="Comedy",exact=True).is_hidden()
                page.get_by_role("searchbox",name="Find a genre").fill("")
                assert page.locator("#genre-count").inner_text()=="18 of 18 genres"
                page.get_by_label("Order by").select_option("4")
                means=page.locator('[aria-label="All genre comparisons"] tbody tr:not([hidden]) td:nth-child(5)').all_text_contents()
                numeric=[float(x) for x in means if x!="—"]
                assert numeric==sorted(numeric,reverse=True)
                page.get_by_label("Minimum eligible films").fill("999999")
                assert page.get_by_text("No genres match these filters.").is_visible()
                assert page.locator("#genre-count").inner_text()=="0 of 18 genres"
                page.get_by_label("Minimum eligible films").fill("0")
                page.get_by_label("Order by").select_option("1")
            if view == "Cohorts":
                cohort = page.get_by_role("region",name="Genre by decade")
                if w <= 720:
                    assert cohort.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
                page.locator("#cohort-genre").select_option("Drama")
                plot=page.get_by_role("region",name="Mean rating across decades")
                assert plot.is_visible()
                assert plot.locator(".cohort-point:not([hidden])").count() > 0
                assert set(plot.locator(".cohort-point:not([hidden])").evaluate_all("(points) => points.map(p => p.dataset.genre)")) == {"Drama"}
                assert cohort.locator("tbody tr:not([hidden])").count() > 0
                assert set(cohort.locator("tbody tr:not([hidden]) th").all_text_contents()) == {"Drama"}
                page.locator("#cohort-min").fill("999999")
                assert page.get_by_text("No cohorts match these filters.").is_visible()
                page.locator("#cohort-min").fill("1")
                page.locator("#cohort-genre").select_option("")
                assert plot.is_hidden()
                page.locator("#cohort-genre").select_option("Drama")
                assert plot.is_visible()
            if view == "Ratings":
                assert page.get_by_role("region",name="Vote threshold sensitivity").is_visible()
                assert page.locator(".retention .bar").count()==5
                assert page.get_by_role("region",name="Eligible film rating distribution").locator(".bar").count()==10
            page.locator("body").click(position={"x":2,"y":2})
            data=base64.b64encode(page.screenshot(type="jpeg",quality=75,full_page=True)).decode()
            for k in range(0,len(data),6000):
                print(f"MOVIE_SHOT_{name}_{k//6000} "+data[k:k+6000],flush=True)
        page.get_by_role("button",name="Data quality").click()
        assert page.get_by_role("heading",name="Data completeness").is_visible()
        page.emulate_media(media="print")
        assert page.get_by_role("heading",name="Ratings by genre").is_visible()
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(255, 255, 255)"
        assert not errors, errors
        browser.close()
print("SYNTHETIC_REPORT_BROWSER_PASS")
