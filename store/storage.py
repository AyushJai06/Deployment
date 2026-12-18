import mimetypes
from pathlib import Path
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseMediaStorage(Storage):
    """Stores uploaded media in the database with read fallback to MEDIA_ROOT."""

    def _normalize_name(self, name):
        return name.replace('\\', '/').lstrip('/')

    def _local_path(self, name):
        media_root = Path(settings.MEDIA_ROOT).resolve()
        candidate = (media_root / name).resolve()
        if candidate != media_root and media_root in candidate.parents:
            return candidate
        return None

    def _open(self, name, mode='rb'):
        from .models import MediaFile

        name = self._normalize_name(name)
        media = MediaFile.objects.filter(name=name).first()
        if media is not None:
            return ContentFile(bytes(media.data), name=name)

        local = self._local_path(name)
        if local and local.is_file():
            return ContentFile(local.read_bytes(), name=name)

        raise FileNotFoundError(f"Media file not found: {name}")

    def _save(self, name, content):
        from .models import MediaFile

        name = self._normalize_name(name)
        if hasattr(content, 'seek'):
            content.seek(0)
        data = content.read()
        content_type = (
            getattr(content, 'content_type', None)
            or mimetypes.guess_type(name)[0]
            or 'application/octet-stream'
        )
        MediaFile.objects.update_or_create(
            name=name,
            defaults={
                'content_type': content_type,
                'data': data,
            },
        )
        return name

    def exists(self, name):
        from .models import MediaFile

        name = self._normalize_name(name)
        if MediaFile.objects.filter(name=name).exists():
            return True
        local = self._local_path(name)
        return bool(local and local.is_file())

    def delete(self, name):
        from .models import MediaFile

        name = self._normalize_name(name)
        MediaFile.objects.filter(name=name).delete()

    def size(self, name):
        from .models import MediaFile

        name = self._normalize_name(name)
        media = MediaFile.objects.filter(name=name).only('data').first()
        if media is not None:
            return len(media.data)
        local = self._local_path(name)
        if local and local.is_file():
            return local.stat().st_size
        raise FileNotFoundError(f"Media file not found: {name}")

    def url(self, name):
        name = self._normalize_name(name)
        base = '/' + settings.MEDIA_URL.lstrip('/')
        if not base.endswith('/'):
            base += '/'
        return f"{base}{name}"
