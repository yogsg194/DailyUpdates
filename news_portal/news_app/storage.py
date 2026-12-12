"""Public image delivery for BlogPost.image in production."""
from pathlib import PurePosixPath
from uuid import uuid4

from cloudinary import uploader
from cloudinary.utils import cloudinary_url
from django.core.files.storage import Storage


class CloudinaryImages(Storage):
    def get_available_name(self, name, max_length=None):
        suffix = PurePosixPath(name).suffix.lower()
        if suffix not in ('.png', '.jpeg', '.jpg', '.webp'):
            raise ValueError('Unsupported image extension.')
        return f'blog_images/{uuid4().hex}{suffix}'

    def _save(self, name, content):
        public_id = str(PurePosixPath(name).with_suffix(''))
        content.seek(0)
        try:
            result = uploader.upload(
                content, public_id=public_id, resource_type='image',
                allowed_formats=['jpg', 'png', 'webp'], overwrite=False,
                timeout=20,
            )
        except Exception:
            raise OSError('Image storage unavailable.') from None
        if result.get('public_id') != public_id or result.get('existing'):
            raise OSError('Image storage could not confirm a new upload.')
        return name

    def url(self, name):
        return cloudinary_url(name, resource_type='image', secure=True)[0]
