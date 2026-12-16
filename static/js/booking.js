(function () {
  var form = document.getElementById('book-form');
  if (!form) return;
  var days = document.getElementById('cal-days'), box = document.getElementById('cal-slots');
  var start = document.getElementById('id_start'), btn = document.getElementById('book-submit');
  var url = form.dataset.slotsUrl;
  function pickSlot(b) {
    box.querySelectorAll('.cal-slot').forEach(function (x) { x.setAttribute('aria-checked', 'false'); });
    b.setAttribute('aria-checked', 'true'); start.value = b.dataset.value; btn.disabled = false;
  }
  function load(date) {
    start.value = ''; btn.disabled = true; box.innerHTML = '<p class="muted">…</p>';
    fetch(url + '?date=' + encodeURIComponent(date), { headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        box.innerHTML = '';
        if (!d.slots.length) { box.innerHTML = '<p class="muted">' + (box.dataset.none || 'No free times on this day. Try another.') + '</p>'; return; }
        d.slots.forEach(function (s) {
          var b = document.createElement('button'); b.type = 'button'; b.className = 'cal-slot'; b.setAttribute('role', 'radio');
          b.setAttribute('aria-checked', 'false'); b.dataset.value = s.value; b.textContent = s.label;
          b.addEventListener('click', function () { pickSlot(b); }); box.appendChild(b);
        });
      }).catch(function () { box.innerHTML = '<p class="muted">Could not load times. Please refresh.</p>'; });
  }
  days.addEventListener('click', function (e) {
    var b = e.target.closest('.cal-day'); if (!b) return;
    days.querySelectorAll('.cal-day').forEach(function (x) { x.setAttribute('aria-checked', 'false'); });
    b.setAttribute('aria-checked', 'true'); load(b.dataset.date);
  });
  form.addEventListener('submit', function (e) { if (!start.value) { e.preventDefault(); } });
  if (start.value) { btn.disabled = false; }
})();
