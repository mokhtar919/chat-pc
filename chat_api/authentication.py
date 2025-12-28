from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import User


class TokenAuthentication(BaseAuthentication):
    """
    Custom token authentication for chat API
    يدعم التوكن من:
    - Authorization: Token <token>
    - Query parameter: ?token=<token>
    - POST/GET parameter: token=<token>
    """
    
    def authenticate(self, request):
        # محاولة الحصول على التوكن من الـ header
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        if auth_header.startswith('Token '):
            token = auth_header.split(' ')[1]
        else:
            # محاولة الحصول على التوكن من الـ query parameters أو POST data
            token = request.GET.get('token') or request.POST.get('token') or request.data.get('token')
        
        if not token:
            return None
        
        try:
            user = User.objects.get(token=token)
            if not user.is_session_valid():
                raise AuthenticationFailed('انتهت صلاحية الجلسة')
            return (user, None)
        except User.DoesNotExist:
            raise AuthenticationFailed('توكن غير صالح')
