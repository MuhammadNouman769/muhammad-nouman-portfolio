(function () {
  var body = document.querySelector('.art-body'); if (!body) return;
  // copy button on every code block
  body.querySelectorAll('pre').forEach(function (pre) {
    if (pre.querySelector('.code-copy')) return;
    var b = document.createElement('button'); b.type = 'button'; b.className = 'code-copy'; b.textContent = 'Copy';
    b.addEventListener('click', function () {
      var code = pre.querySelector('code') || pre;
      var done = function () { var t = b.textContent; b.textContent = 'Copied'; setTimeout(function () { b.textContent = t; }, 1400); };
      if (navigator.clipboard) navigator.clipboard.writeText(code.innerText).then(done); else { var r = document.createRange(); r.selectNodeContents(code); var s = getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand('copy'); s.removeAllRanges(); done(); }
    });
    pre.style.position = 'relative'; pre.appendChild(b);
  });
  // reading progress for the article itself, with minutes left
  var bar = document.createElement('div'); bar.className = 'art-progress'; bar.innerHTML = '<i></i><span></span>'; document.body.appendChild(bar);
  var fill = bar.querySelector('i'), label = bar.querySelector('span');
  var total = parseInt(body.dataset.minutes || '0', 10);
  function tick() {
    var r = body.getBoundingClientRect(), h = r.height - innerHeight * .5;
    var p = Math.max(0, Math.min(1, (-r.top + innerHeight * .25) / Math.max(h, 1)));
    fill.style.transform = 'scaleX(' + p + ')'; bar.classList.toggle('on', r.top < 80 && r.bottom > 200);
    if (total) { var left = Math.max(0, Math.ceil(total * (1 - p))); label.textContent = left ? left + ' min left' : 'Done'; }
  }
  addEventListener('scroll', tick, { passive: true }); tick();
  // highlight the section being read in the table of contents
  var links = document.querySelectorAll('.toc a[href^="#"]'); if (!links.length || !('IntersectionObserver' in window)) return;
  var map = {}; links.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting && map[e.target.id]) { links.forEach(function (a) { a.removeAttribute('aria-current'); }); map[e.target.id].setAttribute('aria-current', 'true'); } });
  }, { rootMargin: '-15% 0px -70% 0px' });
  body.querySelectorAll('h2[id], h3[id]').forEach(function (h) { io.observe(h); });
})();
