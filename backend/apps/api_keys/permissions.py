from rest_framework.permissions import BasePermission

from common.exceptions import ApiKeyScopeDeniedException


class IsApiKeyAuthenticated(BasePermission):
    """
    Allows access only to requests authenticated via an active ApiKey.
    """

    def has_permission(self, request, view):
        return bool(getattr(request, "api_key", None) and getattr(request, "tenant", None))


class HasScope(BasePermission):
    """
    Checks that an API-key-authenticated request possesses the required permission scope.
    Human browser sessions (without request.api_key) remain permitted cleanly.
    """

    def __init__(self, required_scope: str):
        self.required_scope = required_scope

    def __call__(self):
        return self

    def has_permission(self, request, view):
        api_key = getattr(request, "api_key", None)
        if not api_key:
            # Allow authenticated browser users (session auth without machine API key)
            user = getattr(request, "user", None)
            return bool(user and getattr(user, "is_authenticated", False))

        if not api_key.has_scope(self.required_scope):
            raise ApiKeyScopeDeniedException(
                f"API key lacks required scope '{self.required_scope}' for this operation."
            )

        return True


class IsSuperAdmin(BasePermission):
    """Allows access only to Super Admin users."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_super_admin)


class IsReseller(BasePermission):
    """Allows access only to Reseller users."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_reseller)


class IsCustomer(BasePermission):
    """Allows access only to Customer users."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_customer)
