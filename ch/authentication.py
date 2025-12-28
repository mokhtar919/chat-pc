# ch/authentication.py
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import User

class TokenAuthentication(BaseAuthentication):
    """مصادقة مخصصة باستخدام التوكن من Header"""
    
    def authenticate(self, request):
        token = request.headers.get('Authorization')
        
        if not token:
            return None
        
        # إزالة "Bearer " إذا كانت موجودة
        if token.startswith('Bearer '):
            token = token[7:]
        
        try:
            user = User.objects.get(token=token)
            return (user, None)
        except User.DoesNotExist:
            raise AuthenticationFailed('توكن غير صالح')