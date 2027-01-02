(function () {
  var reviewForm = document.querySelector('.rv-form');
  var reviewList = document.querySelector('.rv-list');
  var tokens = {};
  var storageKey = 'book-review-management:' + window.location.pathname;
  var csrf = document.querySelector('[name="csrfmiddlewaretoken"]');
  var storageUnavailable = false;

  function tokenKey(kind, id) {
    return kind + ':' + id;
  }

  function rememberToken(kind, id, token) {
    tokens[tokenKey(kind, id)] = token;
    try {
      var saved = JSON.parse(sessionStorage.getItem(storageKey) || '{}');
      saved[tokenKey(kind, id)] = token;
      sessionStorage.setItem(storageKey, JSON.stringify(saved));
    } catch (error) {
      storageUnavailable = true;
      console.warn('Review management tokens are available only through their private links in this browser.');
    }
  }

  function forgetToken(kind, id) {
    delete tokens[tokenKey(kind, id)];
    try {
      var saved = JSON.parse(sessionStorage.getItem(storageKey) || '{}');
      delete saved[tokenKey(kind, id)];
      sessionStorage.setItem(storageKey, JSON.stringify(saved));
    } catch (error) {
      storageUnavailable = true;
      console.warn('A deleted review management token could not be cleared from this browser.');
    }
  }

  function loadTokens() {
    try {
      tokens = JSON.parse(sessionStorage.getItem(storageKey) || '{}');
    } catch (error) {
      tokens = {};
      storageUnavailable = true;
      console.warn('Review management tokens are available only through their private links in this browser.');
    }
    var match = window.location.hash.match(/^#manage-(review|reply)-(\d+)-([A-Za-z0-9_-]+)$/);
    if (match) rememberToken(match[1], match[2], match[3]);
  }

  function privateUrl(kind, id, token) {
    return window.location.origin + window.location.pathname + '#manage-' + kind + '-' + id + '-' + token;
  }

  function setFeedback(target, message, isError) {
    target.hidden = false;
    target.textContent = message;
    target.classList.toggle('error', Boolean(isError));
  }

  function setPrivateFeedback(target, message, kind, id, token) {
    target.hidden = false;
    target.replaceChildren();
    target.classList.remove('error');
    target.appendChild(document.createTextNode(
      message + (storageUnavailable ? ' Copy the private link now; this browser could not save it.' : ' ')
    ));
    var copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'rv-copy-link';
    copy.textContent = 'Copy your private management link';
    copy.addEventListener('click', function () {
      copyText(privateUrl(kind, id, token), copy);
    });
    target.appendChild(copy);
  }

  function copyText(value, button) {
    if (!navigator.clipboard || !navigator.clipboard.writeText) {
      button.textContent = 'Copy is unavailable here; copy the private link from your address bar.';
      return;
    }
    navigator.clipboard.writeText(value).then(function () {
      button.textContent = 'Private link copied';
    }).catch(function () {
      button.textContent = 'Could not copy. Copy the private link from your address bar.';
    });
  }

  function request(url, data) {
    var body = new FormData();
    Object.keys(data).forEach(function (key) { body.append(key, data[key]); });
    if (csrf && !body.has('csrfmiddlewaretoken')) body.append('csrfmiddlewaretoken', csrf.value);
    return fetch(url, {
      method: 'POST',
      body: body,
      headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
    }).then(function (response) {
      return response.text().then(function (text) {
        var result;
        try {
          result = JSON.parse(text);
        } catch (error) {
          throw { message: response.ok
            ? 'The server returned an unexpected response. Please refresh and try again.'
            : 'The server could not save this reply. Please refresh and try again.' };
        }
        if (!response.ok) throw result;
        return result;
      });
    });
  }

  function errorText(error) {
    if (error && error.message) return error.message;
    if (error && error.errors) {
      return Object.keys(error.errors).map(function (field) {
        return error.errors[field].map(function (item) { return item.message; }).join(' ');
      }).join(' ');
    }
    return 'Your request could not be completed. Please try again.';
  }

  function updateSummary(data) {
    var summary = document.querySelector('[data-review-summary]');
    if (!summary) return;
    summary.querySelector('[data-summary-stars]').textContent =
      '★'.repeat(data.rating_stars) + '☆'.repeat(5 - data.rating_stars);
    summary.querySelector('[data-summary-stars]').setAttribute('aria-label', data.rating_avg + ' / 5');
    summary.querySelector('[data-summary-average]').textContent = data.rating_avg;
    summary.querySelector('[data-summary-count]').textContent = data.rating_count;
    summary.hidden = data.rating_count === 0;
  }

  function createEditForm(kind, card) {
    var form = document.createElement('form');
    form.className = 'rv-edit-form';
    form.dataset.editForm = kind;

    var nameLabel = document.createElement('label');
    nameLabel.textContent = 'Your name';
    var nameInput = document.createElement('input');
    nameInput.name = 'name';
    nameInput.maxLength = 60;
    nameInput.required = true;
    nameInput.value = card.dataset.name || '';
    nameLabel.appendChild(nameInput);
    form.appendChild(nameLabel);

    if (kind === 'review') {
      var ratingLabel = document.createElement('label');
      ratingLabel.textContent = 'Rating';
      var rating = document.createElement('select');
      rating.name = 'rating';
      for (var i = 5; i >= 1; i -= 1) {
        var option = document.createElement('option');
        option.value = i;
        option.textContent = i + ' stars';
        option.selected = Number(card.dataset.rating) === i;
        rating.appendChild(option);
      }
      ratingLabel.appendChild(rating);
      form.appendChild(ratingLabel);
    }

    var textLabel = document.createElement('label');
    textLabel.textContent = kind === 'review' ? 'Your review' : 'Your reply';
    var text = document.createElement('textarea');
    text.name = 'text';
    text.rows = kind === 'review' ? 3 : 2;
    text.maxLength = 800;
    text.value = card.dataset.text || '';
    textLabel.appendChild(text);
    form.appendChild(textLabel);

    var feedback = document.createElement('p');
    feedback.className = 'rv-feedback';
    feedback.setAttribute('role', 'status');
    feedback.hidden = true;
    form.appendChild(feedback);

    var save = document.createElement('button');
    save.type = 'submit';
    save.className = 'btn btn-solid btn-sm';
    save.textContent = 'Save changes';
    form.appendChild(save);

    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'btn btn-ghost btn-sm';
    cancel.textContent = 'Cancel';
    cancel.addEventListener('click', function () { form.remove(); });
    form.appendChild(cancel);

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      save.disabled = true;
      var data = Object.fromEntries(new FormData(form).entries());
      data.action = 'edit';
      data.manage_token = tokens[tokenKey(kind, card.dataset.id)];
      request(card.dataset.manageUrl, data).then(function (result) {
        if (kind === 'review') {
          renderReviewContent(card, result.review);
          updateSummary(result);
        } else {
          renderReplyContent(card, result.reply);
        }
        form.remove();
      }).catch(function (error) {
        setFeedback(feedback, errorText(error), true);
      }).finally(function () { save.disabled = false; });
    });

    return form;
  }

  function renderReviewContent(card, review) {
    card.dataset.name = review.name;
    card.dataset.rating = review.rating;
    card.dataset.text = review.text;
    var stars = card.querySelector('.rt-stars');
    stars.textContent = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
    stars.setAttribute('aria-label', review.rating + ' / 5');
    var content = card.querySelector('[data-review-content]');
    content.replaceChildren();
    if (review.text) {
      var text = document.createElement('p');
      text.textContent = review.text;
      content.appendChild(text);
    }
    appendMeta(content, review.name, review.date);
  }

  function renderReplyContent(card, reply) {
    card.dataset.name = reply.name;
    card.dataset.text = reply.text;
    card.dataset.replyIsReviewAuthor = String(reply.is_review_author);
    card.querySelector('[data-reply-text]').textContent = reply.text;
    card.querySelector('[data-reply-name]').textContent = reply.name;
    card.querySelector('[data-reply-date]').textContent = reply.date;
  }

  function appendMeta(target, name, date) {
    var meta = document.createElement('small');
    var bold = document.createElement('b');
    bold.textContent = name;
    meta.appendChild(bold);
    meta.appendChild(document.createTextNode(' · ' + date));
    target.appendChild(meta);
  }

  function showManagementControls(kind, card, token) {
    var id = card.dataset.id;
    var controls = card.querySelector(kind === 'review' ? '[data-review-controls]' : '[data-reply-controls]');
    if (!controls || !token) return;
    card.dataset.manageUrl = card.dataset.manageUrl || card.getAttribute('data-' + kind + '-manage-url');
    controls.replaceChildren();
    controls.hidden = false;

    var edit = document.createElement('button');
    edit.type = 'button';
    edit.className = 'rv-action';
    edit.textContent = 'Edit';
    edit.addEventListener('click', function () {
      var existing = card.querySelector('[data-edit-form]');
      if (existing) existing.remove();
      card.insertBefore(createEditForm(kind, card), controls);
    });
    controls.appendChild(edit);

    var remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'rv-action rv-delete';
    remove.textContent = 'Delete';
    remove.addEventListener('click', function () {
      if (!window.confirm('Delete this ' + kind + '? This cannot be undone.')) return;
      remove.disabled = true;
      request(card.dataset.manageUrl, { action: 'delete', manage_token: token }).then(function (result) {
        if (kind === 'review') {
          card.remove();
          forgetToken(kind, id);
          updateSummary(result);
          if (!reviewList.querySelector('[data-review-card]')) {
            var empty = document.createElement('p');
            empty.className = 'muted';
            empty.dataset.reviewEmpty = '';
            empty.textContent = 'No reviews yet. Be the first.';
            reviewList.appendChild(empty);
          }
        } else {
          card.remove();
          forgetToken(kind, id);
        }
      }).catch(function (error) {
        window.alert(errorText(error));
        remove.disabled = false;
      });
    });
    controls.appendChild(remove);

    var copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'rv-action';
    copy.textContent = 'Copy private link';
    copy.addEventListener('click', function () {
      copyText(privateUrl(kind, id, token), copy);
    });
    controls.appendChild(copy);
  }

  function addReply(card, reply, token) {
    var item = document.createElement('div');
    item.className = 'rv-reply-item' + (reply.parent_id ? ' rv-thread-reply' : '');
    item.dataset.replyCard = '';
    item.dataset.id = reply.id;
    item.dataset.replyId = reply.id;
    item.dataset.name = reply.name;
    item.dataset.text = reply.text;
    item.dataset.replyName = reply.name;
    item.dataset.replyText = reply.text;
    item.dataset.replyManageUrl = reply.manage_endpoint;
    item.dataset.manageUrl = reply.manage_endpoint;
    item.dataset.replyIsReviewAuthor = String(reply.is_review_author);
    item.setAttribute('data-reply-manage-url', reply.manage_endpoint);
    var text = document.createElement('p');
    text.dataset.replyText = '';
    text.textContent = reply.text;
    item.appendChild(text);
    var meta = document.createElement('small');
    var name = document.createElement('b');
    name.dataset.replyName = '';
    name.textContent = reply.name;
    meta.appendChild(name);
    meta.appendChild(document.createTextNode(' · '));
    var date = document.createElement('span');
    date.dataset.replyDate = '';
    date.textContent = reply.date;
    meta.appendChild(date);
    if (reply.is_review_author) {
      var badge = document.createElement('span');
      badge.className = 'rv-reviewer-badge';
      badge.textContent = 'Reviewer';
      meta.appendChild(badge);
    }
    item.appendChild(meta);
    if (reply.like_html) {
      var likes = document.createElement('div');
      likes.className = 'rv-engagement';
      likes.innerHTML = reply.like_html;
      item.appendChild(likes);
    }
    var controls = document.createElement('div');
    controls.className = 'rv-owner-controls';
    controls.dataset.replyControls = '';
    controls.hidden = true;
    item.appendChild(controls);
    if (reply.parent_id) {
      item.dataset.parentReply = reply.parent_id;
      var parent = card.querySelector('[data-reply-card][data-reply-id="' + reply.parent_id + '"]');
      parent.querySelector('[data-thread-replies]').appendChild(item);
    } else {
      var thread = document.createElement('div');
      thread.className = 'rv-thread-replies';
      thread.dataset.threadReplies = '';
      item.appendChild(thread);
      var respond = document.createElement('button');
      respond.type = 'button';
      respond.className = 'btn btn-ghost btn-sm rv-comment-reply';
      respond.dataset.commentReply = '';
      respond.dataset.replyTarget = reply.id;
      respond.textContent = 'Reply';
      item.appendChild(respond);
      card.querySelector('[data-replies]').appendChild(item);
      (reply.thread_replies || []).forEach(function (child) { addReply(card, child); });
    }
    if (token) showManagementControls('reply', item, token);
    return item;
  }

  function bindReplyForm(card) {
    var form = card.querySelector('[data-reply-form]');
    if (!form) return;
    var feedback = form.querySelector('[data-reply-feedback]');
    var submit = form.querySelector('[type=submit]');
    var open = card.querySelector('[data-reply-open]');
    var nameField = form.querySelector('[data-reply-name-field]');
    var nameInput = nameField.querySelector('[name=name]');
    var identity = form.querySelector('[data-reviewer-identity]');

    function showForm(parentReply) {
      var reviewToken = parentReply && tokens[tokenKey('review', card.dataset.id)];
      form.dataset.parentReply = parentReply ? parentReply.dataset.replyId : '';
      var replyingAsReviewer = Boolean(reviewToken);
      nameField.hidden = replyingAsReviewer;
      nameInput.required = !replyingAsReviewer;
      nameInput.value = replyingAsReviewer ? card.dataset.name : '';
      identity.hidden = !replyingAsReviewer;
      identity.textContent = replyingAsReviewer ? 'Replying as the reviewer, ' + card.dataset.name : '';
      submit.textContent = parentReply ? 'Post reply' : 'Post comment';
      if (parentReply) {
        parentReply.querySelector('[data-thread-replies]').appendChild(form);
      } else {
        card.appendChild(form);
      }
      form.hidden = false;
      open.setAttribute('aria-expanded', 'true');
      form.querySelector('[name=text]').focus();
    }

    open.addEventListener('click', function () {
      if (!form.hidden && !form.dataset.parentReply) {
        form.hidden = true;
        open.setAttribute('aria-expanded', 'false');
        return;
      }
      showForm(null);
    });
    card.addEventListener('click', function (event) {
      var button = event.target.closest('[data-comment-reply]');
      if (!button || !card.contains(button)) return;
      var parentReply = card.querySelector('[data-reply-card][data-reply-id="' + button.dataset.replyTarget + '"]');
      if (parentReply) showForm(parentReply);
    });
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      feedback.hidden = true;
      submit.disabled = true;
      var isThreadReply = Boolean(form.dataset.parentReply);
      var data = Object.fromEntries(new FormData(form).entries());
      if (isThreadReply) {
        data.parent_reply = form.dataset.parentReply;
        var reviewToken = tokens[tokenKey('review', card.dataset.id)];
        if (reviewToken) data.review_manage_token = reviewToken;
      }
      request(card.dataset.replyUrl, data).then(function (result) {
        rememberToken('reply', result.reply.id, result.manage_token);
        addReply(card, result.reply, result.manage_token);
        window.history.replaceState(null, '', privateUrl('reply', result.reply.id, result.manage_token));
        form.reset();
        form.hidden = true;
        form.dataset.parentReply = '';
        nameField.hidden = false;
        nameInput.required = true;
        identity.hidden = true;
        submit.textContent = 'Post comment';
        card.appendChild(form);
        open.setAttribute('aria-expanded', 'true');
        form.hidden = false;
        setPrivateFeedback(
          feedback,
          isThreadReply ? 'Your reply is posted.' : 'Your comment is posted.',
          'reply',
          result.reply.id,
          result.manage_token
        );
      }).catch(function (error) {
        setFeedback(feedback, errorText(error), true);
      }).finally(function () { submit.disabled = false; });
    });
  }

  function addReview(review, token, manageUrl) {
    var empty = reviewList.querySelector('[data-review-empty]');
    if (empty) empty.remove();
    var item = document.createElement('article');
    item.className = 'rv-item';
    item.id = 'review-' + review.id;
    item.dataset.reviewCard = '';
    item.dataset.id = review.id;
    item.dataset.name = review.name;
    item.dataset.rating = review.rating;
    item.dataset.text = review.text;
    item.dataset.manageUrl = review.manage_endpoint;
    item.dataset.replyUrl = review.reply_endpoint;
    item.setAttribute('data-review-manage-url', review.manage_endpoint);
    item.setAttribute('data-reply-url', review.reply_endpoint);
    var stars = document.createElement('p');
    stars.className = 'rt-stars';
    stars.setAttribute('role', 'img');
    stars.setAttribute('aria-label', review.rating + ' / 5');
    stars.textContent = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
    item.appendChild(stars);
    var content = document.createElement('div');
    content.dataset.reviewContent = '';
    if (review.text) {
      var text = document.createElement('p');
      text.textContent = review.text;
      content.appendChild(text);
    }
    appendMeta(content, review.name, review.date);
    item.appendChild(content);
    if (review.like_html) {
      var likes = document.createElement('div');
      likes.className = 'rv-engagement';
      likes.innerHTML = review.like_html;
      item.appendChild(likes);
    }
    var controls = document.createElement('div');
    controls.className = 'rv-owner-controls';
    controls.dataset.reviewControls = '';
    controls.hidden = true;
    item.appendChild(controls);
    var replies = document.createElement('div');
    replies.className = 'rv-replies';
    replies.dataset.replies = '';
    item.appendChild(replies);
    var open = document.createElement('button');
    open.type = 'button';
    open.className = 'btn btn-ghost btn-sm rv-reply-open';
    open.dataset.replyOpen = '';
    open.setAttribute('aria-expanded', 'false');
    open.textContent = 'Add a comment';
    item.appendChild(open);
    var replyForm = document.createElement('form');
    replyForm.className = 'rv-reply-form';
    replyForm.dataset.replyForm = '';
    replyForm.hidden = true;
    replyForm.innerHTML =
      '<label data-reply-name-field>Your name<input name="name" maxlength="60" required autocomplete="name"></label>' +
      '<p class="rv-reviewer-identity" data-reviewer-identity hidden></p>' +
      '<label>Your message<textarea name="text" rows="2" maxlength="800" required></textarea></label>' +
      '<p class="rv-feedback" data-reply-feedback role="status" aria-live="polite" hidden></p>' +
      '<button class="btn btn-solid btn-sm" type="submit">Post comment</button>';
    item.appendChild(replyForm);
    reviewList.prepend(item);
    showManagementControls('review', item, token);
    bindReplyForm(item);
    (review.replies || []).forEach(function (reply) { addReply(item, reply); });
    if (manageUrl) window.history.replaceState(null, '', manageUrl);
  }

  loadTokens();
  document.querySelectorAll('[data-review-card]').forEach(function (card) {
    card.dataset.id = card.dataset.reviewId;
    card.dataset.name = card.dataset.reviewName;
    card.dataset.rating = card.dataset.reviewRating;
    card.dataset.text = card.dataset.reviewText;
    card.dataset.manageUrl = card.dataset.reviewManageUrl;
    card.dataset.replyUrl = card.dataset.replyUrl || card.getAttribute('data-reply-url');
    var token = tokens[tokenKey('review', card.dataset.id)];
    if (token) showManagementControls('review', card, token);
    card.querySelectorAll('[data-reply-card]').forEach(function (reply) {
      reply.dataset.id = reply.dataset.replyId;
      reply.dataset.manageUrl = reply.dataset.replyManageUrl;
      reply.dataset.name = reply.dataset.replyName;
      reply.dataset.text = reply.dataset.replyText;
      if (tokens[tokenKey('reply', reply.dataset.id)]) {
        showManagementControls('reply', reply, tokens[tokenKey('reply', reply.dataset.id)]);
      }
    });
    bindReplyForm(card);
  });

  if (!reviewForm) return;
  var feedback = reviewForm.querySelector('[data-review-feedback]');
  var submit = reviewForm.querySelector('[type=submit]');
  reviewForm.addEventListener('submit', function (event) {
    event.preventDefault();
    feedback.hidden = true;
    submit.disabled = true;
    request(reviewForm.action, Object.fromEntries(new FormData(reviewForm).entries())).then(function (result) {
      rememberToken('review', result.review.id, result.manage_token);
      addReview(result.review, result.manage_token, result.manage_url);
      updateSummary(result);
      reviewForm.reset();
      reviewForm.querySelector('input[name="rating"][value="5"]').checked = true;
      setPrivateFeedback(feedback, 'Thank you. Your review is published.', 'review', result.review.id, result.manage_token);
    }).catch(function (error) {
      setFeedback(feedback, errorText(error), true);
    }).finally(function () { submit.disabled = false; });
  });
})();
