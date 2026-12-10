// Runs before first paint (external file => compatible with the nginx CSP `script-src 'self'`).
// Obsidian dark is the product's identity: it is the default regardless of the OS setting.
// Light mode is an explicit, remembered choice made with the toggle.
(function () {
  var t;
  try { t = localStorage.getItem("theme"); } catch (e) { /* storage blocked */ }
  document.documentElement.setAttribute("data-theme", t === "light" ? "light" : "dark");
})();
