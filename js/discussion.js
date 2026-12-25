"use strict";

(() => {
  const section = document.querySelector(".discussion");
  if (!section) return;

  const status = section.querySelector(".discussion-status");
  const retry = section.querySelector("[data-load-comments]");
  const list = section.querySelector(".comment-list");
  const more = section.querySelector("[data-more-comments]");
  const form = section.querySelector(".comment-form");
  const submit = form.querySelector('[type="submit"]');
  const feedback = section.querySelector(".comment-feedback");
  const replyTo = section.querySelector(".reply-to");
  const replyName = replyTo.querySelector("span");
  const nickname = form.elements.nick;
  const message = form.elements.comment;
  const commentCount = document.querySelector("[data-discussion-count]");
  const visitCount = document.querySelector("[data-visit-count]");
  const path = section.dataset.path;
  const pageSize = 20;
  const comments = new Map();
  const dateFormat = new Intl.DateTimeFormat("zh-CN", { dateStyle: "medium" });
  const numberFormat = new Intl.NumberFormat("zh-CN");
  let config;
  let loaded = 0;
  let total = 0;
  let loading = false;
  let sending = false;
  let parent = null;

  async function request(resource, params, payload) {
    const query = params ? "?" + new URLSearchParams(params) : "";
    const headers = { "X-LC-Id": config.appId, "X-LC-Key": config.appKey };
    if (payload) headers["Content-Type"] = "application/json";
    const response = await fetch(config.endpoint + "/classes/" + resource + query, {
      headers,
      method: payload ? "POST" : "GET",
      body: payload ? JSON.stringify(payload) : undefined,
      credentials: "omit",
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
    });
    if (!response.ok) throw new Error("LeanCloud", { cause: response.status });
    return response.json();
  }

  function appendCommentText(target, html) {
    const template = document.createElement("template");
    template.innerHTML = typeof html === "string" ? html : "";
    let value = "";
    function read(node) {
      if (node.nodeType === Node.TEXT_NODE) {
        value += node.textContent;
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE || node.matches("script, style, iframe, noscript, a.at")) return;
      if (node.matches("br")) value += "\n";
      node.childNodes.forEach(read);
      if (node.matches("p, div, pre, li, blockquote")) value += "\n";
    }
    template.content.childNodes.forEach(read);
    target.textContent = value.trim();
  }

  function setReply(comment = null) {
    parent = comment;
    replyTo.hidden = !parent;
    replyName.textContent = parent ? "回复 " + parent.nick : "";
    feedback.textContent = "";
  }

  function render() {
    const threads = new Map();
    const rows = [...comments.values()].sort((a, b) =>
      a.createdAt.localeCompare(b.createdAt) || a.objectId.localeCompare(b.objectId)
    );
    const fragment = document.createDocumentFragment();
    for (const row of rows) {
      const item = document.createElement("li");
      item.id = "comment-" + row.objectId;
      const meta = document.createElement("div");
      meta.className = "comment-meta";
      const author = document.createElement("strong");
      author.textContent = row.nick;
      meta.append(author);
      const target = threads.get(row.pid) || threads.get(row.rid);
      if (row.pid || row.rid) {
        const to = document.createElement("span");
        to.textContent = target ? "回复 " + target.row.nick : "回复较早的留言";
        meta.append(to);
      }
      const date = new Date(row.createdAt);
      if (Number.isFinite(date.getTime())) {
        const time = document.createElement("time");
        time.dateTime = row.createdAt;
        time.textContent = dateFormat.format(date);
        meta.append(time);
      }
      const content = document.createElement("div");
      content.className = "comment-text";
      appendCommentText(content, row.comment);
      const reply = document.createElement("button");
      reply.type = "button";
      reply.className = "reply-button";
      reply.textContent = "回复";
      reply.setAttribute("aria-label", "回复 " + row.nick);
      reply.addEventListener("click", () => {
        if (sending) return;
        setReply(row);
        message.focus();
      });
      item.append(meta, content, reply);
      const depth = target ? target.depth + 1 : 0;
      if (target && depth <= 4) {
        if (!target.replies) {
          target.replies = document.createElement("ol");
          target.replies.className = "reply-list";
          target.item.append(target.replies);
        }
        target.replies.append(item);
      } else {
        (target?.container || fragment).append(item);
      }
      threads.set(row.objectId, { item, row, depth, container: item.parentNode });
    }
    list.replaceChildren(fragment);
    list.hidden = !rows.length;
    commentCount.textContent = "评论 " + numberFormat.format(total);
  }

  function remember(row) {
    if (!row || typeof row.objectId !== "string") return;
    const nick = typeof row.nick === "string" ? row.nick.trim() : "";
    comments.set(row.objectId, {
      ...row,
      nick: nick && nick !== "Anonymous" ? nick : "匿名",
      createdAt: typeof row.createdAt === "string" ? row.createdAt : "",
    });
  }

  async function loadComments() {
    if (loading || sending) return;
    loading = true;
    retry.hidden = true;
    more.disabled = true;
    status.textContent = "正在读取留言…";
    try {
      const result = await request("Comment", {
        where: JSON.stringify({ url: path }),
        keys: "nick,comment,rid,pid,createdAt",
        order: "createdAt,objectId",
        limit: pageSize,
        skip: loaded,
        count: 1,
      });
      result.results.forEach(remember);
      loaded += result.results.length;
      total = result.count;
      more.hidden = !result.results.length || loaded >= total;
      form.hidden = false;
      render();
      status.textContent = total === 0 ? "还没有留言，欢迎写下你的想法。" : "";
    } catch (error) {
      status.textContent = error.cause === 403
        ? "原留言服务暂未授权本站域名，请从上方进入旧站查看。"
        : "暂时无法读取留言，可以重试或前往旧站。";
      retry.hidden = false;
      more.hidden = true;
    } finally {
      more.disabled = false;
      loading = false;
    }
  }

  async function loadVisits() {
    try {
      const result = await request("Counter", { where: JSON.stringify({ url: path }), keys: "time", limit: 1 });
      const visits = result.results[0]?.time;
      if (Number.isFinite(visits)) {
        visitCount.textContent = "旧站访问 " + numberFormat.format(visits);
        visitCount.title = "旧站累计访问量";
      }
    } catch {
      visitCount.title = "旧站访问统计暂不可用";
    }
  }

  function escapeHtml(text) {
    return text.replace(/[&<>"']/g, (character) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[character]);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (sending || loading) return;
    const content = message.value.trim();
    if (content.length < 2) {
      feedback.textContent = "请至少输入两个字符。";
      message.focus();
      return;
    }
    sending = true;
    submit.disabled = true;
    feedback.textContent = "正在发送…";
    const mention = parent
      ? '<a class="at" href="#' + escapeHtml(parent.objectId) + '">@' + escapeHtml(parent.nick) + "</a>，"
      : "";
    const now = new Date().toISOString();
    const payload = {
      url: path,
      nick: nickname.value.trim() || "匿名",
      comment: "<p>" + mention + escapeHtml(content).replace(/\r?\n/g, "<br>") + "</p>",
      insertedAt: { __type: "Date", iso: now },
    };
    if (parent) {
      payload.pid = parent.objectId;
      payload.rid = parent.rid || parent.objectId;
    }
    try {
      const saved = await request("Comment", null, payload);
      remember({ ...payload, ...saved, createdAt: saved.createdAt || now });
      total += 1;
      if (more.hidden && loaded === total - 1) loaded += 1;
      render();
      status.textContent = "";
      message.value = "";
      setReply();
      feedback.textContent = "留言已发送。";
    } catch {
      feedback.textContent = "暂未确认发送成功，留言内容已保留。";
    } finally {
      sending = false;
      submit.disabled = false;
    }
  });

  section.querySelector("[data-cancel-reply]").addEventListener("click", () => {
    if (sending) return;
    setReply();
    message.focus();
  });
  more.addEventListener("click", loadComments);
  retry.addEventListener("click", initialize);

  async function initialize() {
    retry.hidden = true;
    status.textContent = "正在读取留言…";
    if (!config) {
      try {
        const response = await fetch("/assets/discussion.json", { credentials: "omit" });
        if (!response.ok) throw new Error("Discussion configuration");
        config = await response.json();
      } catch {
        status.textContent = "留言服务暂不可用，可以重试或前往旧站。";
        retry.hidden = false;
        return;
      }
    }
    await Promise.all([loadComments(), loadVisits()]);
  }
  let starting;
  function start() {
    starting = starting || initialize();
    observer.disconnect();
    document.querySelector('a[href="#article-comments"]')?.removeEventListener("click", start);
  }
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) start();
  }, { rootMargin: "240px 0px" });
  observer.observe(section);
  document.querySelector('a[href="#article-comments"]')?.addEventListener("click", start);
})();
