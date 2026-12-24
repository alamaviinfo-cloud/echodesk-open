from django.contrib import admin

from .models import OutboundEmail


@admin.register(OutboundEmail)
class OutboundEmailAdmin(admin.ModelAdmin):
    list_display = ("created_at", "template_key", "to_address", "status", "attempts", "sent_at", "charity")
    list_filter = ("status", "template_key", "locale")
    search_fields = ("to_address", "subject")
    list_select_related = ("charity",)
    # The rendered body may hold a sign-in link (password reset, invitation), an attachment personal data and
    # the headers an unsubscribe token: never shown here.
    exclude = ("body_text", "body_html", "attachments", "headers")
    readonly_fields = (
        "to_address",
        "reply_to",
        "from_name",
        "subject",
        "template_key",
        "locale",
        "context",
        "status",
        "attempts",
        "last_error",
        "next_attempt_at",
        "sent_at",
        "charity",
        "created_at",
    )

    def has_add_permission(self, request):
        return False
