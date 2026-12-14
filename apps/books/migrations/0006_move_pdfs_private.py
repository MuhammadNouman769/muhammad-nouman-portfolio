"""Moves already uploaded book PDFs out of the public media folder."""
import shutil
from pathlib import Path

from django.conf import settings
from django.db import migrations


def move(apps, schema_editor):
    source = Path(settings.MEDIA_ROOT) / 'books' / 'pdf'
    if not source.is_dir():
        return
    target = Path(settings.PRIVATE_MEDIA_ROOT) / 'books' / 'pdf'
    target.mkdir(parents=True, exist_ok=True)
    for f in source.iterdir():
        if f.is_file() and not (target / f.name).exists():
            shutil.move(str(f), str(target / f.name))


class Migration(migrations.Migration):
    dependencies = [('books', '0005_book_download_price_alter_book_pdf_file_and_more')]
    operations = [migrations.RunPython(move, migrations.RunPython.noop)]
