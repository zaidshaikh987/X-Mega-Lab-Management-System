"""Production settings enforcing strict security headers and MySQL."""

from .base import *  # noqa: F403
from .base import env

SECRET_KEY = env("SECRET_KEY")
DEBUG = False

_base_hosts = env.list("ALLOWED_HOSTS", default=[])
_railway_domain = env("RAILWAY_PUBLIC_DOMAIN", default="")
_render_domain = env("RENDER_EXTERNAL_HOSTNAME", default="")
for _platform_host in (_railway_domain, _render_domain, "healthcheck.railway.app"):
    if _platform_host and _platform_host not in _base_hosts:
        _base_hosts.append(_platform_host)
ALLOWED_HOSTS = _base_hosts

_csrf_origins = env.list("CSRF_TRUSTED_ORIGINS", default=[])
for _platform_host in (_railway_domain, _render_domain):
    if _platform_host:
        _origin = f"https://{_platform_host}"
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
