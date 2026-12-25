(() => {
  const widget = window.L2Dwidget;
  if (!widget) return;
  // The widget listens for mouse events on its window. Bridge the outer page's
  // pointer so the model can also follow it outside this small frame.
  addEventListener("message", (event) => {
    if (event.source !== parent || event.origin !== location.origin) return;
    const input = event.data;
    if (input?.type === "companion-look" && Number.isFinite(input.x) && Number.isFinite(input.y)) {
      window.dispatchEvent(new MouseEvent("mousemove", { clientX: input.x, clientY: input.y }));
    } else if (input?.type === "companion-reset") {
      document.dispatchEvent(new MouseEvent("mouseleave"));
    }
  });

  // Detect the first painted frame before the outer page swaps out the poster.
  const sample = document.createElement("canvas");
  sample.width = 48;
  sample.height = 96;
  const context = sample.getContext("2d", { willReadFrequently: true });
  const deadline = performance.now() + 55000;

  function waitForFrame() {
    if (performance.now() > deadline) return;
    const canvas = document.querySelector("#live2dcanvas");
    if (!canvas) {
      setTimeout(waitForFrame, 400);
      return;
    }
    widget.captureFrame((frame) => {
      const image = new Image();
      image.onload = () => {
        context.clearRect(0, 0, sample.width, sample.height);
        context.drawImage(image, 0, 0, sample.width, sample.height);
        const pixels = context.getImageData(0, 0, sample.width, sample.height).data;
        if (pixels.some((value, index) => index % 4 === 3 && value > 20)) {
          parent.postMessage("snail-companion-ready", location.origin);
        } else {
          setTimeout(waitForFrame, 400);
        }
      };
      image.src = frame;
    });
  }

  widget.init({
    model: { jsonPath: "/live2dw/assets/shizuku.silent.model.json?v=2" },
    display: {
      width: innerWidth,
      height: innerHeight,
      position: "left",
      hOffset: 0,
      vOffset: 0,
      superSample: Math.min(1.5, devicePixelRatio || 1),
    },
    mobile: { show: true, scale: 1, motion: false },
    react: { opacity: 1 },
    dialog: { enable: false },
  });
  setTimeout(waitForFrame, 180);
})();
