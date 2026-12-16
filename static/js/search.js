(function () {
  var dlg = document.getElementById('search-dlg'); if (!dlg) return;
  var q = document.getElementById('search-q'), list = document.getElementById('search-res'), timer, idx = -1, items = [];
  function open() { if (!dlg.open) dlg.showModal(); q.value = ''; list.innerHTML = ''; idx = -1; setTimeout(function () { q.focus(); }, 30); }
  function close() { if (dlg.open) dlg.close(); }
  function render(rows) {
    items = rows; idx = rows.length ? 0 : -1; list.innerHTML = '';
    if (!rows.length) { if (q.value.trim().length > 1) { var li = document.createElement('li'); li.className = 'sdlg-empty'; li.textContent = dlg.dataset.empty || 'No results.'; list.appendChild(li); } return; }
    rows.forEach(function (r, i) {
      var li = document.createElement('li'), a = document.createElement('a'); a.href = r.url; a.setAttribute('role', 'option');
      var t = document.createElement('span'); t.className = 'sdlg-t'; t.textContent = r.type;
      var b = document.createElement('b'); b.textContent = r.title; var s = document.createElement('small'); s.textContent = r.text || '';
      a.appendChild(t); a.appendChild(b); a.appendChild(s); li.appendChild(a); list.appendChild(li);
    });
    mark();
  }
  function mark() { list.querySelectorAll('a').forEach(function (a, i) { a.setAttribute('aria-selected', String(i === idx)); if (i === idx) a.scrollIntoView({ block: 'nearest' }); }); }
  q.addEventListener('input', function () {
    clearTimeout(timer); var v = q.value.trim();
    if (v.length < 2) { render([]); return; }
    timer = setTimeout(function () {
      fetch(dlg.dataset.url + '?q=' + encodeURIComponent(v), { headers: { 'X-Requested-With': 'fetch' } }).then(function (r) { return r.json(); }).then(function (d) { render(d.results || []); }).catch(function () {});
    }, 180);
  });
  q.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (items.length) { idx = (idx + 1) % items.length; mark(); } }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (items.length) { idx = (idx - 1 + items.length) % items.length; mark(); } }
    else if (e.key === 'Enter' && items[idx]) { e.preventDefault(); location.href = items[idx].url; }
  });
  dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target.closest('[data-close]')) close(); });
  document.addEventListener('keydown', function (e) {
    var tag = (e.target.tagName || '').toLowerCase(), typing = tag === 'input' || tag === 'textarea' || e.target.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); dlg.open ? close() : open(); }
    else if (e.key === '/' && !typing && !dlg.open) { e.preventDefault(); open(); }
  });
  document.querySelectorAll('[data-search]').forEach(function (b) { b.addEventListener('click', open); });
})();
