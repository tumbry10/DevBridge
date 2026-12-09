from rest_framework.throttling import AnonRateThrottle


class AuthLoginThrottle(AnonRateThrottle):
    scope = "auth_login"


class AuthRegisterThrottle(AnonRateThrottle):
    scope = "auth_register"


class AuthMagicLinkThrottle(AnonRateThrottle):
    scope = "auth_magic_link"
