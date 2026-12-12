// Finviz filter code capture
// Run in the browser console on https://finviz.com/screener/stocks?ft=4
// It picks each option of the filters in TARGETS, reads the code from the URL,
// and stores the result in window.finvizCodes. Reload the page afterwards.
// Then run on its own line:  copy(JSON.stringify(finvizCodes, null, 2))
// Save the result as finviz_raw/verified_codes_<date>.json and merge it into finviz_map.json.

(async () => {
  // Filter keys to capture. Use the key from the screener URL, like fa_pe or ta_rsi.
  const TARGETS = ["ta_rsi"];

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const press = (el) => ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]
    .forEach((t) => el.dispatchEvent(new MouseEvent(t, { bubbles: true })));
  const esc = async () => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); await sleep(120); };
  const codeNow = (key) => ((new URL(location.href).searchParams.get("f") || "")
    .split(",").find((t) => t.startsWith(key + "_")) || "").slice(key.length + 1) || null;

  const out = {};
  for (const key of TARGETS) {
    const btn = document.getElementById(`screener-filter-${key}`);
    if (!btn || btn.disabled) { console.warn("Not on screen or Elite only:", key); continue; }
    out[key] = [];
    for (let n = 1; n < 300; n++) {                       // option 0 is "Any"
      press(btn);
      let li = null;
      for (let i = 0; i < 15 && !li; i++) { await sleep(70); li = document.getElementById(`${btn.id}-option-${n}`); }
      if (!li) {                                          // long lists only draw visible rows, so scroll
        const vp = document.getElementById(`${btn.id}-popover`);
        for (let s = 0; s < 40 && vp && !li; s++) {
          const top = vp.scrollTop; vp.scrollTop += 200; await sleep(70);
          li = document.getElementById(`${btn.id}-option-${n}`);
          if (vp.scrollTop === top) break;
        }
      }
      if (!li) { await esc(); break; }
      const label = li.innerText.trim();
      if (/Elite only|^Custom/.test(label)) { await esc(); continue; }
      const before = location.href;
      press(li);
      for (let i = 0; i < 30 && location.href === before; i++) await sleep(50);
      out[key].push({ n, label, code: codeNow(key) });
      await sleep(150);                                   // be gentle with Finviz
    }
    console.log(key, out[key].length, "options,", out[key].filter((o) => !o.code).length, "missing");
  }
  window.finvizCodes = out;
  console.log("DONE. Run on its own line:  copy(JSON.stringify(finvizCodes, null, 2))");
})();
