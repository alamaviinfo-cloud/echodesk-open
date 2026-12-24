from django.db import models


class OutboundEmail(models.Model):
    """One e-mail we send, rendered when queued and kept as the delivery log.

    The body is stored already rendered, so a retry sends exactly what was queued and
    the links in it (which may carry a token) never need the token stored anywhere
    else. `context` keeps only the harmless values the template was rendered with.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    to_address = models.EmailField()
    subject = models.CharField(max_length=255)
    template_key = models.CharField(max_length=64)
    locale = models.CharField(max_length=8, default="en")
    context = models.JSONField(default=dict, blank=True)
    body_text = models.TextField()
    body_html = models.TextField(blank=True, default="")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    # Earliest moment a sender may (re)try: the retry backoff, or the claim of a sender busy with it.
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    charity = models.ForeignKey(
        "tenants.Charity", on_delete=models.SET_NULL, null=True, blank=True, related_name="outbound_emails"
    )
    # Files sent with the mail (`apps.mailer.attachments`): content until it was sent, then name/type/size only.
    attachments = models.JSONField(default=list, blank=True)
    # An organization's own reply address and sender label (automatic notifications); empty = the platform's.
    reply_to = models.EmailField(blank=True, default="")
    from_name = models.CharField(max_length=120, blank=True, default="")
    # Extra headers from `services.ALLOWED_HEADERS` (List-Unsubscribe, Auto-Submitted), blanked with the body.
    headers = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "next_attempt_at"], name="mailer_due_idx")]

    def __str__(self):
        return f"{self.template_key} → {self.to_address} ({self.status})"
