"""Build and verify Snail Life from the recovered post sources.

Run python scripts/site.py build, check, or serve from the project root.
"""
from __future__ import annotations

from collections import defaultdict, Counter
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import argparse
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "_config.yml").read_text(encoding="utf8"))
SITE = CONFIG["url"].rstrip("/")
NAME = CONFIG["title"]
POST_DIR = ROOT / "source" / "_posts"
MANIFEST = ROOT / "source" / "posts.json"
TEMPLATE = ROOT / "themes" / "snail-life" / "layout.html"
PAGE_SIZE = 5
IMAGE = "/images/ridge.jpg"
VERSION = "20261225.2"
PROFILE_NOTE = "您心底所憧憬的事物，一定在某个维度发生。"

def esc(value):
    return escape(str(value), quote=True)

def url(path):
    return quote(unquote(path), safe="/-._~")

def route_file(path):
    return unquote(path).lstrip("/") + ("index.html" if path.endswith("/") else "")

def read_posts():
    posts = json.loads(MANIFEST.read_text(encoding="utf8"))
    seen = set()
    for p in posts:
        p["url"] = "/" + unquote(p["url"]).strip("/") + "/"
        if p["url"].casefold() in seen:
            raise ValueError("Duplicate article route: " + p["url"])
        seen.add(p["url"].casefold())
        src = (POST_DIR / p["source"]).resolve()
        if not src.is_relative_to(POST_DIR.resolve()) or not src.is_file():
            raise ValueError("Missing source: " + p["source"])
        doc = html.fromstring(src.read_text(encoding="utf8"))
        p["body"] = html.tostring(doc, encoding="unicode")
        p["text"] = " ".join(doc.text_content().replace("[TOC]", "").split())
        p["description"] = p["description"].strip() or p["text"][:150]
        for key in ("tags", "categories"):
            for item in p[key]:
                item["url"] = "/" + unquote(item["url"]).strip("/") + "/"
                if item["url"].startswith("/categories/python/") or item["url"] == "/categories/python/":
                    item["url"] = "/categories/Python/" + item["url"][len("/categories/python/"):]
                    if item["name"].casefold() == "python":
                        item["name"] = "Python"
    return sorted(posts, key=lambda p: p["date"], reverse=True)

def nav(path):
    items = [("/", "文章"), ("/archives/", "归档"), ("/tags/", "标签"), ("/categories/", "分类")]
    selected = next((target for target, _ in items[1:] if path.startswith(target)), "/")
    links = "".join(f'<a href="{u}"' + (' aria-current="page"' if selected == u else '') + f'>{label}</a>' for u, label in items)
    return '<header class="site-header"><nav class="shell navigation" aria-label="主导航"><a href="/" class="brand"><span class="brand-symbol" aria-hidden="true">s.</span><span class="brand-name">Snail Life</span></a><div id="snail-navigation" class="navigation-links">' + links + '</div><div class="navigation-actions"><button class="nav-search" type="button" aria-label="搜索文章" aria-expanded="false" aria-controls="snail-search"><span aria-hidden="true">⌕</span> 搜索 <kbd>Ctrl K</kbd></button><button class="nav-toggle" type="button" aria-label="展开导航" aria-controls="snail-navigation" aria-expanded="false">☰</button></div></nav></header>'

def json_ld(data):
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + "</script>"

def head(title, description, path, post=None, noindex=False, canonical=None):
    address = SITE + url(canonical or path)
    title = title + " · " + NAME
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting" if post else "WebPage",
        "name": title,
        "url": address,
        "description": description,
    }
    if post:
        data.update(headline=post["title"], datePublished=post["date"], dateModified=post["updated"],
                    author={"@type":"Person","name":CONFIG["author"]},
                    mainEntityOfPage={"@type":"WebPage","@id":address},
                    publisher={"@type":"Organization","name":NAME},
                    inLanguage=CONFIG["language"])
    elif path == "/":
        data.update({"@type":"WebSite","name":NAME})
    extras = ""
    if post:
        crumbs = [{"@type":"ListItem","position":1,"name":"首页","item":SITE+"/"}]
        if post["categories"]:
            c=post["categories"][0]
            crumbs.append({"@type":"ListItem","position":2,"name":c["name"],"item":SITE+url(c["url"])})
        crumbs.append({"@type":"ListItem","position":len(crumbs)+1,"name":post["title"],"item":address})
        extras += json_ld({"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":crumbs})
    if post or path == "/" or path.startswith("/page/"):
        extras += f'<script defer src="/js/tagcanvas.js?v={VERSION}"></script><script defer src="/js/tagcloud.js?v={VERSION}"></script>'
    if post and "$" in post["body"]:
        extras += '<link rel="stylesheet" href="/assets/katex/katex.min.css"><script defer src="/assets/katex/katex.min.js"></script><script defer src="/assets/katex/auto-render.min.js"></script>'
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large"
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f8f0e6">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{esc(address)}">
<link rel="icon" href="/images/favicon-32x32-next.png">
<link rel="alternate" type="application/atom+xml" title="Snail Life" href="/atom.xml">
<meta property="og:type" content="{'article' if post else 'website'}">
<meta property="og:site_name" content="{esc(NAME)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(address)}">
<meta property="og:image" content="{SITE+IMAGE}">
<meta property="og:image:alt" content="山间湖泊与林间小屋">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{SITE+IMAGE}">
<link rel="stylesheet" href="/css/snail-redesign.css?v={VERSION}">
{json_ld(data)}
{extras}
<script defer src="/js/snail-search.js?v={VERSION}"></script>
<script defer src="/js/site-extras.js?v={VERSION}"></script>
{f'<script defer src="/js/discussion.js?v={VERSION}"></script>' if post else ""}"""

def layout(title, desc, path, main, post=None, noindex=False, canonical=None):
    template=TEMPLATE.read_text(encoding="utf8")
    for key, value in {"HEAD":head(title,desc,path,post,noindex,canonical),"NAV":nav(path),"MAIN":main}.items():
        template=template.replace("{{"+key+"}}",value)
    return "\n".join(line.rstrip() for line in template.rstrip().splitlines()) + "\n"

def link(label, path, cls=""):
    return f'<a class="{cls}" href="{esc(url(path))}">{esc(label)}</a>'

def post_meta(p):
    c=p["categories"][0] if p["categories"] else None
    return '<div class="post-meta"><time datetime="'+esc(p["date"])+'">'+esc(p["date"][:10])+'</time>'+(' <span class="meta-divider">/</span> '+link(c["name"],c["url"]) if c else "")+'</div>'

def article_meta(p, body):
    parts = body.xpath(".//text()[not(ancestor::pre or ancestor::script or ancestor::style or ancestor::td[contains(@class,'gutter')])]")
    prose = " ".join(parts).replace("[TOC]", "")
    han = len(re.findall(r"[\u3400-\u9fff\U00020000-\U000323af]", prose))
    words = len(re.findall(r"[^\W_]+", re.sub(r"[\u3400-\u9fff\U00020000-\U000323af]", " ", prose)))
    minutes = max(1, math.ceil(han / 350 + words / 220))
    categories = "、".join(link(c["name"], c["url"], "meta-category") for c in p["categories"])
    category = f'<span class="meta-item">分类 {categories}</span>' if categories else ""
    return (
        '<div class="article-meta">'
        f'<span class="meta-item">发布于 <time datetime="{esc(p["date"])}">{esc(p["date"][:10])}</time></span>'
        f'{category}<a class="meta-item" href="#article-comments"><span data-discussion-count>评论</span></a>'
        '<span class="meta-item" data-visit-count title="旧站访问统计">访问 —</span>'
        f'<span class="meta-item">字数 {han + words:,}</span>'
        f'<span class="meta-item">阅读约 {minutes} 分钟</span></div>'
    )

def topic_panel(tag_list, current_tags=()):
    active = {tag["url"] for tag in current_tags}
    items = "".join(
        f'<a class="topic{" is-related" if tag["url"] in active else ""}" href="{esc(url(tag["url"]))}" '
        f'data-count="{tag["count"]}" title="{esc(tag["name"])} · {tag["count"]} 篇文章">{esc(tag["name"])}</a>'
        for tag in tag_list
    )
    return (
        '<section class="rail-panel tag-panel">'
        '<div class="tag-panel-heading"><h2><a href="/tags/">标签云</a></h2>'
        '<button class="tag-view-toggle" type="button" aria-controls="tag-cloud-canvas tag-cloud-links" hidden>列表</button></div>'
        '<div class="tag-cloud" hidden><canvas id="tag-cloud-canvas" width="280" height="280" aria-hidden="true"></canvas></div>'
        f'<div class="rail-tags" id="tag-cloud-links">{items}</div></section>'
    )

def profile_panel(post_count, category_count, tag_count):
    entries = (("/archives/", post_count, "文章"), ("/categories/", category_count, "分类"), ("/tags/", tag_count, "标签"))
    links = "".join(f'<a href="{path}"><strong>{count}</strong><span>{label}</span></a>' for path, count, label in entries)
    return (
        '<section class="rail-panel site-profile">'
        f'<h2>snail json</h2><p>{PROFILE_NOTE}</p><div class="profile-counts">{links}</div>'
        '<div class="profile-links"><a href="/atom.xml">RSS 订阅</a>'
        '<a href="https://github.com/snailfrying-sxy">GitHub ↗</a></div></section>'
    )

def comments(p):
    old = "https://snailfrying.github.io" + url(p["url"]) + "#comments"
    return f'''<div id="comments"></div><section class="rail-panel discussion" id="article-comments" data-path="{esc(p["url"])}" aria-labelledby="discussion-heading">
<div class="discussion-heading"><h2 id="discussion-heading">留言与回复</h2><a href="{esc(old)}">查看旧站留言 ↗</a></div>
<p class="discussion-status" role="status"></p>
<button type="button" data-load-comments hidden>重新加载留言</button>
<ol class="comment-list" hidden></ol>
<button type="button" data-more-comments hidden>加载更多</button>
<form class="comment-form" hidden>
<div class="reply-to" hidden><span></span><button type="button" data-cancel-reply>取消回复</button></div>
<label>昵称（可选）<input name="nick" type="text" maxlength="40" autocomplete="nickname" placeholder="匿名"></label>
<label>留言<textarea name="comment" rows="4" minlength="2" maxlength="2000" required placeholder="写下你的想法"></textarea></label>
<div class="comment-actions"><button type="submit">发送留言</button><span class="comment-feedback" role="status"></span></div>
</form>
<noscript><p>开启 JavaScript 后可在这里查看留言和回复。</p></noscript>
</section>'''

def card(p):
    tags="".join(link(t["name"],t["url"],"topic") for t in p["tags"][:3])
    return '<article class="post-card">'+post_meta(p)+f'<h2 class="post-title">{link(p["title"],p["url"],"post-card-title")}</h2><p class="post-excerpt">{esc(p["description"])}</p><div class="post-card-footer"><div class="post-card-tags">{tags}</div>{link("阅读文章 ↗",p["url"],"read-post")}</div></article>'

def article(p, posts, tag_list, profile):
    body=html.fromstring(p["body"])
    for heading in body.xpath(".//h1"):
        heading.tag="h2"
    headings=[]
    for i,node in enumerate(body.xpath(".//h2|.//h3|.//h4|.//h5|.//h6"),1):
        if not node.get("id"): node.set("id","section-"+str(i))
        name=" ".join(node.text_content().split())
        if name: headings.append((node.get("id"), name, int(node.tag[1])))
    levels = sorted({level for _, _, level in headings})
    sections = "".join(
        f'<a class="toc-level-{min(3, levels.index(level))}" href="#{esc(quote(anchor, safe=""))}">{esc(name)}</a>'
        for anchor, name, level in headings
    )
    if not sections:
        sections = f'<a href="#article-title">{esc(p["title"])}</a>'
    toc = (
        '<aside class="article-toc reader-sidebar" id="reader-sidebar" aria-label="文章侧栏">'
        '<section class="rail-panel">'
        '<div class="sidebar-tabs" role="group" aria-label="文章侧栏视图">'
        '<button type="button" data-reader-tab="contents" aria-controls="reader-contents" aria-pressed="true">目录</button>'
        '<button type="button" data-reader-tab="overview" aria-controls="reader-overview" aria-pressed="false">概览</button></div>'
        f'<div id="reader-contents"><nav aria-label="本文目录">{sections}</nav></div>'
        f'<div id="reader-overview" hidden><p class="reader-description">{esc(p["description"])}</p>{profile}</div>'
        '</section>'
        f'{topic_panel(tag_list, p["tags"])}</aside>'
    )
    tags="".join(link(t["name"],t["url"],"topic") for t in p["tags"])
    pos=posts.index(p); adjacent=[]
    if pos+1<len(posts): adjacent.append(("上一篇",posts[pos+1]))
    if pos>0: adjacent.append(("下一篇",posts[pos-1]))
    prevnext='<nav class="post-nav">'+''.join(f'<div class="post-nav-item"><span>{label}</span>{link(item["title"],item["url"])}</div>' for label,item in adjacent)+'</nav>'
    return (
        '<div class="shell article-layout"><div><a class="back-link" href="/">← 返回文章</a>'
        f'<article class="post-block"><header class="article-header"><h1 class="article-title" id="article-title">{esc(p["title"])}</h1>'
        f'{article_meta(p, body)}<p class="article-description">{esc(p["description"])}</p></header>'
        f'{html.tostring(body, encoding="unicode")}<div class="article-footer"><div class="article-tags">{tags}</div>'
        '<button class="share-article" type="button" data-share>分享文章</button><span class="share-status" role="status"></span></div></article>'
        f'{prevnext}{comments(p)}</div>{toc}</div>'
    )

def paginate(base, number, total):
    if total<=1:return ""
    def purl(n):return base if n==1 else base+f"page/{n}/"
    parts=[]
    if number>1:parts.append(link("上一页",purl(number-1),"extend prev"))
    for n in sorted({1,total,*range(max(1,number-2),min(total,number+2)+1)}):
        if n==number:parts.append(f'<span class="page-number current" aria-current="page">{n}</span>')
        else:parts.append(link(n,purl(n),"page-number"))
    if number<total:parts.append(link("下一页",purl(number+1),"extend next"))
    return '<nav class="pagination" aria-label="分页">'+''.join(parts)+'</nav>'

def topics(posts,key):
    result={}
    for p in posts:
        for x in p[key]:
            entry=result.setdefault(x["url"],{"name":x["name"],"url":x["url"],"count":0})
            entry["count"]+=1
    return sorted(result.values(),key=lambda x:(-x["count"],x["name"].casefold()))

def home(items, posts, number, total, categories, tags, profile):
    hero=""
    if number==1:
        hero=f'<section class="shell homepage-intro"><img src="{IMAGE}" alt="山间湖泊与林间小屋" width="1400" height="900" fetchpriority="high"><div class="intro-copy"><p class="eyebrow">SNAIL LIFE · SINCE 2019</p><h1>慢一点，<br>写下来。</h1><p>记录算法、数据与生活中的发现。那些曾经想明白的事，值得再翻一次。</p><div class="intro-facts"><a href="/archives/"><strong>{len(posts)}</strong>篇文章</a><a href="/categories/"><strong>{len(categories)}</strong>个分类</a><a href="/tags/"><strong>{len(tags)}</strong>个标签</a></div></div></section>'
    category_links = "".join(
        f'<a href="{esc(url(item["url"]))}"><span>{esc(item["name"])}</span><span>{item["count"]}</span></a>'
        for item in categories[:7]
    )
    side = (
        f'<aside class="home-rail" aria-label="博客概览">{profile}{topic_panel(tags)}'
        f'<section class="rail-panel"><h2><a href="/categories/">分类</a></h2><div class="rail-topics">{category_links}</div></section></aside>'
    )
    heading="最新文章" if number==1 else "文章列表"
    h1="" if number==1 else '<h1 class="visually-hidden">文章列表</h1>'
    return hero+f'<div class="shell home-layout"><section>{h1}<div class="section-heading"><h2>{heading}</h2><a href="/archives/">查看归档 →</a></div><div class="post-list">' + ''.join(card(p) for p in items)+'</div>'+paginate("/",number,total)+'</section>'+side+'</div>'

def listing(title, items, base, number,total):
    years=defaultdict(list)
    for p in items:years[p["date"][:4]].append(p)
    sections=''.join(f'<section class="archive-year-group"><h2>{year}</h2><div>'+''.join(f'<a class="archive-row" href="{esc(url(p["url"]))}"><time datetime="{esc(p["date"])}">{p["date"][5:10]}</time><span>{esc(p["title"])}</span><span aria-hidden="true">↗</span></a>' for p in values)+'</div></section>' for year,values in years.items())
    return f'<section class="shell page-surface"><header class="page-heading"><h1>{esc(title)}</h1><p class="page-intro">按发布时间浏览文章</p></header>{sections}{paginate(base,number,total)}</section>'

def taxonomy(posts,key,title):
    links=''.join(f'<a class="taxonomy-link" href="{esc(url(t["url"]))}"><span>{esc(t["name"])}</span><span class="taxonomy-count">{t["count"]} 篇</span></a>' for t in topics(posts,key))
    return f'<section class="shell page-surface"><header class="page-heading"><h1>{title}</h1><p class="page-intro">共 {len(topics(posts,key))} 个主题</p></header><div class="taxonomy-grid">{links}</div></section>'

def build(output:Path):
    posts=read_posts()
    categories = topics(posts, "categories")
    tags = topics(posts, "tags")
    profile = profile_panel(len(posts), len(categories), len(tags))
    output.mkdir(parents=True,exist_ok=True)
    pages={}
    indexable=[]
    def add(path,title,description,main,post=None,noindex=False,canonical=None):
        pages[route_file(path)]=layout(title,description,path,main,post,noindex,canonical)
        if not noindex:indexable.append((path,post["updated"][:10] if post else None))
    for p in posts:add(p["url"],p["title"],p["description"],article(p, posts, tags, profile),p)
    groups=defaultdict(list)
    labels={"/":"文章","/archives/":"文章归档"}
    for p in posts:
        groups["/"].append(p);groups["/archives/"].append(p)
        year=p["date"][:4]; month=p["date"][5:7]
        for base,label in [(f"/archives/{year}/",f"{year} 年归档"),(f"/archives/{year}/{month}/",f"{year} 年 {month} 月归档")]:
            groups[base].append(p);labels[base]=label
        seen=set()
        for key in ("tags","categories"):
            for item in p[key]:
                if item["url"] in seen:continue
                groups[item["url"]].append(p);labels[item["url"]]=item["name"]
                seen.add(item["url"])
    for base,items in groups.items():
        total=max(1,math.ceil(len(items)/PAGE_SIZE))
        for n in range(1,total+1):
            path=base if n==1 else base+f"page/{n}/"
            selected=items[(n-1)*PAGE_SIZE:n*PAGE_SIZE]
            title=("首页" if base=="/" and n==1 else labels[base])+(f" 第 {n} 页" if n>1 else "")
            desc=f"{NAME} {title}，共 {len(items)} 篇文章。浏览算法、数据和生活笔记。"
            main=home(selected,posts,n,total,categories,tags,profile) if base=="/" else listing(labels[base]+(f" 第 {n} 页" if n>1 else ""),selected,base,n,total)
            add(path,title,desc,main)
    for key,title in (("tags","标签"),("categories","分类")):
        add("/"+key+"/",title,f"按主题浏览 {NAME} 的全部{title}，共 {len(topics(posts,key))} 个主题。",taxonomy(posts,key,title))
    add("/404.html","页面不存在","页面不存在，返回 Snail Life。",'<section class="shell page-surface missing-page"><h1>404</h1><p>这篇文章暂时不在这里。</p><a href="/">返回 Snail Life →</a></section>',noindex=True)
    # Preserve historical URLs whose final pagination page moved after metadata cleanup.
    legacy=json.loads((ROOT/"source"/"legacy-routes.json").read_text(encoding="utf8"))
    for old in legacy:
        key=route_file(old)
        if key in pages:continue
        if any(p.casefold()==key.casefold() for p in pages):continue
        match=re.match(r"^(.*?)/page/\d+/$",old)
        target=(match[1]+"/") if match else "/archives/"
        if route_file(target) not in pages:target="/archives/"
        add(old,"归档已更新","原页面已更新至新的文章列表。",f'<section class="shell page-surface"><h1>归档已更新</h1>{link("打开文章列表 →",target)}</section>',noindex=True,canonical=target)
    if output.resolve() == (ROOT / "public").resolve():
        # public is a generated directory and is intentionally rebuilt as a clean snapshot.
        if output.exists():
            assert output.resolve().parent == ROOT and output.resolve().name == "public"
            shutil.rmtree(output)
        output.mkdir(parents=True)
    for relative,content in pages.items():
        dest=(output/relative).resolve()
        if not dest.is_relative_to(output.resolve()):raise ValueError("Unsafe route "+relative)
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(content,encoding="utf8",newline="\n")
    entries=[{"title":p["title"],"url":url(p["url"]),"date":p["date"][:10],"tags":[x["name"] for x in p["tags"]],"categories":[x["name"] for x in p["categories"]],"excerpt":p["description"],"text":p["text"]} for p in posts]
    (output/"search-index.json").write_text(json.dumps({"posts":entries},ensure_ascii=False,separators=(",",":")),encoding="utf8")
    ns="http://www.sitemaps.org/schemas/sitemap/0.9";ET.register_namespace("",ns)
    sitemap=ET.Element("{"+ns+"}urlset")
    for path,updated in indexable:
        item=ET.SubElement(sitemap,"{"+ns+"}url");ET.SubElement(item,"{"+ns+"}loc").text=SITE+url(path)
        if updated:ET.SubElement(item,"{"+ns+"}lastmod").text=updated
    ET.ElementTree(sitemap).write(output/"sitemap.xml",encoding="utf-8",xml_declaration=True)
    (output/"robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /source/\nDisallow: /themes/\nDisallow: /scripts/\nDisallow: /public/\nDisallow: /lib/\nDisallow: /live2dw/\nSitemap: {SITE}/sitemap.xml\n",encoding="utf8")
    atom="http://www.w3.org/2005/Atom";ET.register_namespace("",atom)
    feed=ET.Element("{"+atom+"}feed")
    def atom_item(parent,tag,text=None,**attrs):
        e=ET.SubElement(parent,"{"+atom+"}"+tag,attrs);e.text=text;return e
    atom_item(feed,"title",NAME);atom_item(feed,"id",SITE+"/");atom_item(feed,"link",href=SITE+"/")
    atom_item(feed,"updated",max(p["updated"] for p in posts));atom_item(feed,"link",href=SITE+"/atom.xml",rel="self")
    author=atom_item(feed,"author");atom_item(author,"name",CONFIG["author"])
    for p in posts:
        entry=atom_item(feed,"entry");atom_item(entry,"title",p["title"]);atom_item(entry,"id",SITE+url(p["url"]))
        atom_item(entry,"link",href=SITE+url(p["url"]));atom_item(entry,"updated",p["updated"]);atom_item(entry,"published",p["date"]);atom_item(entry,"summary",p["description"])
    ET.ElementTree(feed).write(output/"atom.xml",encoding="utf-8",xml_declaration=True)
    (output/".nojekyll").touch()
    if output.resolve()!=ROOT:
        for name in ("css","js","images","image","assets"):
            shutil.copytree(ROOT/name,output/name,dirs_exist_ok=True)
        companion = ROOT / "live2dw"
        stage = output / "live2dw"
        stage.mkdir(exist_ok=True)
        for name in ("companion.html", "companion.css", "companion.js"):
            shutil.copy2(companion / name, stage / name)
        (stage / "lib").mkdir(exist_ok=True)
        for name in ("L2Dwidget.min.js", "L2Dwidget.0.min.js"):
            shutil.copy2(companion / "lib" / name, stage / "lib" / name)
        shutil.copytree(companion / "assets", stage / "assets", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("snd", "shizuku.model.json"))
    print(f"Built {len(pages)} pages, {len(posts)} posts, {len(indexable)} sitemap URLs",flush=True)
    return pages

def check(output):
    posts=read_posts(); fail=[]
    ignored = {"lib", "source", "themes", ".git", "public", "live2dw"}
    paths = [p for p in output.rglob("*.html") if ignored.isdisjoint(p.relative_to(output).parts)]
    actual={p.relative_to(output).as_posix() for p in paths}
    all_files={p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
    for p in paths:
        d=html.fromstring(p.read_bytes().decode("utf8"))
        rel=p.relative_to(output).as_posix()
        title=d.xpath("//head/title/text()")
        canonical=d.xpath('//head/link[@rel="canonical"]/@href')
        if len(title)!=1 or len(canonical)!=1 or not d.xpath('//meta[@name="description"]/@content') or len(d.xpath("//h1"))!=1:fail.append((rel,"metadata or h1"))
        for a in d.xpath("//a[@href]|//img[@src]|//script[@src]|//link[@href]"):
            href=a.get("href") or a.get("src")
            if href.startswith("/") and not href.startswith("//"):
                target=unquote(urlsplit(href).path).lstrip("/")
                key=target+"index.html" if href.split("?")[0].endswith("/") else target
                if key not in all_files:fail.append((rel,"missing or case-mismatched local target",href))
        if "data-snail-article-body" in p.read_text(encoding="utf8"):
            if not d.xpath('//script[@type="application/ld+json"]'):fail.append((rel,"missing structured data"))
    sitemap=ET.parse(output/"sitemap.xml")
    locs=[node.text for node in sitemap.findall(".//{*}loc")]
    for loc in locs:
        if not loc.startswith(SITE+"/") or route_file(unquote(urlsplit(loc).path)) not in actual:fail.append(("sitemap.xml",loc))
    for p in posts:
        if route_file(p["url"]) not in actual:fail.append(("missing article",p["url"]))
    if fail:
        for item in fail[:20]:print("FAIL",item)
        raise SystemExit(f"{len(fail)} check(s) failed")
    print(f"PASS: {len(paths)} HTML pages, {len(posts)} articles, {len(locs)} sitemap entries; titles, descriptions, canonical, headings, local links and structured data")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("build","check","publish","serve"))
    parser.add_argument("--port",type=int,default=8080)
    args=parser.parse_args()
    public=ROOT/"public"
    if args.command=="build":build(public)
    elif args.command=="check":check(public)
    elif args.command=="publish":
        build(public);check(public);build(ROOT)
    else:
        if not (public/"index.html").exists():build(public)
        print(f"Local preview: http://127.0.0.1:{args.port}/")
        ThreadingHTTPServer(("127.0.0.1",args.port),partial(SimpleHTTPRequestHandler,directory=str(public))).serve_forever()

if __name__=="__main__":
    main()
