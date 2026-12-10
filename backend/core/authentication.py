from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import DeviceSession

class DeviceBoundJWTAuthentication(JWTAuthentication):
    """Rejects access tokens from sessions explicitly revoked by the user/admin."""
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        sid = token.get('sid')
        if not sid:
            raise AuthenticationFailed('Sessiya tokenida qurilma identifikatori yo‘q.')
        session = DeviceSession.objects.filter(sid=sid, user=user, revoked_at__isnull=True).first()
        if not session:
            raise AuthenticationFailed('Bu qurilma sessiyasi bekor qilingan. Qayta kiring.')
        if (timezone.now() - session.last_seen_at).total_seconds() > 60:
            DeviceSession.objects.filter(pk=session.pk).update(last_seen_at=timezone.now())
        return user, token
