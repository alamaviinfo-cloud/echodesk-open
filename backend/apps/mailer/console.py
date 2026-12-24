"""The development mail server: prints each mail as a person would read it.

Django's own console backend prints the raw message: an HTML part nobody reads and links cut in two by the line length of
the format. This one prints the text part only, so every link is whole and stands on its own line.
"""

from django.core.mail.backends.console import EmailBackend as DjangoConsoleBackend


class EmailBackend(DjangoConsoleBackend):
    def write_message(self, message):
        lines = [f"To: {', '.join(message.recipients())}", f"Subject: {message.subject}", "", message.body.strip()]
        lines += [
            f"[attachment: {attachment[0]}]" for attachment in message.attachments if isinstance(attachment, tuple)
        ]
        rule = "-" * 79
        self.stream.write("\n".join([rule, "E-mail (printed, not sent)", *lines, rule, ""]))
