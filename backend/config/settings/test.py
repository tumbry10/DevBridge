"""Automated test settings for DevBridge (runs against MySQL 8)."""

from .base import *  # noqa: F401, F403

DEBUG = False

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# High default throttle rates in tests; throttling tests override explicitly when needed.
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {  # noqa: F405
    "anon": "1000/minute",
    "user": "1000/minute",
    "auth_login": "1000/minute",
    "auth_register": "1000/minute",
    "auth_magic_link": "1000/minute",
    "public_enquiry": "1000/minute",
    "public_guest_request": "1000/minute",
}
