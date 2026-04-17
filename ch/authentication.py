# ch/authentication.py
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import User

class TokenAuthentication(BaseAuthentication):
    """مصادقة مخصصة باستخدام التوكن من Header"""
    
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return None
        
        token = auth_header.replace('Bearer ', '').replace('Token ', '').strip()
        
        try:
            user = User.objects.get(token=token)
            return (user, None)
        except User.DoesNotExist:
            raise AuthenticationFailed('توكن غير صالح')