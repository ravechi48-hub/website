"""Keeps uploaded images in the database, because the host's disk is wiped on each deploy."""
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE = 1200
TYPES = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}


def prepare(data):
    """Shrinks large images; returns (bytes, content type). Raises ValueError for non-images."""
    try:
        image = Image.open(BytesIO(data))
        kind = image.format
        if kind not in TYPES:
            raise ValueError('Use a JPG, PNG or WEBP image.')
        if max(image.size) <= MAX_SIDE:
            image.verify()
            return data, TYPES[kind]
        image = ImageOps.exif_transpose(image)
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        out = BytesIO()
        image.save(out, kind, quality=85)
        return out.getvalue(), TYPES[kind]
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError('That file is not a readable image.') from error


@deconstructible
class DatabaseStorage(Storage):
    def _files(self):
        from .models import StoredFile
        return StoredFile.objects

    def _save(self, name, content):
        content.seek(0)
        data, content_type = prepare(content.read())
        self._files().create(name=name, data=data, content_type=content_type, size=len(data))
        return name

    def _open(self, name, mode='rb'):
        row = self._files().filter(name=name).first()
        if row is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(row.data), name=name)

    def delete(self, name):
        self._files().filter(name=name).delete()

    def exists(self, name):
        return self._files().filter(name=name).exists()

    def size(self, name):
        return self._files().values_list('size', flat=True).get(name=name)

    def url(self, name):
        from django.urls import reverse
        return reverse('stored-file', args=[name])
