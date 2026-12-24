"use strict";

(() => {
  const searchButton = document.querySelector(".nav-search");
  const menuButton = document.querySelector(".nav-toggle");
  const navigation = document.querySelector("#snail-navigation");
  if (!searchButton || !navigation || !menuButton) return;

  const closeMenu = () => {
    navigation.classList.remove("is-open");
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.setAttribute("aria-label", "展开导航");
  };
  menuButton.addEventListener("click", () => {
    const open = navigation.classList.toggle("is-open");
    menuButton.setAttribute("aria-expanded", String(open));
    menuButton.setAttribute("aria-label", open ? "收起导航" : "展开导航");
  });
  window.matchMedia("(min-width: 851px)").addEventListener("change", (event) => {
    if (event.matches) closeMenu();
  });

  const dialog = document.createElement("div");
  dialog.id = "snail-search";
  dialog.className = "search-layer";
  dialog.hidden = true;
  dialog.innerHTML = `<section class="search-dialog" role="dialog" aria-modal="true" aria-labelledby="search-label">
    <div class="search-head"><span aria-hidden="true">⌕</span>
      <label id="search-label" class="visually-hidden" for="snail-search-input">搜索文章</label>
      <input id="snail-search-input" class="search-field" type="search" placeholder="搜索文章、分类或标签" autocomplete="off" spellcheck="false" aria-controls="search-results">
      <button type="button" class="search-close">关闭 · Esc</button>
    </div>
    <p class="search-status" role="status" aria-live="polite">正在准备文章索引…</p>
    <div id="search-results" class="search-results" aria-label="搜索结果"></div>
  </section>`;
  document.body.append(dialog);
  const input = dialog.querySelector("input");
  const status = dialog.querySelector(".search-status");
  const results = dialog.querySelector(".search-results");
  const closeButton = dialog.querySelector("button");
  let entries = [];
  let ready = false;
  let loading = null;
  let previousFocus = null;

  function renderResults() {
    const query = input.value.trim().toLocaleLowerCase();
    const words = query.split(/\s+/).filter(Boolean);
    const matches = query ? entries.filter((entry) => {
      const haystack = [entry.title, ...entry.tags, ...entry.categories, entry.text].join(" ").toLocaleLowerCase();
      return words.every((word) => haystack.includes(word));
    }) : entries;
    results.replaceChildren();
    status.textContent = query ? `找到 ${matches.length} 篇与「${input.value.trim()}」相关的文章` : `共 ${entries.length} 篇文章，输入关键词继续筛选`;
    if (!query) return;
    for (const entry of matches.slice(0, 30)) {
      const link = document.createElement("a");
      link.className = "search-result";
      link.href = entry.url;
      const title = document.createElement("span");
      title.className = "search-result-title";
      title.textContent = entry.title;
      const metadata = document.createElement("span");
      metadata.className = "search-result-date";
      metadata.textContent = `${entry.date} · ${entry.categories.join(" / ") || "文章"}`;
      const excerpt = document.createElement("span");
      excerpt.className = "search-result-excerpt";
      excerpt.textContent = entry.excerpt;
      link.append(title, metadata, excerpt);
      results.append(link);
    }
    if (matches.length > 30) status.textContent += "。先显示前 30 篇，请继续输入更具体的关键词。";
  }

  async function loadIndex() {
    const response = await fetch("/search-index.json", { credentials: "omit", cache: "default" });
    if (!response.ok) throw new Error("Search index unavailable");
    const index = await response.json();
    if (!Array.isArray(index.posts)) throw new Error("Invalid search index");
    entries = index.posts.filter((entry) => typeof entry.url === "string" && entry.url.startsWith("/") && typeof entry.title === "string").map((entry) => ({
      title: entry.title,
      url: entry.url,
      date: String(entry.date || ""),
      tags: Array.isArray(entry.tags) ? entry.tags.map(String) : [],
      categories: Array.isArray(entry.categories) ? entry.categories.map(String) : [],
      excerpt: String(entry.excerpt || "").slice(0, 240),
      text: String(entry.text || ""),
    }));
    ready = true;
    renderResults();
  }

  function setDialog(open) {
    dialog.hidden = !open;
    searchButton.setAttribute("aria-expanded", String(open));
    document.body.style.overflow = open ? "hidden" : "";
    if (open) {
      previousFocus = document.activeElement;
      input.value = "";
      input.focus();
    } else {
      previousFocus?.focus({ preventScroll: true });
    }
  }

  searchButton.addEventListener("click", () => {
    setDialog(true);
    if (ready) renderResults();
    if (!ready && !loading) {
      loading = loadIndex().catch(() => {
        status.textContent = "文章索引暂时无法加载，请稍后重试。";
      });
    }
  });
  closeButton.addEventListener("click", () => setDialog(false));
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) setDialog(false);
  });
  input.addEventListener("input", () => { if (ready) renderResults(); });
  document.addEventListener("keydown", (event) => {
    if (!dialog.hidden && event.key === "Escape") {
      event.preventDefault();
      setDialog(false);
    } else if (!dialog.hidden && event.key === "Tab") {
      const controls = [input, closeButton, ...results.querySelectorAll("a")];
      if (event.shiftKey && document.activeElement === controls[0]) {
        event.preventDefault();
        controls.at(-1).focus();
      } else if (!event.shiftKey && document.activeElement === controls.at(-1)) {
        event.preventDefault();
        controls[0].focus();
      }
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (dialog.hidden) searchButton.click(); else setDialog(false);
    }
  });

  document.querySelectorAll(".article-body img").forEach((image) => {
    function fallback() {
      const caption = document.createElement("div");
      caption.className = "image-unavailable";
      caption.textContent = (image.alt || "????") + " ? ????????";
      image.replaceWith(caption);
    }
    image.addEventListener("error", fallback, { once: true });
    if (image.complete && image.naturalWidth === 0) fallback();
  });
  const source = document.querySelector("[data-snail-article-body]");
  if (source && typeof katex !== "undefined" && typeof renderMathInElement !== "undefined") {
    try {
      renderMathInElement(source, {
        delimiters: [
          { left: "$$", right: "$$", display: true },
          { left: "$", right: "$", display: false },
        ],
        throwOnError: false,
        strict: false,
      });
    } catch {
      status.textContent = "部分公式未渲染，原文内容仍然保留。";
    }
  }
})();
