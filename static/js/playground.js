(function () {
  var root = document.getElementById('pg'); if (!root) return;
  var eps = JSON.parse(root.dataset.endpoints);
  var $ = function (id) { return document.getElementById(id); };
  var url = $('pg-url'), m = $('pg-m'), out = $('pg-out'), meta = $('pg-meta'), params = $('pg-params'), body = $('pg-body');
  var cur = null, last = '', tab = 'res', origin = location.origin;

  function esc(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function color(json) {
    return esc(json).replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?)/g, function (x) {
      var c = 'n'; if (/^"/.test(x)) c = /:$/.test(x) ? 'k' : 's'; else if (/true|false/.test(x)) c = 'b'; else if (/null/.test(x)) c = 'z'; return '<span class="j' + c + '">' + x + '</span>';
    });
  }
  function build() {
    if (!cur) return;
    var path = cur.path;
    if (cur.sample) Object.keys(cur.sample).forEach(function (k) { path = path.replace('{' + k + '}', cur.sample[k]); });
    var q = [];
    params.querySelectorAll('input').forEach(function (i) { if (i.value.trim()) q.push(encodeURIComponent(i.name) + '=' + encodeURIComponent(i.value.trim())); });
    url.value = origin + path + (q.length ? '?' + q.join('&') : '');
  }
  function curl() {
    var s = 'curl' + (cur.method === 'POST' ? ' -X POST -H "Content-Type: application/json" -d \'' + body.value.replace(/\s+/g, ' ') + '\'' : '') + ' "' + url.value + '"';
    return s;
  }
  function show() { out.innerHTML = tab === 'res' ? color(last) : esc(curl()); }
  function pick(i) {
    cur = eps[i]; m.textContent = cur.method; m.className = 'm ' + cur.method.toLowerCase();
    $('pg-about').textContent = cur.about; params.innerHTML = '';
    (cur.params || []).forEach(function (p) {
      var l = document.createElement('label'); l.innerHTML = '<span>' + p[0] + '</span><input name="' + p[0] + '" placeholder="' + p[1] + '" autocomplete="off">';
      l.querySelector('input').addEventListener('input', build); params.appendChild(l);
    });
    body.hidden = cur.method !== 'POST'; if (cur.body) body.value = cur.body;
    document.querySelectorAll('.pg-ep').forEach(function (b) { b.setAttribute('aria-current', String(+b.dataset.i === i)); });
    build(); last = ''; out.textContent = ''; meta.innerHTML = '<span>' + (root.dataset.hint || 'Press Send to see the response.') + '</span>';
  }
  function send() {
    var t0 = performance.now(), opts = { method: cur.method, headers: {} };
    if (cur.method === 'POST') { opts.headers['Content-Type'] = 'application/json'; opts.body = body.value; }
    meta.innerHTML = '<span>…</span>';
    fetch(url.value, opts).then(function (r) {
      return r.text().then(function (t) {
        var ms = Math.round(performance.now() - t0), pretty = t; try { pretty = JSON.stringify(JSON.parse(t), null, 2); } catch (e) {}
        last = pretty; meta.innerHTML = '<b class="st ' + (r.ok ? 'ok' : 'bad') + '">' + r.status + ' ' + (r.statusText || '') + '</b><span>' + ms + ' ms</span><span>' + (new Blob([t]).size) + ' B</span>';
        tab = 'res'; setTabs(); show();
      });
    }).catch(function () { meta.innerHTML = '<b class="st bad">Network error</b>'; });
  }
  function setTabs() { document.querySelectorAll('.pg-tabs button').forEach(function (b) { b.setAttribute('aria-selected', String(b.dataset.t === tab)); }); }
  document.querySelectorAll('.pg-ep').forEach(function (b) { b.addEventListener('click', function () { pick(+b.dataset.i); }); });
  document.querySelectorAll('.pg-tabs button').forEach(function (b) { b.addEventListener('click', function () { tab = b.dataset.t; setTabs(); if (tab === 'curl' || last) show(); }); });
  $('pg-send').addEventListener('click', send);
  url.addEventListener('keydown', function (e) { if (e.key === 'Enter') send(); });
  pick(0);
})();
