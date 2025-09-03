from django.shortcuts import redirect
from django.urls import reverse

class AuthMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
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
                return redirect(reverse('home'))  # 🟢 يروح على home

        return self.get_response(request)
