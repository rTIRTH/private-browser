// T-Engine branding for SearXNG pages (logo + name). Colors come from tengine.css.
(function () {
  var P = '<path class="te-a" d="M16 3l11 4v8c0 7-4.6 12-11 14C9.6 27 5 22 5 15V7z"/>' +
          '<circle class="te-c" cx="15" cy="14" r="4.5" fill="none" stroke-width="2.2"/>' +
          '<path class="te-c" d="M18.5 17.5L22 21" stroke-width="2.2" stroke-linecap="round"/>';
  function mark(s) {
    return '<svg class="te-mark" width="' + s + '" height="' + s + '" viewBox="0 0 32 32">' + P + '</svg>';
  }
  var WORD = '<span class="te-word">' + mark(44) + '<span>T-Engine</span></span>';
  function brand() {
    var l = document.getElementById('search_logo');
    if (l && !l.dataset.te) { l.dataset.te = 1; l.innerHTML = mark(34); }
    document.querySelectorAll('.title, h1.title').forEach(function (e) {
      if (!e.dataset.te && /^\s*searxng\s*$/i.test(e.textContent)) { e.dataset.te = 1; e.innerHTML = WORD; }
    });
    // Preferences / About pages show SearXNG's blue logo as an image in the header
    document.querySelectorAll('img.logo, header img').forEach(function (img) {
      if (img.dataset.te || !/searxng/i.test((img.getAttribute('src') || '') + (img.alt || ''))) return;
      var s = document.createElement('span');
      s.className = 'te-word te-small';
      s.innerHTML = mark(36) + '<span>T-Engine</span>';
      img.replaceWith(s);
    });
    document.title = document.title.replace(/SearXNG|PrivateSearch/g, 'T-Engine');
  }
  function rename() {
    // Only on SearXNG's own pages (never touch search results)
    if (!/^\/(preferences|about|info|stats)?(\/.*)?$/.test(location.pathname)) return;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, list = [];
    while ((n = w.nextNode())) {
      var p = n.parentNode;
      if (/SearXNG/.test(n.nodeValue) && p && !p.closest('footer,script,style,#results,.result,#sidebar,.infobox')) list.push(n);
    }
    list.forEach(function (t) { t.nodeValue = t.nodeValue.replace(/SearXNG/g, 'T-Engine'); });
  }
  function footer() {
    var f = document.querySelector('footer');
    if (f && !f.dataset.te) {
      f.dataset.te = 1;
      f.innerHTML = '<p>T-Engine: private search built on <a href="https://github.com/searxng/searxng">SearXNG</a> ' +
        '(AGPL-3.0)<br><a href="https://github.com/rTIRTH/private-browser">Source code</a></p>';
    }
  }
  function all() { brand(); rename(); footer(); }
  all();
  document.addEventListener('DOMContentLoaded', all);
})();
