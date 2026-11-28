from functools import wraps
from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from rest_framework import permissions
from accounts.models import User


# ==========================================
# Django Web View Decorators & Mixins
# ==========================================

def role_required(allowed_roles):
    """
    Decorator for Django view functions enforcing user role checks.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            if request.user.role not in allowed_roles:
                raise PermissionDenied("You do not have permission to access this resource.")
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def admin_required(view_func):
    return role_required([User.Role.ADMIN])(view_func)


def custodian_or_admin_required(view_func):
    return role_required([User.Role.ADMIN, User.Role.CUSTODIAN])(view_func)


class RoleRequiredMixin(AccessMixin):
    """CBV mixin enforcing allowed roles."""
    allowed_roles = []

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.is_superuser:
            return super().dispatch(request, *args, **kwargs)
        if self.allowed_roles and request.user.role not in self.allowed_roles:
            raise PermissionDenied("You do not have permission to access this page.")
        return super().dispatch(request, *args, **kwargs)


class AdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = [User.Role.ADMIN]


class CustodianOrAdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = [User.Role.ADMIN, User.Role.CUSTODIAN]


# ==========================================
# DRF Permission Classes
# ==========================================

class IsAdministratorUser(permissions.BasePermission):
    """Allows access only to Administrators or Django superusers."""
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            (request.user.role == User.Role.ADMIN or request.user.is_superuser)
        )


class IsCustodianOrAdminUser(permissions.BasePermission):
    """Allows access to Custodians and Administrators."""
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            (request.user.role in [User.Role.ADMIN, User.Role.CUSTODIAN] or request.user.is_superuser)
        )


class IsBorrowerUser(permissions.BasePermission):
    """Allows access to authenticated borrowers."""
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role == User.Role.BORROWER
        )


class IsOwnerOrStaff(permissions.BasePermission):
    """
    Object-level permission allowing the object owner (borrower) or staff members.
    """
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role in [User.Role.ADMIN, User.Role.CUSTODIAN] or request.user.is_superuser:
            return True
        # For reservations and borrowings
        owner = getattr(obj, 'borrower', None) or getattr(obj, 'recipient', None)
        return owner == request.user
