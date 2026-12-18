// Applies a stored theme before first paint (loaded as a blocking file because the CSP forbids inline scripts),
// then wires the theme button. Without JavaScript the site follows the system setting.
(function () {
  var d = document.documentElement;
  d.classList.add("js");
  try {
    var t = localStorage.getItem("theme");
    if (t === "light" || t === "dark") d.dataset.theme = t;
  } catch (e) {}
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.querySelector("[data-theme-toggle]");
    if (!b) return;
    var mq = matchMedia("(prefers-color-scheme: dark)");
    function cur() { return d.dataset.theme || (mq.matches ? "dark" : "light"); }
    function label() {
      var next = cur() === "dark" ? "light" : "dark";
      b.textContent = next === "dark" ? "Dark" : "Light";
      b.setAttribute("aria-label", "Switch to the " + next + " theme");
    }
    b.hidden = false;
    label();
    b.addEventListener("click", function () {
      var n = cur() === "dark" ? "light" : "dark";
      d.dataset.theme = n;
      try { localStorage.setItem("theme", n); } catch (e) {}
      label();
    });
  });
})();
