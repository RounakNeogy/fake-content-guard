const scanBtn = document.getElementById("scanBtn");
const pickBtn = document.getElementById("pickBtn");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");
const apiUrlInput = document.getElementById("apiUrl");

chrome.storage.sync.get(["fcg_api_url"], (stored) => {
  if (stored.fcg_api_url) apiUrlInput.value = stored.fcg_api_url;
});

function setStatus(text) {
  statusEl.textContent = text;
}

function riskTag(level) {
  return `<span class="tag ${level}">${level.toUpperCase()}</span>`;
}

function truncate(url, max = 65) {
  if (url.length <= max) return url;
  return `${url.slice(0, max - 3)}...`;
}

function renderResults(results) {
  resultsEl.innerHTML = "";
  if (!results.length) {
    resultsEl.innerHTML = "<li>No media found on this page.</li>";
    return;
  }

  results.forEach((r) => {
    const li = document.createElement("li");
    li.innerHTML = `
      ${riskTag(r.risk_level)} <strong>${Math.round(r.final_score * 100)}%</strong>
      <div>${r.verdict}</div>
      <div title="${r.media_url}">${truncate(r.media_url)}</div>
    `;
    resultsEl.appendChild(li);
  });
}

function renderLastPickedResult() {
  chrome.storage.local.get(["fcg_last_picked_result"], (stored) => {
    const last = stored.fcg_last_picked_result;
    if (!last) return;
    renderResults([last]);
    setStatus("Showing last picked image result.");
  });
}

function analyzeUrls(urls, tab, apiBase) {
  setStatus(`Analyzing ${Math.min(urls.length, 8)} assets...`);

  chrome.runtime.sendMessage(
    { type: "FCG_ANALYZE_MEDIA", mediaUrls: urls.slice(0, 8), sourceUrl: tab.url, apiBase },
    (payload) => {
      const resultList = payload?.results || [];
      renderResults(resultList);
      setStatus(`Done. ${resultList.length} assets scored.`);
      chrome.tabs.sendMessage(tab.id, { type: "FCG_RENDER_BADGES", findings: resultList });
    }
  );
}

scanBtn.addEventListener("click", async () => {
  const apiBase = apiUrlInput.value.trim() || "http://localhost:8080";
  chrome.storage.sync.set({ fcg_api_url: apiBase });

  setStatus("Collecting media from tab...");
  resultsEl.innerHTML = "";

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) {
    setStatus("No active tab found.");
    return;
  }

  chrome.tabs.sendMessage(tab.id, { type: "FCG_COLLECT_MEDIA" }, async (res) => {
    const urls = res?.mediaUrls || [];
    if (!urls.length) {
      setStatus("No image/video URLs found on this page.");
      renderResults([]);
      return;
    }

    analyzeUrls(urls, tab, apiBase);
  });
});

pickBtn.addEventListener("click", async () => {
  const apiBase = apiUrlInput.value.trim() || "http://localhost:8080";
  chrome.storage.sync.set({ fcg_api_url: apiBase });
  setStatus("Pick mode started. Click any image/video on the page.");

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) {
    setStatus("No active tab found.");
    return;
  }

  chrome.tabs.sendMessage(tab.id, { type: "FCG_START_PICK_MODE", apiBase }, (resp) => {
    if (chrome.runtime.lastError) {
      setStatus("Unable to start pick mode on this tab.");
      return;
    }
    if (!resp?.ok) {
      setStatus("Could not activate pick mode.");
      return;
    }
    setStatus("Click image/video now. Result will appear on page and in popup.");
  });
});

renderLastPickedResult();
