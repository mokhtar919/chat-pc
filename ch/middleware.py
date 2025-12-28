from django.shortcuts import redirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django.http import JsonResponse

class AuthMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # ✅ استثناء مسارات API
        if request.path.startswith('/api/'):
            return self.get_response(request)
        
        # ✅ استثناء صفحة الـ Admin
        if request.path.startswith('/admin/'):
            return self.get_response(request)
        
        # تجاهل static و media
        if request.path.startswith('/static/') or request.path.startswith('/media/'):
            return self.get_response(request)

        # نحدد الصفحات المسموح الدخول عليها بدون تسجيل
        white_list = [
            reverse('home'),
            reverse('login'),
            reverse('register'),
        ]

        # لو المستخدم مش معاه توكن
        if not request.session.get('user_token'):
            if request.path not in white_list:
                return redirect(reverse('home'))

        return self.get_response(request)


class DisableCSRFForAPI(MiddlewareMixin):
    """Middleware لإعفاء الـ API endpoints من CSRF protection"""
    def process_request(self, request):
        # إعفاء كل الـ API endpoints من CSRF
        if request.path.startswith('/api/'):
            setattr(request, '_dont_enforce_csrf_checks', True)
        return None