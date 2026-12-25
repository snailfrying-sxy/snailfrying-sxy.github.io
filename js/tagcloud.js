"use strict";

(() => {
  const canvas = document.getElementById("tag-cloud-canvas");
  const links = document.getElementById("tag-cloud-links");
  const toggle = document.querySelector(".tag-view-toggle");
  const engine = document.currentScript?.dataset.engine;
  if (!engine || !canvas || !links || !toggle || !canvas.getContext("2d")) return;

  const cloud = canvas.parentElement;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const touch = matchMedia("(pointer: coarse)");
  const idle = [0.25, -0.1];
  let showSphere = !reduced.matches;
  let visible = false;
  let size = 0;
  let loading = false;

  function updateAnimation() {
    if (!window.TagCanvas) return;
    if (showSphere && visible && !document.hidden) {
      TagCanvas.Resume(canvas.id);
    } else {
      TagCanvas.Pause(canvas.id);
    }
  }

  function drawSphere() {
    if (!showSphere || !visible || !window.TagCanvas) return;
    const width = cloud.clientWidth;
    if (!width) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const pixels = Math.round(width * ratio);
    if (pixels === size) return;
    canvas.width = canvas.height = pixels;
    const font = Math.max(11, Math.min(15, width / 17));
    try {
      TagCanvas.Start(canvas.id, links.id, {
        shape: "sphere",
        textFont: "Microsoft YaHei, PingFang SC, Arial, sans-serif",
        textColour: null,
        textHeight: font * ratio,
        weight: true,
        weightFrom: "data-count",
        weightSizeMin: font * ratio,
        weightSizeMax: (font + 2.5) * ratio,
        depth: 0.92,
        zoom: 0.94,
        initial: idle,
        maxSpeed: 0.055,
        minBrightness: 0.24,
        maxBrightness: 1,
        outlineColour: "#8b472d",
        outlineMethod: "colour",
        outlineOffset: 3 * ratio,
        frontSelect: true,
        freezeActive: true,
        dragControl: touch.matches,
        dragThreshold: 5 * ratio,
        wheelZoom: false,
        shadowBlur: 0,
        shadowOffset: [0, 0],
        clickToFront: false,
        reverse: true,
        hideTags: false,
      });
      size = pixels;
      links.hidden = true;
      updateAnimation();
    } catch {
      TagCanvas.Delete(canvas.id);
      cloud.hidden = true;
      links.hidden = false;
      toggle.hidden = true;
      size = 0;
      showSphere = false;
    }
  }

  function loadEngine() {
    if (!showSphere || !visible || window.TagCanvas || loading) return;
    loading = true;
    const script = document.createElement("script");
    script.src = engine;
    script.onload = () => {
      loading = false;
      render();
    };
    script.onerror = () => {
      loading = false;
      showSphere = false;
      render();
    };
    document.head.append(script);
  }

  function render() {
    cloud.hidden = !showSphere || !window.TagCanvas;
    links.hidden = !cloud.hidden && size > 0;
    toggle.textContent = cloud.hidden ? "球形" : "列表";
    toggle.setAttribute("aria-label", cloud.hidden ? "切换为旋转标签球" : "切换为标签列表");
    loadEngine();
    drawSphere();
    updateAnimation();
  }

  toggle.hidden = false;
  toggle.addEventListener("click", () => {
    showSphere = cloud.hidden;
    render();
  });
  reduced.addEventListener("change", () => {
    showSphere = !reduced.matches;
    render();
  });
  touch.addEventListener("change", () => {
    size = 0;
    drawSphere();
  });
  for (const event of ["mouseleave", "touchend", "touchcancel"]) {
    canvas.addEventListener(event, () => window.TagCanvas?.SetSpeed(canvas.id, idle));
  }
  new ResizeObserver(drawSphere).observe(cloud);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    render();
  }).observe(canvas.closest(".tag-panel"));
  document.addEventListener("visibilitychange", updateAnimation);
  render();
})();
