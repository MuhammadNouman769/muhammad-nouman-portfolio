from django.apps import AppConfig


class EngagementConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.engagement'
    label = 'engagement'
    verbose_name = 'Likes and comments'

    def ready(self):
        from . import signals  # noqa: F401
