import uuid

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from .managers import UserManager

# The languages the staff app is fully translated into. What the server itself has in English and Turkish only (e-mails
# to staff, among others) reaches someone who chose another one in English.
UI_LOCALES = ("en", "tr", "ar")


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)
    # Set once the person proved they read this mailbox (verification link, password reset link).
    email_verified_at = models.DateTimeField(null=True, blank=True)
    # Every access/refresh token carries this number; bumping it (password change or reset, 2FA on/off)
    # signs the account out everywhere.
    token_version = models.PositiveIntegerField(default=0)
    # The app's language for this person; empty follows the organization's `default_locale`.
    locale = models.CharField(max_length=5, blank=True, default="", choices=[(code, code) for code in UI_LOCALES])

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        # Addresses are stored lower-cased so lookups and the unique constraint ignore case.
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)
        super().save(*args, **kwargs)

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email


class UserTwoFactor(models.Model):
    """A person's authenticator app (TOTP, RFC 6238) and their one-time recovery codes.

    The shared secret is Fernet-encrypted with a key derived from SECRET_KEY (read it only
    through `apps.accounts.two_factor`); recovery codes are stored as salted PBKDF2 hashes and
    each works once. A row without `confirmed_at` is an enrolment the person has not finished:
    it does not change how they sign in.
    """

    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="two_factor")
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # The last accepted 30-second step: a code can't be replayed inside its window.
    last_used_step = models.BigIntegerField(null=True, blank=True)
    recovery_codes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_enabled(self) -> bool:
        return self.confirmed_at is not None

    def __str__(self):
        return f"2FA for {self.user_id} ({'on' if self.is_enabled else 'pending'})"


class RefreshTokenFamily(models.Model):
    """One sign-in on one browser: the chain of refresh tokens issued since that login.

    Every refresh token names its family and generation; a refresh accepts only the current
    generation and moves the family to the next one (rotation). An older generation coming back
    means someone kept a copy: the family is revoked and the account is signed out everywhere
    (`User.token_version`). Read and change these rows only through `api.auth.sessions`.
    """

    class RevokedReason(models.TextChoices):
        LOGOUT = "logout", "Signed out"
        REUSE = "reuse", "Old refresh token reused"
        SIGN_OUT_EVERYWHERE = "everywhere", "Signed out everywhere"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="refresh_families")
    generation = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    rotated_at = models.DateTimeField(null=True, blank=True)
    # When the current generation's token runs out; rows long past it are pruned.
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=20, choices=RevokedReason.choices, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["user", "revoked_at"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self):
        return f"Refresh family {self.id} of {self.user_id} (gen {self.generation})"
