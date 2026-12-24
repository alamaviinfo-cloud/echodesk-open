"""The shape every public form checks an e-mail address against.

Stricter than RFC 5322 on purpose: an address typed by an anonymous visitor ends up in `mailto:` links and mail
headers, so characters that change a URL or a header (`? & % / , ; < > "`), whitespace and control characters are
refused although a few real mailboxes use them.
"""

import re

_ATOM = r"[^@\s?&%/,;<>\"\\\x00-\x1f\x7f]+"
EMAIL_RE = re.compile(rf"\A{_ATOM}@{_ATOM}\.{_ATOM}\Z")
