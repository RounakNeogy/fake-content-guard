function collectMediaUrls() {
  const urls = new Set();

  document.querySelectorAll("img").forEach((img) => {
    if (img.currentSrc) urls.add(img.currentSrc);
    else if (img.src) urls.add(img.src);
  });

  document.querySelectorAll("video").forEach((video) => {
    if (video.currentSrc) urls.add(video.currentSrc);
    else if (video.src) urls.add(video.src);

    video.querySelectorAll("source").forEach((source) => {
      if (source.src) urls.add(source.src);
    });
  });

  return [...urls].filter((u) => /^https?:\/\//i.test(u));
}

let pickModeActive = false;
let hoverTarget = null;
let hoverOutline = "";

function isMediaElement(el) {
  return !!el && (el.tagName === "IMG" || el.tagName === "VIDEO");
}

function ensureToast(text) {
  let toast = document.getElementById("fcg-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "fcg-toast";
    toast.style.position = "fixed";
    toast.style.top = "16px";
    toast.style.right = "16px";
    toast.style.zIndex = "2147483647";
    toast.style.background = "rgba(16, 32, 64, 0.92)";
    toast.style.color = "white";
    toast.style.padding = "10px 12px";
    toast.style.borderRadius = "10px";
    toast.style.font = "600 12px 'Segoe UI', sans-serif";
    toast.style.boxShadow = "0 8px 26px rgba(0,0,0,0.35)";
    document.body.appendChild(toast);
  }
  toast.textContent = text;
  return toast;
}

function hideToast(delayMs = 2500) {
  const toast = document.getElementById("fcg-toast");
  if (!toast) return;
  window.setTimeout(() => {
    const latest = document.getElementById("fcg-toast");
    if (latest) latest.remove();
  }, delayMs);
}

function clearHover() {
  if (!hoverTarget) return;
  hoverTarget.style.outline = hoverOutline;
  hoverTarget = null;
  hoverOutline = "";
}

function stopPickMode(message) {
  pickModeActive = false;
  clearHover();
  if (message) {
    ensureToast(message);
    hideToast();
  }
}

function startPickMode() {
  pickModeActive = true;
  ensureToast("Pick mode: click an image or video. Press Esc to cancel.");
}

function onPickMouseMove(event) {
  if (!pickModeActive) return;
  const el = event.target;
  if (!isMediaElement(el)) return;
  if (hoverTarget === el) return;
  clearHover();
  hoverTarget = el;
  hoverOutline = el.style.outline || "";
  el.style.outline = "3px solid #00b4d8";
}

function onPickClick(event) {
  if (!pickModeActive) return;
  const el = event.target;
  if (!isMediaElement(el)) return;

  event.preventDefault();
  event.stopPropagation();

  const mediaUrl = el.currentSrc || el.src;
  if (!mediaUrl || !/^https?:\/\//i.test(mediaUrl)) {
    stopPickMode("Selected media has no valid HTTP URL.");
    return;
  }

  chrome.runtime.sendMessage(
    { type: "FCG_PICKED_MEDIA", mediaUrl, sourceUrl: window.location.href },
    () => {
      stopPickMode("Analyzing selected media...");
    }
  );
}

function onPickKeyDown(event) {
  if (!pickModeActive) return;
  if (event.key === "Escape") stopPickMode("Pick mode canceled.");
}

function renderBadges(findings) {
  document.querySelectorAll(".fcg-badge").forEach((node) => node.remove());

  const scoreMap = new Map();
  findings.forEach((f) => scoreMap.set(f.media_url, f));

  document.querySelectorAll("img, video").forEach((el) => {
    const url = el.currentSrc || el.src;
    const finding = scoreMap.get(url);
    if (!finding) return;

    const badge = document.createElement("div");
    badge.className = "fcg-badge";
    badge.textContent = `Fake Content Risk: ${finding.risk_level.toUpperCase()} (${Math.round(
      finding.final_score * 100
    )}%)`;

    badge.style.position = "absolute";
    badge.style.zIndex = "2147483647";
    badge.style.background =
      finding.risk_level === "high"
        ? "rgba(208, 0, 0, 0.85)"
        : finding.risk_level === "medium"
        ? "rgba(255, 152, 0, 0.85)"
        : "rgba(0, 128, 72, 0.85)";
    badge.style.color = "white";
    badge.style.padding = "4px 8px";
    badge.style.borderRadius = "8px";
    badge.style.font = "600 12px 'Segoe UI', sans-serif";
    badge.style.pointerEvents = "none";

    const rect = el.getBoundingClientRect();
    badge.style.left = `${window.scrollX + rect.left + 8}px`;
    badge.style.top = `${window.scrollY + rect.top + 8}px`;

    document.body.appendChild(badge);
  });
}

function renderSingleToastResult(finding) {
  if (!finding) return;
  ensureToast(
    `Selected media risk: ${finding.risk_level.toUpperCase()} (${Math.round(finding.final_score * 100)}%)`
  );
  hideToast(4200);
}

document.addEventListener("mousemove", onPickMouseMove, true);
document.addEventListener("click", onPickClick, true);
document.addEventListener("keydown", onPickKeyDown, true);

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type === "FCG_COLLECT_MEDIA") {
    sendResponse({ mediaUrls: collectMediaUrls() });
  }

  if (message.type === "FCG_RENDER_BADGES") {
    renderBadges(message.findings || []);
    sendResponse({ ok: true });
  }

  if (message.type === "FCG_START_PICK_MODE") {
    startPickMode();
    sendResponse({ ok: true });
  }

  if (message.type === "FCG_SHOW_PICK_RESULT") {
    renderSingleToastResult(message.finding || null);
    sendResponse({ ok: true });
  }
});
