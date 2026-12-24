"""Where uploaded bytes live: `STORAGE__BACKEND=local` (default, the server's disk) or `s3`.

Two storages matter: `default` (public uploads — logos, photos — whose URLs go straight to
browsers) and `private` (an organization's files — never served directly; the app reads
them through the storage API and hands them out only via its own signed, short-lived links).
With s3 each goes to its own bucket. Private objects get no ACL (they inherit the bucket's
owner-only default), and any URL the storage itself builds for them is pre-signed — the
private bucket must block public access.
"""

from django.core.exceptions import ImproperlyConfigured

from config import settings
from config.storage import StorageBackend, StorageSettings

from .base import PRIVATE_MEDIA_ROOT

__all__ = ["STORAGES"]

S3_STORAGE = "storages.backends.s3.S3Storage"
STATIC_STORAGE = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}


def build_storages(storage: StorageSettings, private_root) -> dict:
    if storage.backend == StorageBackend.s3:
        return {
            "default": {"BACKEND": S3_STORAGE, "OPTIONS": _s3_options(storage, storage.public_bucket, public=True)},
            "staticfiles": STATIC_STORAGE,
            "private": {"BACKEND": S3_STORAGE, "OPTIONS": _s3_options(storage, storage.private_bucket, public=False)},
        }
    return {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": STATIC_STORAGE,
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": private_root},
        },
    }


def _s3_options(storage: StorageSettings, bucket: str, *, public: bool) -> dict:
    if not storage.public_bucket or not storage.private_bucket:
        raise ImproperlyConfigured("STORAGE__BACKEND=s3 needs STORAGE__PUBLIC_BUCKET and STORAGE__PRIVATE_BUCKET")
    if storage.public_bucket == storage.private_bucket:
        raise ImproperlyConfigured("STORAGE__PUBLIC_BUCKET and STORAGE__PRIVATE_BUCKET must be different buckets")
    options = {
        "bucket_name": bucket,
        # Empty keys: boto3's own credential chain (instance role, AWS_* environment variables).
        "access_key": storage.access_key_id.get_secret_value() or None,
        "secret_key": storage.secret_access_key.get_secret_value() or None,
        "region_name": storage.region or None,
        "endpoint_url": storage.endpoint_url or None,
        "addressing_style": storage.addressing_style or None,
        "signature_version": "s3v4",
        "location": storage.location,
        # Same as the disk storage: a second upload with the same name gets a new name, never overwrites.
        "file_overwrite": False,
    }
    if public:
        return options | {
            "querystring_auth": False,
            "default_acl": storage.public_object_acl or None,
            "custom_domain": storage.public_custom_domain or None,
        }
    return options | {"querystring_auth": True, "querystring_expire": 300, "default_acl": None}


STORAGES = build_storages(settings.storage, PRIVATE_MEDIA_ROOT)
