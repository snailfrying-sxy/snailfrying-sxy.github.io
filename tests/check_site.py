"""Optional browser smoke test. Install playwright and use installed Chrome."""
from pathlib import Path
import json
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"public"
count=len(json.loads((PUBLIC/"search-index.json").read_text(encoding="utf8"))["posts"])
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(PUBLIC)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
        def go(path, selector):
            response=page.goto(base+path,wait_until="domcontentloaded")
            assert response.status==200,(path,response.status)
            page.locator(selector).first.wait_for(timeout=10000)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),path
        go("/",".post-card")
        assert page.locator(".post-card").count()==min(5,count)
        page.click(".nav-search")
        page.locator(".search-status").filter(has_text=str(count)).wait_for(timeout=10000)
        page.fill(".search-field","梯度")
        page.locator(".search-result").first.wait_for(timeout=8000)
        page.keyboard.press("Escape")
        assert page.locator(".search-layer").is_hidden()
        page.keyboard.press("Control+k")
        assert page.locator(".search-layer").is_visible()
        page.fill(".search-field","spark scala")
        page.locator(".search-result").first.wait_for(timeout=8000)
        page.keyboard.press("Escape")
        go("/categories/Python/",".archive-row")
        go("/2020/12/02/github-ssh-免密登录/",".article-body")
        go("/2019/11/20/chapter3-感知机/",".katex")
        go("/archives/",".archive-row")
        go("/404.html",".missing-page")
        page.set_viewport_size({"width":390,"height":844})
        go("/",".post-card")
        page.click(".nav-toggle")
        assert page.locator("#snail-navigation").is_visible()
        page.click(".nav-search")
        page.fill(".search-field","梯度")
        page.locator(".search-result").first.wait_for(timeout=8000)
        page.keyboard.press("Escape")
        go("/2019/11/20/chapter3-感知机/",".katex")
        assert not errors,errors
        print("PASS: desktop and mobile search, category and article navigation, keyboard shortcuts, math, 404 and no page runtime errors")
        browser.close()
finally:
    server.shutdown()
