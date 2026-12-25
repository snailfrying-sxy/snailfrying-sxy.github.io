"""Optional browser smoke test. Install playwright and use installed Chrome."""
from pathlib import Path
import json
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"public"
posts=json.loads((PUBLIC/"search-index.json").read_text(encoding="utf8"))["posts"]
count=len(posts)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(PUBLIC)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(
            channel="chrome", headless=True,
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
        )
        page=browser.new_page(viewport={"width":1440,"height":1000})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
        def go(path, selector):
            response=page.goto(base+path,wait_until="domcontentloaded")
            assert response.status==200,(path,response.status)
            page.locator(selector).first.wait_for(timeout=10000)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),path
        go("/",".project-story")
        assert page.locator(".project-story").count() == 4
        assert page.locator(".navigation-links a").evaluate_all("(links) => links.map(link => link.pathname)") == ["/", "/articles/", "/archives/", "/open-source/"]
        assert page.locator(".project-story").first.locator('a[href*="bookmate-local-reading-companion"]').is_visible()
        go("/articles/",".post-card")
        assert page.locator(".post-card").count()==min(15,count)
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
        go("/archives/",".archive-year-group .archive-row")
        assert page.locator(".archive-row").count()==min(25,count)
        assert page.locator(".archive-years a").count()==len({p["date"][:4] for p in posts})
        go("/archives/page/3/",".archive-page .archive-row")
        assert page.locator(".archive-year-group h2").first.is_visible()
        assert page.locator(".archive-summary").first.is_visible()
        go("/open-source/",".recommendation-card")
        assert page.locator(".recommendation-card").count()==23
        assert page.locator(".recommendation-group").count()==6
        page.locator('.recommendation-nav a[href="#testing"]').click()
        assert page.url.endswith("#testing")
        assert page.get_by_role("link",name="playwright",exact=True).get_attribute("href")=="https://github.com/microsoft/playwright"
        page.locator(".recommendation-method summary").click()
        assert page.locator(".recommendation-method").get_attribute("open") is not None
        go("/page/2/",".post-card")
        assert page.locator(".post-card").count()==min(15,count-15)
        go("/archives/page/13/",".page-surface")
        assert page.locator('link[rel="canonical"]').get_attribute("href").endswith("/archives/page/3/")
        go("/404.html",".missing-page")
        article_path = "/2020/12/31/Spark-2-2-0-ALS-recommend-scala/"
        go(article_path, ".article-description")
        assert page.locator(".article-meta time").inner_text() == "2020-12-31"
        assert page.locator("#reader-contents a").count() == 1
        page.get_by_role("button", name="概览", exact=True).click()
        assert page.locator("#reader-overview .site-profile").is_visible()
        assert page.locator(".rail-tags a").count() > 10
        globe = page.locator("#tag-cloud-canvas")
        page.locator(".tag-panel").scroll_into_view_if_needed()
        page.wait_for_function("TagCanvas.tc['tag-cloud-canvas']?.taglist.length === document.querySelectorAll('.rail-tags a').length")
        page.wait_for_function("!TagCanvas.tc['tag-cloud-canvas'].paused")
        first_frame = globe.evaluate("canvas => canvas.toDataURL()")
        page.wait_for_function("(frame) => document.getElementById('tag-cloud-canvas').toDataURL() !== frame", arg=first_frame)
        page.locator(".tag-view-toggle").click()
        assert globe.is_hidden() and page.locator(".rail-tags a").first.is_visible()
        assert page.evaluate("TagCanvas.tc['tag-cloud-canvas'].paused")
        page.locator(".tag-view-toggle").click()
        assert globe.is_visible()
        page.emulate_media(reduced_motion="reduce")
        globe.wait_for(state="hidden")
        assert page.locator(".rail-tags a").first.is_visible()
        page.emulate_media(reduced_motion="no-preference")
        globe.wait_for()
        page.get_by_role("button", name="目录", exact=True).click()
        section_link = page.locator("#reader-contents a").first
        anchor = section_link.get_attribute("href")
        section_link.click()
        page.wait_for_function("(anchor) => location.hash === anchor", arg=anchor)
        page.locator("#article-comments").scroll_into_view_if_needed()
        page.wait_for_function("scrollY > 320")
        page.locator(".back-to-top").click()
        page.wait_for_function("scrollY === 0")
        page.locator(".companion-stage.is-animated").wait_for(timeout=12000)
        frame = page.frame_locator(".companion-stage iframe")
        frame.locator("body").evaluate("""() => {
            window.pointerReceived = null;
            window.modelTapped = false;
            window.addEventListener("mousemove", event => { window.pointerReceived = event.clientX; });
            L2Dwidget.on("tapface", () => { window.modelTapped = true; });
            L2Dwidget.on("tapbody", () => { window.modelTapped = true; });
        }""")
        page.mouse.move(600, 450)
        assert frame.locator("body").evaluate("""() => new Promise(resolve => {
            const timer = setTimeout(() => resolve(false), 1000);
            function check() {
                if (window.pointerReceived > innerWidth) { clearTimeout(timer); resolve(true); }
                else requestAnimationFrame(check);
            }
            check();
        })"""), "The parent mouse movement did not reach Live2D"
        stage = page.locator(".companion-stage").bounding_box()
        page.mouse.click(stage["x"] + stage["width"] / 2, stage["y"] + stage["height"] * .58)
        assert frame.locator("body").evaluate("() => window.modelTapped")
        assert page.locator(".companion-toggle").bounding_box()["width"] <= 28
        page.emulate_media(reduced_motion="reduce")
        page.locator(".companion-stage img").wait_for()
        assert not page.locator(".companion-stage iframe").count()
        page.emulate_media(reduced_motion="no-preference")
        page.evaluate("""() => {
            Object.defineProperty(navigator, "share", { value: undefined });
            navigator.clipboard.writeText = async () => { throw new Error("clipboard denied"); };
        }""")
        page.get_by_role("button", name="分享文章", exact=True).click()
        assert page.locator(".share-status input").input_value().endswith(article_path)

        rows = [
            {"objectId": "root", "nick": "访客甲", "comment": "<p>旧留言</p>", "createdAt": "2021-01-01T00:00:00Z"},
            {"objectId": "child", "nick": "访客乙", "comment": '<p><a class="at">@访客甲</a>旧回复</p>',
             "rid": "root", "pid": "root", "createdAt": "2021-01-02T00:00:00Z"},
            {"objectId": "nested", "nick": "访客丙", "comment": "<p>二级回复<br>换行</p>",
             "rid": "root", "pid": "child", "createdAt": "2021-01-03T00:00:00Z"},
            *({"objectId": f"row-{n}", "nick": "匿名", "comment": "<p>历史留言</p>",
               "createdAt": f"2021-02-{n:02d}T00:00:00Z"} for n in range(1, 19)),
        ]
        sent = []
        requests = []
        forbidden = False
        page.on("request", lambda request: requests.append(request.url))

        def discussion(route):
            request = route.request
            if forbidden:
                route.fulfill(status=403, json={"error": "API domain whitelist"})
            elif request.url.partition("?")[0].endswith("/Counter"):
                route.fulfill(json={"results": [{"time": 42}]})
            elif request.method == "POST":
                saved = {"objectId": "new", "createdAt": "2027-01-01T00:00:00Z"}
                sent.append(request.post_data_json)
                rows.append({**saved, **sent[-1]})
                route.fulfill(status=201, json=saved)
            else:
                params = parse_qs(urlsplit(request.url).query)
                assert json.loads(params["where"][0]) == {"url": article_path}
                start, limit = int(params["skip"][0]), int(params["limit"][0])
                route.fulfill(json={"count": len(rows), "results": rows[start:start + limit]})

        page.route("https://shared.lc-cn-n1-shared.com/1.1/classes/**", discussion)
        go(article_path, ".article-description")
        assert not any("/assets/discussion.json" in request for request in requests)
        page.locator(".article-meta a[href='#article-comments']").click()
        page.locator("#comment-root").wait_for()
        assert page.locator("#comment-root #comment-child #comment-nested").is_visible()
        assert page.locator("#comment-nested .comment-text").inner_text() == "二级回复\n换行"
        assert page.locator("[data-visit-count]").inner_text() == "旧站访问 42"
        page.get_by_role("button", name="加载更多", exact=True).click()
        page.locator("#comment-row-18").wait_for()
        page.get_by_role("button", name="回复 访客丙", exact=True).click()
        page.locator(".comment-form input").fill("测试访客")
        page.locator(".comment-form textarea").fill("<img src='should-not-load'>")
        page.get_by_role("button", name="发送留言", exact=True).click()
        reply = page.locator("#comment-nested #comment-new")
        reply.wait_for()
        assert sent[0]["rid"] == "root" and sent[0]["pid"] == "nested"
        assert "&lt;img" in sent[0]["comment"] and reply.locator("img").count() == 0
        assert page.locator("[data-discussion-count]").inner_text() == "评论 22"

        forbidden = True
        go(article_path, ".discussion")
        page.locator(".discussion").scroll_into_view_if_needed()
        page.get_by_text("原留言服务暂未授权本站域名", exact=False).wait_for()
        assert page.locator(".comment-form").is_hidden()
        assert page.get_by_role("link", name="查看旧站留言", exact=False).is_visible()

        page.set_viewport_size({"width":390,"height":844})
        go(article_path, ".article-description")
        assert page.locator(".reader-sidebar").is_hidden()
        page.locator(".reader-toggle").click()
        assert page.locator(".reader-sidebar").is_visible()
        page.get_by_role("button", name="概览", exact=True).click()
        assert page.locator("#reader-overview").is_visible()
        page.get_by_role("button", name="目录", exact=True).click()
        page.locator("#reader-contents a").first.click()
        assert page.locator(".reader-sidebar").is_hidden()
        assert not any("/snd/" in request for request in requests)
        page.unroute("https://shared.lc-cn-n1-shared.com/1.1/classes/**")
        go("/",".project-story")
        page.click(".nav-toggle")
        assert page.locator("#snail-navigation").is_visible()
        page.click(".nav-search")
        page.fill(".search-field","梯度")
        page.locator(".search-result").first.wait_for(timeout=8000)
        page.keyboard.press("Escape")
        go("/2019/11/20/chapter3-感知机/",".katex")
        go("/open-source/",".recommendation-card")
        assert page.locator(".recommendation-cards").first.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
        assert not errors,errors
        print("PASS: desktop and mobile navigation, recommendations, pagination, search, math, 404, reader controls, silent Live2D, sharing, comment threads and live-service fallback")
        browser.close()
finally:
    server.shutdown()
