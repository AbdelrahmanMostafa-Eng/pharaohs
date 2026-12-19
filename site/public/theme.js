// Applies a stored theme before first paint (loaded as a blocking file because the CSP forbids inline scripts),
// then wires the theme button. Without JavaScript the site follows the system setting.
(function () {
  var d = document.documentElement;
  d.classList.add("js");
  try {
    var t = localStorage.getItem("theme");
    if (t === "light" || t === "dark") d.dataset.theme = t;
    // The header drops in on the first page of a visit only (head.css; never under reduced motion).
    if (!sessionStorage.getItem("seen")) {
      d.classList.add("head-intro");
      sessionStorage.setItem("seen", "1");
    }
  } catch (e) {}
  // The browser's own bar follows a theme chosen here, not only the system setting the meta tags name.
  function bar() {
    var t = d.dataset.theme;
    if (!t) return;
    var m = document.querySelectorAll('meta[name="theme-color"]');
    for (var i = 0; i < m.length; i++) m[i].setAttribute("content", t === "dark" ? "#0a0a0a" : "#ebebeb");
  }
  document.addEventListener("DOMContentLoaded", function () {
    bar();
    var b = document.querySelector("[data-theme-toggle]");
    if (!b) return;
    var mq = matchMedia("(prefers-color-scheme: dark)");
    function cur() { return d.dataset.theme || (mq.matches ? "dark" : "light"); }
    function label() {
      var next = cur() === "dark" ? "light" : "dark";
      var l = b.querySelector("[data-theme-label]");
      if (l) l.textContent = next === "dark" ? "Dark theme" : "Light theme";
      b.setAttribute("aria-label", "Switch to the " + next + " theme");
    }
    b.hidden = false;
    label();
    // With no theme chosen the site follows the system, so the label follows it too when it changes.
    if (mq.addEventListener) mq.addEventListener("change", label);
    b.addEventListener("click", function () {
      var n = cur() === "dark" ? "light" : "dark";
      function apply() {
        d.dataset.theme = n;
        try { localStorage.setItem("theme", n); } catch (e) {}
        label();
        bar();
      }
      // Where the browser has view transitions, the new theme opens in a circle from the button.
      if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) return apply();
      var r = b.getBoundingClientRect();
      var x = r.left + r.width / 2, y = r.top + r.height / 2;
      var far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
      d.classList.add("theme-vt");
      var vt = document.startViewTransition(apply);
      vt.ready.then(function () {
        d.animate(
          { clipPath: ["circle(0px at " + x + "px " + y + "px)", "circle(" + far + "px at " + x + "px " + y + "px)"] },
          { duration: 700, easing: "cubic-bezier(0.16, 1, 0.3, 1)", pseudoElement: "::view-transition-new(root)" }
        );
      }, function () {});
      function end() { d.classList.remove("theme-vt"); }
      vt.finished.then(end, end);
    });
  });
})();
