"""Rate limits on the sign-in and account-recovery endpoints (→ 429 `error.rate_limited`).

Per address: slows down guessing one person's password and stops anyone from flooding a
mailbox. Per IP: caps one machine, set high enough for an office behind one NAT address.
"""

from api.ratelimit import RateLimit

LOGIN_PER_EMAIL = RateLimit("auth-login-email", limit=10, window_seconds=600)
LOGIN_PER_IP = RateLimit("auth-login-ip", limit=30, window_seconds=600)

RESET_REQUEST_PER_EMAIL = RateLimit("auth-reset-email", limit=3, window_seconds=3600)
RESET_REQUEST_PER_IP = RateLimit("auth-reset-ip", limit=10, window_seconds=900)
RESET_CONFIRM_PER_IP = RateLimit("auth-reset-confirm-ip", limit=20, window_seconds=900)

VERIFY_REQUEST_PER_USER = RateLimit("auth-verify-user", limit=3, window_seconds=3600)
VERIFY_CONFIRM_PER_IP = RateLimit("auth-verify-confirm-ip", limit=30, window_seconds=900)

# Creating an account from an invitation link: nobody is signed in yet, so per IP.
INVITE_REGISTER_PER_IP = RateLimit("auth-invite-register-ip", limit=10, window_seconds=900)
