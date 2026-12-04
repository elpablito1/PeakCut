/* The language of PeakCut's pages.
   The pages are written in English. Another language is a dictionary of those English phrases (web/i18n-<lang>.js):
   as text appears on the page, each phrase found in it is swapped for its translation. A phrase with something
   filled in ("Downloading {}%") matches whatever was filled in. Nothing is sent anywhere; the choice is kept in this
   browser. Clips, captions and what people typed are never touched. */
(() => {
  const KEY = "peakcut_ui_lang", LANGS = {en: "English", ru: "Русский"};
  let lang = "";
  try { lang = localStorage.getItem(KEY) || ""; } catch {}
  if (!LANGS[lang]) lang = /^ru\b/i.test(navigator.language || "") ? "ru" : "en";   // first visit: the browser's language
  document.documentElement.lang = lang;

  const exact = new Map(), patterns = [], seen = new Map(), missing = new Set();
  let debug = false;
  try { debug = !!localStorage.getItem("peakcut_i18n_debug"); } catch {}

  // Russian (and other) plurals: {0:клип|клипа|клипов} picks the form for the number in the first gap.
  const plural = (n, forms) => {
    const f = forms.split("|"), a = Math.abs(parseInt(n, 10)) || 0;
    if (f.length < 3) return f[a === 1 ? 0 : f.length - 1];
    return a % 10 === 1 && a % 100 !== 11 ? f[0] : a % 10 >= 2 && a % 10 <= 4 && (a % 100 < 10 || a % 100 >= 20) ? f[1] : f[2];
  };
  const fill = (to, gaps) => {
    let i = 0;
    return to.replace(/\{(\d*)(?::([^}]*))?\}/g, (_, n, forms) => {
      const v = gaps[n === "" ? i++ : +n] ?? "";
      return forms != null ? plural(v, forms) : (exact.get(v.trim()) ?? v);
    });
  };
  const add = words => {
    for (const [from, to] of Object.entries(words)) {
      if (!/\{#?\}/.test(from)) { exact.set(from, to); continue; }
      // {} is anything filled in; {#} only a number ("12", "1,200", "3.4K"), so "{#} of {#}" leaves "Call of Duty" alone
      const re = new RegExp("^" + from.split(/(\{#?\})/).map(s => s === "{}" ? "(.*?)" : s === "{#}" ? "(\\d[\\d,.\\s]*[KkMm]?)"
        : s.replace(/[.*+?^$()|[\]\\{}]/g, "\\$&")).join("") + "$");
      patterns.push([re, to]);
    }
    seen.clear();
  };

  // One piece of page text in, its translation out (null when there is none). Spaces around it are kept.
  const tr = text => {
    const t = text.replace(/\s+/g, " ").trim();
    if (!t || !/[A-Za-z]/.test(t)) return null;
    if (seen.has(t)) { const v = seen.get(t); return v == null ? null : text.match(/^\s*/)[0] + v + text.match(/\s*$/)[0]; }
    let out = exact.get(t) ?? null;
    if (out == null) for (const [re, to] of patterns) { const m = t.match(re); if (m) { out = fill(to, m.slice(1)); break; } }
    seen.set(t, out);
    if (out == null && debug) missing.add(t);
    return out == null ? null : text.match(/^\s*/)[0] + out + text.match(/\s*$/)[0];
  };

  const SKIP = "script,style,textarea,input,code,pre,[contenteditable],[data-no-tr]";
  const ATTRS = ["title", "placeholder", "aria-label"];
  const done = new WeakMap();   // node -> the text we last put there, so our own change isn't translated again
  const textNode = n => {
    if (done.get(n) === n.data || n.parentElement?.closest(SKIP)) return;
    const v = tr(n.data);
    if (v != null && v !== n.data) { n.data = v; done.set(n, v); }
  };
  const attrs = el => {
    if (!el.matches("input,textarea") && el.closest(SKIP)) return;   // a field's own hint is page text; its value isn't
    for (const a of ATTRS) {
      const cur = el.getAttribute(a);
      if (cur == null || done.get(el)?.[a] === cur) continue;
      const v = tr(cur);
      if (v != null && v !== cur) { el.setAttribute(a, v); done.set(el, {...done.get(el), [a]: v}); }
    }
  };
  const walk = root => {
    if (root.nodeType === 3) return textNode(root);
    if (root.nodeType !== 1) return;
    attrs(root);
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = w.nextNode(); n; n = w.nextNode()) n.nodeType === 3 ? textNode(n) : attrs(n);
  };

  window.uiLang = {
    lang, langs: LANGS, add, tr, missing,
    set(l) { try { localStorage.setItem(KEY, l); } catch {} location.reload(); },
  };
  if (lang === "en") return;
  // the dictionary, before the page itself (this runs while the page is still being read, so it waits for it)
  document.write(`<script src="/assets/i18n-${lang}.js"><\/script>`);
  // Changes are handled before the page is drawn on screen, so English never flashes up.
  new MutationObserver(list => {
    for (const m of list) {
      if (m.type === "childList") m.addedNodes.forEach(walk);
      else if (m.type === "characterData") textNode(m.target);
      else attrs(m.target);
    }
  }).observe(document.documentElement, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  document.addEventListener("DOMContentLoaded", () => walk(document.documentElement));
})();
