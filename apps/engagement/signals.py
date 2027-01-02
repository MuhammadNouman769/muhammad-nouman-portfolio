from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.blog.models import Post
from apps.books.models import Book, BookReview, ReviewReply
from apps.projects.models import Project

from .models import Comment, Reaction


@receiver(post_delete)
def remove_deleted_content_engagement(sender, instance, **kwargs):
    content_models = (Post, Project, Book, BookReview, ReviewReply, Comment)
    if sender not in content_models:
        return
    content_type = ContentType.objects.get_for_model(instance, for_concrete_model=False)
    if sender in (Post, Project):
        Comment.objects.filter(content_type=content_type, object_id=instance.pk).delete()
    Reaction.objects.filter(content_type=content_type, object_id=instance.pk).delete()
