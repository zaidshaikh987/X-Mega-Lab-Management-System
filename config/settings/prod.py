"""Production settings enforcing strict security headers and MySQL."""

from .base import *  # noqa: F403
from .base import env

SECRET_KEY = env("SECRET_KEY")
DEBUG = False

_base_hosts = env.list("ALLOWED_HOSTS", default=[])
_railway_domain = env("RAILWAY_PUBLIC_DOMAIN", default="")
if _railway_domain and _railway_domain not in _base_hosts:
    _base_hosts.append(_railway_domain)
if "healthcheck.railway.app" not in _base_hosts:
    _base_hosts.append("healthcheck.railway.app")
ALLOWED_HOSTS = _base_hosts

_csrf_origins = env.list("CSRF_TRUSTED_ORIGINS", default=[])
if _railway_domain:
    _origin = f"https://{_railway_domain}"
    if _origin not in _csrf_origins:
        _csrf_origins.append(_origin)
CSRF_TRUSTED_ORIGINS = _csrf_origins

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
