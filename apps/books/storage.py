"""Files that must never have a public URL (book PDFs, payment receipts)."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.urls import reverse


class PrivateStorage(FileSystemStorage):
    # Read the setting on every use so tests can override it.
    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    def url(self, name):
        """A staff-only address, used by the dashboard's "Current file" link."""
        return reverse('books:staff_file', args=[name])


def private_storage():
    return PrivateStorage()
