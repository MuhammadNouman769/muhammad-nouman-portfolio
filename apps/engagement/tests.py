from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Category, Post
from apps.books.models import Book, BookReview, ReviewReply
from apps.projects.models import Project

from .models import Comment, Reaction

User = get_user_model()


class EngagementTests(TestCase):
    def setUp(self):
        cache.clear()
        self.project = Project.objects.create(
            title='A Public Project', summary='Project summary.', published=True)
        self.hidden_project = Project.objects.create(
            title='A Hidden Project', summary='Draft.', published=False)
        category = Category.objects.create(name='Engineering')
        self.post = Post.objects.create(
            title='A Public Article', excerpt='Summary.', body='Body.',
            category=category, published=True)
        self.book = Book.objects.create(
            title='A Public Book', summary='Book summary.', published=True, download_price=0)

    def test_like_is_idempotent_and_can_be_undone_without_reloading(self):
        url = reverse('engagement:like', args=['project', self.project.pk])
        page = self.client.get(self.project.get_absolute_url())
        self.assertNotIn('engagement_visitor', page.cookies)

        response = self.client.post(url, {'liked': 'true'})
        self.assertIn('engagement_visitor', response.cookies)
        self.assertEqual(response.json(), {
            'ok': True, 'liked': True, 'count': 1,
        })
        self.assertEqual(self.client.post(url, {'liked': 'true'}).json()['count'], 1)
        self.assertContains(self.client.get(self.project.get_absolute_url()), 'aria-pressed="true"')
        self.assertEqual(self.client.post(url, {'liked': 'false'}).json()['count'], 0)

    def test_visitors_have_separate_likes_and_hidden_content_cannot_be_liked(self):
        url = reverse('engagement:like', args=['post', self.post.pk])
        self.client.get(self.post.get_absolute_url())
        self.assertEqual(self.client.post(url, {'liked': 'true'}).json()['count'], 1)
        other_client = self.client_class()
        other_client.get(self.post.get_absolute_url())
        self.assertEqual(other_client.post(url, {'liked': 'true'}).json()['count'], 2)

        hidden_url = reverse('engagement:like', args=['project', self.hidden_project.pk])
        self.assertEqual(self.client.post(hidden_url, {'liked': 'true'}).status_code, 404)

    def test_comments_render_safely_and_allow_one_reply_level(self):
        self.client.get(self.post.get_absolute_url())
        url = reverse('engagement:comment', args=['post', self.post.pk])
        root_response = self.client.post(url, {
            'name': 'Reader', 'text': '<script>alert(1)</script>',
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(root_response.status_code, 201)
        root = root_response.json()
        self.assertIn('&lt;script&gt;', root['html'])
        self.assertNotIn('<script>', root['html'])
        self.assertContains(self.client.get(self.post.get_absolute_url()), 'Comments')

        reply_response = self.client.post(url, {
            'name': 'Another reader', 'text': 'A reply.', 'parent': Comment.objects.get(parent__isnull=True).pk,
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(reply_response.status_code, 201)
        reply_id = Comment.objects.get(parent__isnull=False).pk
        nested = self.client.post(url, {
            'name': 'Third reader', 'text': 'Too deep.', 'parent': reply_id,
        }, HTTP_ACCEPT='application/json')
        self.assertEqual(nested.status_code, 404)

    def test_book_and_existing_review_threads_can_be_liked(self):
        review = BookReview.objects.create(book=self.book, name='Reader', rating=5, text='Helpful.')
        reply = ReviewReply.objects.create(review=review, name='Another reader', text='Agreed.')
        page = self.client.get(self.book.get_absolute_url())
        self.assertEqual(page.status_code, 200)

        for target, pk in (
            ('book', self.book.pk),
            ('book-review', review.pk),
            ('book-reply', reply.pk),
        ):
            url = reverse('engagement:like', args=[target, pk])
            self.assertEqual(self.client.post(url, {'liked': 'true'}).json()['count'], 1)

    def test_comment_endpoint_rejects_bad_fields_and_honeypot(self):
        url = reverse('engagement:comment', args=['project', self.project.pk])
        self.assertEqual(self.client.post(url, {'name': '', 'text': ''}).status_code, 400)
        self.assertEqual(self.client.post(url, {
            'name': 'Spam bot', 'text': 'Hello', 'website': 'https://spam.example',
        }).status_code, 400)
        self.assertEqual(self.client.post(
            reverse('engagement:comment', args=['project', self.hidden_project.pk]),
            {'name': 'Reader', 'text': 'Hello.'},
        ).status_code, 404)

    def test_removing_content_also_removes_its_comments_and_likes(self):
        comment = self.client.post(
            reverse('engagement:comment', args=['project', self.project.pk]),
            {'name': 'Reader', 'text': 'A persistent comment.'},
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(comment.status_code, 201)
        like_url = reverse('engagement:like', args=['project', self.project.pk])
        self.client.post(like_url, {'liked': 'true'})
        self.project.delete()
        self.assertFalse(Comment.objects.exists())
        self.assertFalse(Reaction.objects.exists())

    def test_staff_can_hide_public_comments_from_the_dashboard(self):
        response = self.client.post(
            reverse('engagement:comment', args=['project', self.project.pk]),
            {'name': 'Reader', 'text': 'A comment to moderate.'},
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(response.status_code, 201)
        comment = Comment.objects.get()
        staff = User.objects.create_user(
            username='moderator', password='safe-test-password', is_staff=True)
        self.client.login(username=staff.username, password='safe-test-password')
        list_url = reverse('dashboard:resource_list', args=['engagement-comments'])
        self.assertContains(self.client.get(list_url), 'A comment to moderate.')

        toggle_url = reverse(
            'dashboard:resource_toggle', args=['engagement-comments', comment.pk, 'approved'])
        self.client.post(toggle_url)
        comment.refresh_from_db()
        self.assertFalse(comment.approved)
        self.assertNotContains(self.client.get(self.project.get_absolute_url()), 'A comment to moderate.')
