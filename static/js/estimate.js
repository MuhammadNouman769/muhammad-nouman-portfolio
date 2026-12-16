(function () {
  var f = document.getElementById('est-form'); if (!f) return;
  var range = document.getElementById('est-range'), days = document.getElementById('est-days'), cur = f.dataset.cur || '$';
  var timer;
  function fmt(n) { return cur + n.toLocaleString('en-US'); }
  function calc() {
    var fd = new FormData(f); fd.delete('website');
    if (!fd.get('type')) { range.textContent = '—'; days.textContent = '—'; return; }
    fetch(f.dataset.calcUrl, { method: 'POST', body: fd, headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { return r.json(); })
      .then(function (d) { if (d.ok) { range.textContent = fmt(d.low) + ' – ' + fmt(d.high); days.textContent = '≈ ' + d.days + ' ' + (f.dataset.daysLabel || 'working days'); } });
  }
  f.addEventListener('change', function () { clearTimeout(timer); timer = setTimeout(calc, 120); });
  calc();
})();
