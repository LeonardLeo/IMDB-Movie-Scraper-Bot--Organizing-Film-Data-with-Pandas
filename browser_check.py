"""Verify rendering of a report using invented catalogue counts only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
from playwright.sync_api import sync_playwright
from movie_report import create_report

sample={"movies":100000,"rated_movies":50000,"minimum_votes":100,"movies_meeting_threshold":50000,
        "releases_by_year":{1990:20000,2000:35000,2010:30000,2020:15000},
        "genre_counts":{"Drama":100000,"Comedy":50000,**{f"Invented genre {i:02}":1000-i for i in range(20)}},
        "genre_ratings":{"Drama":{"movies":50000,"mean_rating":7.0}},
        "genre_coverage":{"Drama":{"films":100000,"rated":50000,"eligible":50000}},
        "decade_coverage":{"1990":{"films":20000,"rated":10000,"eligible":10000},"2000":{"films":35000,"rated":15000,"eligible":15000}},
        "runtime_bands":{"Under 60":5000,"60–89":25000,"90–119":40000,"120–149":20000,"150+":5000},
        "missing_fields":{"year":0,"runtime":5000,"genres":0}}
with TemporaryDirectory() as tmp:
    path=Path(tmp)/"demo.html"
    create_report(sample,path)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":1280,"height":900})
        page.route("**/*",lambda route:route.continue_() if route.request.url.startswith("file:") else route.abort())
        page.goto(path.as_uri())
        page.get_by_role("heading",name="Film catalogue analysis").wait_for()
        assert "100,000" in page.locator("body").inner_text()
        assert page.get_by_role("rowheader",name="Invented genre 19",exact=True).count()==1
        assert page.get_by_role("heading",name="Data completeness").count()==1
        region=page.get_by_role("region",name="All genre comparisons")
        assert region.evaluate("(el) => el.scrollHeight > el.clientHeight")
        region.focus()
        assert region.evaluate("(el) => document.activeElement === el")
        for name,w,h in [("desktop",1280,900),("mobile",390,844)]:
            page.set_viewport_size({"width":w,"height":h})
            assert page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+2")
            data=base64.b64encode(page.screenshot(type="jpeg",quality=75,full_page=True)).decode()
            for k in range(0,len(data),6000):print(f"MOVIE_SHOT_{name}_{k//6000} "+data[k:k+6000],flush=True)
        browser.close()
print("SYNTHETIC_REPORT_BROWSER_PASS")
