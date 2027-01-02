(function () {
  function showFeedback(target, message, isError) {
    target.textContent = message;
    target.classList.toggle('is-error', Boolean(isError));
  }

  function likeForm(form) {
    var button = form.querySelector('[data-like-button]');
    var count = form.querySelector('[data-like-count]');
    var feedback = form.querySelector('[data-like-feedback]');
    var previous = button.getAttribute('aria-pressed') === 'true';
    button.disabled = true;
    feedback.textContent = '';
    var body = new URLSearchParams(new FormData(form));
    body.set('liked', String(!previous));
    fetch(form.action, {
      method: 'POST',
      body: body,
      headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) throw new Error(data.message || 'Could not update your like. Please try again.');
        return data;
      });
    }).then(function (data) {
      button.setAttribute('aria-pressed', String(data.liked));
      button.setAttribute('aria-label', data.liked ? 'Unlike' : 'Like');
      button.classList.toggle('is-liked', data.liked);
      button.querySelector('[data-like-label]').textContent = data.liked ? 'Liked' : 'Like';
      count.textContent = data.count;
    }).catch(function (error) {
      showFeedback(feedback, error.message || 'Could not update your like. Please try again.', true);
    }).finally(function () {
      button.disabled = false;
    });
  }

  function commentSection(section) {
    var form = section.querySelector('[data-comment-form]');
    var list = section.querySelector('[data-comment-list]');
    var parent = form.elements.parent;
    var text = form.elements.text;
    var replying = section.querySelector('[data-comment-replying]');
    var cancel = section.querySelector('[data-comment-cancel]');
    var feedback = section.querySelector('[data-comment-feedback]');
    var submit = form.querySelector('[type=submit]');

    section.addEventListener('click', function (event) {
      var reply = event.target.closest('[data-comment-reply]');
      if (reply && section.contains(reply)) {
        parent.value = reply.dataset.commentReply;
        replying.hidden = false;
        replying.textContent = 'Replying to ' + reply.closest('.discussion-comment').querySelector('.discussion-name').textContent;
        cancel.hidden = false;
        submit.textContent = 'Post reply';
        text.focus();
        form.scrollIntoView({ behavior: 'smooth', block: 'center' });
        return;
      }
      if (event.target.closest('[data-comment-cancel]')) {
        parent.value = '';
        replying.hidden = true;
        replying.textContent = '';
        cancel.hidden = true;
        submit.textContent = 'Post comment';
      }
    });

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      feedback.hidden = true;
      submit.disabled = true;
      var name = form.elements.name.value;
      var body = new URLSearchParams(new FormData(form));
      fetch(section.dataset.commentsUrl, {
        method: 'POST',
        body: body,
        headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
      }).then(function (response) {
        return response.json().then(function (data) {
          if (!response.ok) {
            var message = data.message || Object.values(data.errors || {}).join(' ');
            throw new Error(message || 'Could not post your comment. Please try again.');
          }
          return data;
        });
      }).then(function (data) {
        var empty = list.querySelector('[data-comment-empty]');
        if (empty) empty.remove();
        if (data.parent_id) {
          var parentComment = list.querySelector('[data-comment-id="' + data.parent_id + '"]');
          var replies = parentComment.querySelector('.discussion-replies');
          if (!replies) {
            replies = document.createElement('div');
            replies.className = 'discussion-replies';
            parentComment.querySelector('.discussion-content').appendChild(replies);
          }
          replies.insertAdjacentHTML('beforeend', data.html);
        } else {
          list.insertAdjacentHTML('beforeend', data.html);
        }
        var count = section.querySelector('[data-comment-count]');
        count.textContent = Number(count.textContent) + 1;
        form.reset();
        form.elements.name.value = name;
        parent.value = '';
        replying.hidden = true;
        replying.textContent = '';
        cancel.hidden = true;
        submit.textContent = 'Post comment';
        showFeedback(feedback, 'Your comment has been posted.', false);
      }).catch(function (error) {
        feedback.hidden = false;
        showFeedback(feedback, error.message || 'Could not post your comment. Please try again.', true);
      }).finally(function () {
        submit.disabled = false;
      });
    });
  }

  document.addEventListener('submit', function (event) {
    var form = event.target.closest('[data-like-form]');
    if (!form) return;
    event.preventDefault();
    likeForm(form);
  });

  document.querySelectorAll('[data-comment-section]').forEach(commentSection);
})();
