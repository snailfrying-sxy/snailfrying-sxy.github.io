function setupReaderTools() {
  const rail = document.querySelector(".reader-sidebar");
  const toggle = document.querySelector(".reader-toggle");
  const top = document.querySelector(".back-to-top");
  const narrow = matchMedia("(max-width: 850px)");
  const updateTop = () => { top.hidden = window.scrollY < 320; };
  addEventListener("scroll", updateTop, { passive: true });
  updateTop();
  if (!rail) return;

  const tabs = [...rail.querySelectorAll("[data-reader-tab]")];
  function showRail(open, focus = false) {
    rail.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    if (focus) (open ? rail.querySelector('[aria-pressed="true"]') : toggle).focus();
  }
  function setRailMode() {
    rail.classList.toggle("reader-drawer", narrow.matches);
    showRail(!narrow.matches);
  }
  toggle.hidden = false;
  setRailMode();
  narrow.addEventListener("change", setRailMode);
  toggle.addEventListener("click", () => showRail(!rail.classList.contains("is-open"), narrow.matches));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !event.defaultPrevented && narrow.matches && rail.classList.contains("is-open")) showRail(false, true);
  });
  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      for (const button of tabs) {
        const selected = button === tab;
        button.setAttribute("aria-pressed", String(selected));
        document.getElementById(button.getAttribute("aria-controls")).hidden = !selected;
      }
    });
  }

  const toc = [...rail.querySelectorAll("#reader-contents a")].map(link => ({
    link, heading: document.getElementById(decodeURIComponent(link.hash.slice(1))),
  })).filter(item => item.heading);
  const header = document.querySelector(".site-header");
  const readingOffset = () => header.getBoundingClientRect().bottom + 28;
  new ResizeObserver(() => {
    document.documentElement.style.setProperty("--header-height", header.offsetHeight + "px");
    highlightSection();
  }).observe(header);
  let queued = false;
  function highlightSection() {
    queued = false;
    let active = toc[0];
    const offset = readingOffset();
    for (const item of toc) {
      if (item.heading.getBoundingClientRect().top <= offset) active = item;
    }
    for (const item of toc) {
      if (item === active) item.link.setAttribute("aria-current", "location");
      else item.link.removeAttribute("aria-current");
    }
  }
  addEventListener("scroll", () => {
    if (!queued) {
      queued = true;
      requestAnimationFrame(highlightSection);
    }
  }, { passive: true });
  highlightSection();
  for (const { link, heading } of toc) {
    link.addEventListener("click", () => {
      if (narrow.matches) showRail(false);
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
    });
  }
}

function setupSharing() {
  const button = document.querySelector("[data-share]");
  if (!button) return;
  const status = document.querySelector(".share-status");
  const canonical = document.querySelector('link[rel="canonical"]').href;
  button.addEventListener("click", async () => {
    status.replaceChildren();
    if (typeof navigator.share === "function") {
      try {
        await navigator.share({ title: document.title, url: canonical });
        return;
      } catch (error) {
        if (error.name === "AbortError") return;
      }
    }
    try {
      await navigator.clipboard.writeText(canonical);
      status.textContent = "已复制文章链接";
    } catch {
      const field = document.createElement("input");
      field.value = canonical;
      field.readOnly = true;
      field.setAttribute("aria-label", "复制文章链接");
      status.append(field);
      field.focus();
      field.select();
    }
  });
}

function setupCompanion() {
  const companion = document.querySelector(".companion");
  const stage = document.querySelector(".companion-stage");
  const toggle = document.querySelector(".companion-toggle");
  const wide = matchMedia("(min-width: 1360px)");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let choice;
  try { choice = sessionStorage.getItem("snail-companion"); } catch {}
  let frame;
  let timer;
  let startTimer;
  let paintFrame;
  let pointerFrame;
  let pointer;

  function updateAnimation() {
    if (stage.hidden || document.hidden || reduced.matches) {
      clearTimeout(startTimer);
      startTimer = undefined;
      cancelAnimationFrame(paintFrame);
      paintFrame = undefined;
      clearTimeout(timer);
      cancelAnimationFrame(pointerFrame);
      pointerFrame = undefined;
      pointer = undefined;
      frame?.remove();
      frame = undefined;
      stage.classList.remove("is-animated");
      return;
    }
    if (!frame && startTimer === undefined && paintFrame === undefined) {
      // Allow the first paint and its image request to get a head start.
      paintFrame = requestAnimationFrame(() => {
        paintFrame = undefined;
        startTimer = setTimeout(startAnimation, 1000);
      });
    }
  }

  function startAnimation() {
    cancelAnimationFrame(paintFrame);
    paintFrame = undefined;
    clearTimeout(startTimer);
    startTimer = undefined;
    if (frame || stage.hidden || document.hidden || reduced.matches) return;
    frame = document.createElement("iframe");
    frame.src = "/live2dw/companion.html?v=4";
    frame.title = "Live2D 看板娘";
    frame.tabIndex = -1;
    frame.referrerPolicy = "no-referrer";
    stage.append(frame);
    timer = setTimeout(() => {
      if (!stage.classList.contains("is-animated")) {
        frame?.remove();
        frame = undefined;
      }
    }, 60000);
  }
  function render() {
    const shown = choice === "on" || (choice !== "off" && wide.matches);
    stage.hidden = !shown;
    toggle.setAttribute("aria-expanded", String(shown));
    toggle.setAttribute("aria-label", shown ? "收起看板娘" : "显示看板娘");
    toggle.title = shown ? "收起看板娘" : "显示看板娘";
    updateAnimation();
  }
  addEventListener("message", (event) => {
    if (frame && event.origin === location.origin && event.source === frame.contentWindow && event.data === "snail-companion-ready") {
      clearTimeout(timer);
      stage.classList.add("is-animated");
    }
  });
  function sendInput(type, x, y) {
    frame?.contentWindow?.postMessage({ type, x, y }, location.origin);
  }

  addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch" || !stage.classList.contains("is-animated")) return;
    pointer = event;
    if (pointerFrame !== undefined) return;
    pointerFrame = requestAnimationFrame(() => {
      pointerFrame = undefined;
      const bounds = stage.getBoundingClientRect();
      sendInput("companion-look", pointer.clientX - bounds.left, pointer.clientY - bounds.top);
    });
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => sendInput("companion-reset"));
  stage.addEventListener("pointerdown", startAnimation, { passive: true });
  companion.hidden = false;
  toggle.addEventListener("click", () => {
    choice = stage.hidden ? "on" : "off";
    try { sessionStorage.setItem("snail-companion", choice); } catch {}
    render();
    if (choice === "on") startAnimation();
  });
  wide.addEventListener("change", render);
  reduced.addEventListener("change", updateAnimation);
  document.addEventListener("visibilitychange", updateAnimation);
  render();
}

setupReaderTools();
setupSharing();
setupCompanion();
