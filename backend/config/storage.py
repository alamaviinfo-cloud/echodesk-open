from enum import Enum

from pydantic import SecretStr
from pydantic_settings import BaseSettings


class StorageBackend(str, Enum):
    # Files on the server's disk: media/ (public) and private_media/ (never served directly).
    local = "local"
    # S3-compatible object storage (AWS S3, Cloudflare R2, MinIO, …) via django-storages.
    s3 = "s3"


class StorageSettings(BaseSettings):
    """Where uploaded bytes live (env prefix STORAGE__). See `core/settings/storage.py`.

    With `s3`, public uploads (logos, photos) and private charity files go to two
    separate buckets. The private bucket must not allow public reads: the app reads
    those objects with its keys and hands them out only through its own signed links.
    """

    backend: StorageBackend = StorageBackend.local
    # Empty for AWS itself; e.g. https://<account>.r2.cloudflarestorage.com or http://minio:9000.
    endpoint_url: str = ""
    region: str = ""
    access_key_id: SecretStr = SecretStr("")
    secret_access_key: SecretStr = SecretStr("")
    public_bucket: str = ""
    private_bucket: str = ""
    # Public files' URL host (CDN or the bucket's public domain), e.g. "media.example.org". Empty: the
    # bucket endpoint URL.
    public_custom_domain: str = ""
    # Some providers need an ACL to make public objects readable ("public-read" on AWS buckets with ACLs
    # enabled); most expose a public bucket by policy instead — leave empty then.
    public_object_acl: str = ""
    # "virtual" (bucket.endpoint) or "path" (endpoint/bucket — MinIO and most self-hosted servers).
    addressing_style: str = "virtual"
    # Objects in a key prefix inside each bucket (optional, e.g. "production").
    location: str = ""
