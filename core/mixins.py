"""Access control mixins enforcing authentication and role checks."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers


class NeverCacheMixin:
    """Prevent browser back-button caching on private authenticated responses."""

    def dispatch(self, request, *args, **kwargs):
        """Attach no-store cache headers to every response from this view."""
        response = super().dispatch(request, *args, **kwargs)
        add_never_cache_headers(response)
        return response


class RoleRequiredMixin(NeverCacheMixin, LoginRequiredMixin):
    """Require an authenticated user holding one of `required_roles` or superuser."""

    required_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        """Redirect unauthenticated users and reject unauthorized roles with 403."""
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.is_superuser:
            return super().dispatch(request, *args, **kwargs)
        user_role = getattr(request.user, "role", None)
        if self.required_roles and user_role not in self.required_roles:
            raise PermissionDenied("You do not have permission to view this page.")
        return super().dispatch(request, *args, **kwargs)


class RedirectAuthenticatedMixin:
    """Redirect authenticated users away from guest-only auth endpoints."""

    redirect_url_name = "home"

    def dispatch(self, request, *args, **kwargs):
        """Redirect signed-in users to home before handling the request."""
        if request.user.is_authenticated:
            return redirect(self.redirect_url_name)
        return super().dispatch(request, *args, **kwargs)
