import hashlib
import hmac
import json

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.projects.models import Project
from apps.siteconfig.models import SiteSettings

from .models import BookReview, PaymentNotice, PurchaseRequest, ReviewReply
from .tests import TMP, make, real_pdf, receipt

User = get_user_model()


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class ReviewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.book = make('Rated Book', download_price=0)
        self.url = reverse('books:review', args=[self.book.slug])

    def test_review_is_published_without_approval_and_shows_with_stars_and_schema(self):
        r = self.client.post(
            self.url,
            {'name': 'Hina', 'rating': 4, 'text': 'Very useful.'},
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['review']['name'], 'Hina')
        self.assertTrue(BookReview.objects.get().approved)
        self.assertContains(self.client.get(self.book.get_absolute_url()), 'Very useful.')
        BookReview.objects.create(book=self.book, name='Ali', rating=5, approved=True)
        page = self.client.get(self.book.get_absolute_url())
        self.assertContains(page, 'Very useful.')
        self.assertContains(page, '"ratingValue":"4.5"')
        self.assertContains(page, '"reviewCount":"2"')
        self.assertContains(self.client.get(reverse('books:index')), '4.5 (2)')

    def test_dashboard_can_hide_edit_reply_and_delete_review(self):
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        review = BookReview.objects.create(book=self.book, name='Hina', rating=4, text='Helpful.')
        toggle = reverse('dashboard:resource_toggle', args=['book-reviews', review.pk, 'approved'])
        self.client.post(toggle)
        review.refresh_from_db()
        self.assertFalse(review.approved)
        reply_url = reverse('dashboard:book_review_reply', args=[review.pk])
        reply_response = self.client.post(reply_url, {'owner_reply': 'Quick author reply'})
        self.assertEqual(reply_response.status_code, 200)
        self.assertEqual(reply_response.json()['message'], 'Reply saved.')
        self.assertContains(self.client.get(reverse('dashboard:resource_list', args=['book-reviews'])), 'Save reply')

        edit = reverse('dashboard:resource_edit', args=['book-reviews', review.pk])
        self.client.post(edit, {
            'approved': 'on',
            'book': self.book.pk,
            'name': 'Hina',
            'rating': 4,
            'text': 'Updated review.',
            'owner_reply': 'Thank you for reading!',
        })
        review.refresh_from_db()
        self.assertTrue(review.approved)
        self.assertEqual(review.text, 'Updated review.')
        self.assertEqual(review.owner_reply, 'Thank you for reading!')
        self.assertContains(self.client.get(self.book.get_absolute_url()), 'Thank you for reading!')

        self.client.post(edit, {
            'approved': 'on',
            'book': self.book.pk,
            'name': 'Hina',
            'rating': 4,
            'text': 'Updated review.',
            'owner_reply': '',
        })
        review.refresh_from_db()
        self.assertEqual(review.owner_reply, '')
        self.client.post(reverse('dashboard:resource_delete', args=['book-reviews', review.pk]))
        self.assertFalse(BookReview.objects.filter(pk=review.pk).exists())

    def test_ajax_review_validation_returns_errors_without_redirecting(self):
        response = self.client.post(
            self.url,
            {'name': '', 'rating': 5},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.json()['errors'])

    def test_private_review_link_is_required_to_edit_or_delete(self):
        response = self.client.post(
            self.url,
            {'name': 'Hina', 'rating': 4, 'text': 'Useful.'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        review = BookReview.objects.get()
        self.assertNotEqual(review.manage_token_hash, payload['manage_token'])
        self.assertIn(f'#manage-review-{review.pk}-', payload['manage_url'])
        manage_url = reverse('books:review_manage', args=[self.book.slug, review.pk])

        self.assertEqual(self.client.post(manage_url, {'action': 'delete'}).status_code, 403)
        self.assertEqual(self.client.post(manage_url, {
            'action': 'edit', 'manage_token': 'not-the-token', 'name': 'Intruder',
            'rating': 1, 'text': 'Changed',
        }).status_code, 403)
        review.refresh_from_db()
        self.assertEqual(review.name, 'Hina')

        edited = self.client.post(manage_url, {
            'action': 'edit', 'manage_token': payload['manage_token'], 'name': 'Hina Updated',
            'rating': 5, 'text': 'Updated review.',
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(edited.status_code, 200)
        review.refresh_from_db()
        self.assertEqual((review.name, review.rating, review.text), ('Hina Updated', 5, 'Updated review.'))

        deleted = self.client.post(manage_url, {
            'action': 'delete', 'manage_token': payload['manage_token'],
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(BookReview.objects.filter(pk=review.pk).exists())
        self.assertEqual(deleted.json()['rating_count'], 0)

    def test_public_replies_can_be_managed_by_their_author_and_moderated(self):
        review = BookReview.objects.create(book=self.book, name='Hina', rating=4, text='Helpful.')
        reply_url = reverse('books:reply', args=[self.book.slug, review.pk])
        response = self.client.post(
            reply_url,
            {'name': 'Ali', 'text': 'I found this useful too.'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        reply = ReviewReply.objects.get()
        self.assertNotEqual(reply.manage_token_hash, payload['manage_token'])
        self.assertContains(self.client.get(self.book.get_absolute_url()), 'I found this useful too.')
        manage_url = reverse('books:reply_manage', args=[self.book.slug, reply.pk])

        self.assertEqual(self.client.post(manage_url, {
            'action': 'edit', 'manage_token': 'invalid', 'name': 'Intruder', 'text': 'Overwrite',
        }).status_code, 403)
        edited = self.client.post(manage_url, {
            'action': 'edit', 'manage_token': payload['manage_token'],
            'name': 'Ali Updated', 'text': 'Updated reply.',
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(edited.status_code, 200)
        reply.refresh_from_db()
        self.assertEqual((reply.name, reply.text), ('Ali Updated', 'Updated reply.'))

        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        toggle = reverse('dashboard:resource_toggle', args=['book-review-replies', reply.pk, 'approved'])
        self.client.post(toggle)
        reply.refresh_from_db()
        self.assertFalse(reply.approved)
        self.assertNotContains(self.client.get(self.book.get_absolute_url()), 'Updated reply.')
        self.assertContains(
            self.client.get(reverse('dashboard:resource_list', args=['book-review-replies'])),
            'Ali Updated',
        )

        deleted = self.client.post(manage_url, {
            'action': 'delete', 'manage_token': payload['manage_token'],
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(ReviewReply.objects.filter(pk=reply.pk).exists())

    def test_anyone_can_comment_and_review_author_can_reply_to_the_comment(self):
        created_review = self.client.post(
            self.url,
            {'name': 'Hina', 'rating': 5, 'text': 'A helpful book.'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        review_token = created_review.json()['manage_token']
        review = BookReview.objects.get()
        reply_url = reverse('books:reply', args=[self.book.slug, review.pk])

        comment_response = self.client.post(
            reply_url,
            {'name': 'Ali', 'text': 'This helped me too.'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(comment_response.status_code, 201)
        comment = ReviewReply.objects.get()
        self.assertIsNone(comment.parent_reply)
        self.assertFalse(comment.is_review_author)

        invalid_owner_reply = self.client.post(
            reply_url,
            {'parent_reply': comment.pk, 'review_manage_token': 'invalid', 'text': 'Thanks!'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(invalid_owner_reply.status_code, 403)

        owner_reply_response = self.client.post(
            reply_url,
            {
                'parent_reply': comment.pk,
                'review_manage_token': review_token,
                'name': 'Someone else',
                'text': 'Thanks for sharing your thoughts!',
            },
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(owner_reply_response.status_code, 201)
        owner_reply = ReviewReply.objects.get(parent_reply=comment)
        self.assertEqual(owner_reply.name, 'Hina')
        self.assertTrue(owner_reply.is_review_author)

        page = self.client.get(self.book.get_absolute_url())
        self.assertContains(page, 'This helped me too.')
        self.assertContains(page, 'Thanks for sharing your thoughts!')
        self.assertContains(page, 'Reviewer')

        nested_payload = self.client.post(
            self.url,
            {'name': 'Hina', 'rating': 4, 'text': 'Another review.'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        ).json()
        second_review = BookReview.objects.exclude(pk=review.pk).get()
        second_url = reverse('books:reply', args=[self.book.slug, second_review.pk])
        cross_thread_reply = self.client.post(
            second_url,
            {'parent_reply': comment.pk, 'name': 'Ali', 'text': 'Wrong thread'},
            HTTP_ACCEPT='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(cross_thread_reply.status_code, 404)
        self.assertTrue(nested_payload['manage_token'])

    def test_reply_rate_limit_is_per_review_and_allows_twenty_comments_per_hour(self):
        first_review = BookReview.objects.create(book=self.book, name='Hina', rating=5, approved=True)
        second_book = make('Another Rated Book', download_price=0)
        second_review = BookReview.objects.create(book=second_book, name='Ali', rating=5, approved=True)
        first_url = reverse('books:reply', args=[self.book.slug, first_review.pk])
        second_url = reverse('books:reply', args=[second_book.slug, second_review.pk])

        for index in range(20):
            response = self.client.post(first_url, {'name': 'Reader', 'text': f'Comment {index}'})
            self.assertEqual(response.status_code, 201)

        limited_response = self.client.post(first_url, {'name': 'Reader', 'text': 'One too many'})
        self.assertEqual(limited_response.status_code, 429)

        other_review_response = self.client.post(
            second_url, {'name': 'Reader', 'text': 'A comment on another review'})
        self.assertEqual(other_review_response.status_code, 201)

    def test_bad_input_and_spam(self):
        self.client.post(self.url, {'name': '', 'rating': 5})
        self.client.post(self.url, {'name': 'A', 'rating': 9})
        self.client.post(self.url, {'name': 'A', 'rating': 5, 'website': 'x'})
        self.assertEqual(BookReview.objects.count(), 0)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_rate_limit_and_unpublished_book(self):
        for _ in range(4):
            self.client.post(self.url, {'name': 'Spam', 'rating': 1})
        self.assertEqual(BookReview.objects.count(), 3)
        draft = make('Draft Book', published=False)
        self.assertEqual(self.client.post(reverse('books:review', args=[draft.slug]), {'name': 'A', 'rating': 5}).status_code, 404)

    def test_owner_can_manage_reviews_in_the_dashboard_and_gets_an_email(self):
        s = SiteSettings.load()
        s.email = 'owner@example.com'
        s.save()
        self.client.post(self.url, {'name': 'Hina', 'rating': 5, 'text': 'Great.'})
        self.assertEqual(mail.outbox[0].to, ['owner@example.com'])
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        rv = BookReview.objects.get()
        self.assertContains(self.client.get('/dashboard/content/book-reviews/'), 'Hina')
        self.client.post(f'/dashboard/content/book-reviews/{rv.pk}/toggle/approved/')
        rv.refresh_from_db()
        self.assertFalse(rv.approved)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class WebhookTests(TestCase):
    SECRET = 'long-random-secret'

    def setUp(self):
        cache.clear()
        s = SiteSettings.load()
        s.payment_webhook_secret = self.SECRET
        s.save()
        self.book = make('Paid Book', download_price=200, pdf_file=real_pdf())
        self.url = reverse('books:payment_webhook')

    def order(self, tid='TX123456', **kw):
        data = {'name': 'Ali', 'phone': '0300 1234567', 'receipt': receipt(), 'transaction_id': tid}
        data.update(kw)
        self.client.post(reverse('books:buy', args=[self.book.slug]), data)
        return PurchaseRequest.objects.get(transaction_id=tid, name=kw.get('name', 'Ali'))

    def hook(self, body, secret=None, sig=None):
        raw = json.dumps(body)
        h = {}
        if secret is not None:
            h['HTTP_X_WEBHOOK_SECRET'] = secret
        if sig:
            h['HTTP_X_SIGNATURE'] = hmac.new(self.SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
        return self.client.post(self.url, raw, content_type='application/json', **h)

    def test_disabled_without_secret_and_forbidden_with_wrong_one(self):
        self.assertEqual(self.hook({'transaction_id': 'X'}, secret='nope').status_code, 403)
        self.assertEqual(self.hook({'transaction_id': 'X'}).status_code, 403)
        s = SiteSettings.load()
        s.payment_webhook_secret = ''
        s.save()
        self.assertEqual(self.hook({'transaction_id': 'X'}, secret='').status_code, 404)

    def test_matching_payment_approves_a_waiting_order(self):
        o = self.order()
        self.assertEqual(o.status, 'pending')
        r = self.hook({'transaction_id': 'tx123456', 'amount': 200, 'sender': 'JazzCash'}, secret=self.SECRET)
        self.assertEqual(r.json(), {'ok': True, 'approved': True})
        o.refresh_from_db()
        self.assertEqual(o.status, 'approved')
        self.assertTrue(o.can_download)
        self.assertEqual(PaymentNotice.objects.get().matched, o)

    def test_signature_header_works_too(self):
        self.order()
        r = self.hook({'transaction_id': 'TX123456', 'amount': 200}, sig=True)
        self.assertTrue(r.json()['approved'])

    def test_amount_too_low_or_unknown_id_does_not_approve(self):
        o = self.order()
        self.assertFalse(self.hook({'transaction_id': 'TX123456', 'amount': 50}, secret=self.SECRET).json()['approved'])
        self.assertFalse(self.hook({'transaction_id': 'OTHER99', 'amount': 500}, secret=self.SECRET).json()['approved'])
        o.refresh_from_db()
        self.assertEqual(o.status, 'pending')

    def test_payment_message_that_arrives_before_the_receipt(self):
        self.hook({'transaction_id': 'EARLY777', 'amount': 250}, secret=self.SECRET)
        o = self.order('EARLY777')
        self.assertEqual(o.status, 'approved')

    def test_a_payment_notice_is_used_once(self):
        self.hook({'transaction_id': 'ONCE0001', 'amount': 200}, secret=self.SECRET)
        a = self.order('ONCE0001')
        cache.clear()
        b = self.order('ONCE0001', name='Thief')  # same id reused by someone else
        a.refresh_from_db()
        self.assertEqual(a.status, 'approved')
        self.assertEqual(b.status, 'pending')
        self.assertEqual(PurchaseRequest.objects.filter(transaction_id='ONCE0001', status='approved').count(), 1)

    def test_sms_text_is_parsed(self):
        o = self.order('8899AABBCC')
        r = self.hook({'message': 'You received Rs. 200.00 from Ali. TID 8899AABBCC. Balance Rs 5,000'}, secret=self.SECRET)
        self.assertTrue(r.json()['approved'])
        o.refresh_from_db()
        self.assertEqual(o.status, 'approved')
        self.assertEqual(PaymentNotice.objects.get().amount, 200)

    def test_transaction_id_is_required_when_automatic_mode_is_on(self):
        r = self.client.post(reverse('books:buy', args=[self.book.slug]), {'name': 'Ali', 'phone': '0300 1234567', 'receipt': receipt()})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(PurchaseRequest.objects.count(), 0)
        s = SiteSettings.load()
        s.payment_webhook_secret = ''
        s.save()
        r = self.client.post(reverse('books:buy', args=[self.book.slug]), {'name': 'Ali', 'phone': '0300 1234567', 'receipt': receipt()})
        self.assertEqual(r.status_code, 302)

    def test_bad_requests(self):
        self.assertEqual(self.hook({'amount': 5}, secret=self.SECRET).status_code, 400)
        self.assertEqual(self.client.get(self.url).status_code, 405)


class ProjectDemoTests(TestCase):
    def test_demo_button_note_and_diagram(self):
        p = Project.objects.create(title='Demo App', summary='s', demo_url='https://demo.example.com', demo_note='Login: demo / demo1234', order=1)
        r = self.client.get(p.get_absolute_url())
        self.assertContains(r, 'https://demo.example.com')
        self.assertContains(r, 'Try the demo')
        self.assertContains(r, 'Login: demo / demo1234')
        self.assertContains(self.client.get(f'/api/v1/projects/{p.slug}/'), 'https://demo.example.com')
