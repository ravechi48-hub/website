"""Loaded by REST framework's settings, so this must not import its views."""
from datetime import timedelta

from django.utils import timezone
from rest_framework import exceptions, permissions
from rest_framework.authentication import TokenAuthentication

TOKEN_LIFETIME = timedelta(hours=12)


class ExpiringTokenAuthentication(TokenAuthentication):
    """DRF tokens never expire by default; these last one working day."""

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if timezone.now() - token.created > TOKEN_LIFETIME:
            token.delete()
            raise exceptions.AuthenticationFailed('Your session has expired. Please sign in again.')
        return user, token


class IsStaffOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)
