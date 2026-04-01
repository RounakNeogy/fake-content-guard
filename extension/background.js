async function analyzeOne(apiBase, mediaUrl, sourceUrl) {
  const response = await fetch(`${apiBase}/analyze-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      media_url: mediaUrl,
      source_url: sourceUrl,
      claimed_caption: null,
    }),
  });

  if (!response.ok) return null;
  const data = await response.json();
  return { ...data, media_url: mediaUrl };
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type !== "FCG_ANALYZE_MEDIA" && message.type !== "FCG_PICKED_MEDIA") return;

  const run = async () => {
    if (message.type === "FCG_ANALYZE_MEDIA") {
      const apiBase = message.apiBase || "http://localhost:8080";
      const results = [];

      try {
        for (const mediaUrl of message.mediaUrls || []) {
          const result = await analyzeOne(apiBase, mediaUrl, message.sourceUrl);
          if (result) results.push(result);
        }
      } catch (_err) {
        // Keep scanning remaining assets.
      }

      results.sort((a, b) => b.final_score - a.final_score);
      sendResponse({ results });
      return;
    }

    const stored = await chrome.storage.sync.get(["fcg_api_url"]);
    const apiBase = stored.fcg_api_url || "http://localhost:8080";
    const result = await analyzeOne(apiBase, message.mediaUrl, message.sourceUrl);
    if (!result) {
      sendResponse({ ok: false });
      return;
    }

    await chrome.storage.local.set({ fcg_last_picked_result: result });
    if (sender.tab?.id) {
      chrome.tabs.sendMessage(sender.tab.id, { type: "FCG_RENDER_BADGES", findings: [result] });
      chrome.tabs.sendMessage(sender.tab.id, { type: "FCG_SHOW_PICK_RESULT", finding: result });
    }
    sendResponse({ ok: true, result });
  };

  run();
  return true;
});
