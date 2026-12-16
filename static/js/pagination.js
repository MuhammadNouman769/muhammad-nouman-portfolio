(function () {
  var pending = false;
  var announcement = document.getElementById('pagination-announcement');

  function getTarget(nav, doc) {
    var targetId = nav && nav.dataset.targetId;
    if (targetId) return doc.getElementById(targetId);
    return doc.querySelector('.main .content') || doc.querySelector('main#main') || doc.querySelector('main');
  }

  function setStatus(nav, message, isError) {
    var status = nav && nav.querySelector('.pgn-status');
    if (!status) return;
    status.hidden = !message;
    status.textContent = message;
    status.classList.toggle('is-error', Boolean(isError));
  }

  function loadPage(url, nav, pushHistory) {
    if (pending) return;
    pending = true;
    var currentTarget = getTarget(nav, document);
    nav.setAttribute('aria-busy', 'true');
    if (currentTarget) {
      currentTarget.setAttribute('aria-busy', 'true');
      currentTarget.classList.add('pgn-loading');
    }
    setStatus(nav, 'Loading page…', false);

    fetch(url.href, {
      headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
      credentials: 'same-origin'
    }).then(function (response) {
      if (!response.ok) throw new Error('The requested page could not be loaded.');
      return response.text();
    }).then(function (html) {
      var incoming = new DOMParser().parseFromString(html, 'text/html');
      var incomingTarget = getTarget(nav, incoming);
      if (!currentTarget || !incomingTarget) throw new Error('The page content could not be updated.');

      currentTarget.innerHTML = incomingTarget.innerHTML;
      currentTarget.classList.remove('pgn-loading');
      currentTarget.classList.remove('pgn-page-enter');
      currentTarget.classList.add('pgn-page-enter');
      if (incoming.title) document.title = incoming.title;
      var incomingDescription = incoming.querySelector('meta[name="description"]');
      var currentDescription = document.querySelector('meta[name="description"]');
      if (incomingDescription && currentDescription) {
        currentDescription.content = incomingDescription.content;
      }
      if (pushHistory) window.history.pushState({}, '', url.href);
      var loadedNav = currentTarget.querySelector('[data-pagination]');
      if (loadedNav) loadedNav.removeAttribute('aria-busy');
      if (announcement) {
        var current = currentTarget.querySelector('.pgn-compact');
        announcement.textContent = current ? current.textContent.trim() + ' loaded.' : 'Page loaded.';
      }
      currentTarget.setAttribute('tabindex', '-1');
      currentTarget.focus({ preventScroll: true });
      currentTarget.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
        block: 'start'
      });
    }).catch(function (error) {
      nav.removeAttribute('aria-busy');
      if (currentTarget) {
        currentTarget.removeAttribute('aria-busy');
        currentTarget.classList.remove('pgn-loading');
      }
      setStatus(nav, error.message || 'Could not load this page. Please try again.', true);
      console.error('Pagination request failed:', error);
    }).finally(function () {
      if (currentTarget) currentTarget.removeAttribute('aria-busy');
      pending = false;
    });
  }

  document.addEventListener('click', function (event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var link = event.target.closest('.pgn a[href]');
    if (!link || link.target === '_blank') return;
    var url = new URL(link.href, window.location.href);
    if (url.origin !== window.location.origin) return;
    var nav = link.closest('[data-pagination]');
    if (!nav) return;
    event.preventDefault();
    loadPage(url, nav, true);
  });

  window.addEventListener('popstate', function () {
    var nav = document.querySelector('[data-pagination]');
    if (nav) loadPage(new URL(window.location.href), nav, false);
  });
})();
