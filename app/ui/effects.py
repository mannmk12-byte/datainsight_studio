"""
Minimal UI effect helper.

The ambient particle network and cursor spotlight have been removed for a clean,
fast, gradient-free look. The only remaining effect is a subtle animated count-up
on KPI numbers. This also removes any older ambient effects that may already be
injected into the page from a previous version.

Injected via a hidden component that reaches into the parent Streamlit document.
"""


def fx_html() -> str:
    return """
<script>
(function () {
  try {
    var doc = window.parent.document, win = window.parent;

    // Remove any previously-injected ambient effects (particles / spotlight / styles)
    ['di-fx-canvas', 'di-spotlight', 'di-fx-style'].forEach(function (id) {
      var n = doc.getElementById(id);
      if (n && n.parentNode) n.parentNode.removeChild(n);
    });

    // Non-blocking Google Fonts loader (replaces the blocking @import in CSS)
    if (!doc.getElementById('di-gfonts')) {
      var pre1 = doc.createElement('link');
      pre1.rel = 'preconnect'; pre1.href = 'https://fonts.googleapis.com';
      doc.head.appendChild(pre1);
      var pre2 = doc.createElement('link');
      pre2.rel = 'preconnect'; pre2.href = 'https://fonts.gstatic.com'; pre2.crossOrigin = '';
      doc.head.appendChild(pre2);
      var lnk = doc.createElement('link');
      lnk.id = 'di-gfonts'; lnk.rel = 'stylesheet';
      lnk.href = 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Sora:wght@600;700;800&display=swap';
      doc.head.appendChild(lnk);
    }

    // Subtle animated count-up on KPI numbers
    var vals = doc.querySelectorAll('.kpi .value');
    vals.forEach(function (el) {
      if (el.dataset.counted) return;
      el.dataset.counted = '1';
      var raw = el.textContent.trim();
      var num = parseFloat(raw.replace(/[, ]/g, ''));
      if (isNaN(num)) return;
      var suffix = raw.replace(/[0-9.,\\s-]/g, '');
      var isInt = Number.isInteger(num);
      var t0 = performance.now(), dur = 1000;
      function tick(t) {
        var k = Math.min(1, (t - t0) / dur);
        var e = 1 - Math.pow(1 - k, 3);
        var cur = num * e;
        el.textContent = (isInt ? Math.round(cur).toLocaleString()
                                : cur.toFixed(1)) + suffix;
        if (k < 1) win.requestAnimationFrame(tick);
      }
      win.requestAnimationFrame(tick);
    });
  } catch (err) { /* optional */ }
})();
</script>
"""
