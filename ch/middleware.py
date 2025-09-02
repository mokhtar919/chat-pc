from django.shortcuts import redirect
from django.urls import reverse

class AuthMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        # مسموح الدخول من غير تسجيل دخول
        self.white_list = [
            reverse('home'),
            reverse('login'),
            reverse('register'),
        ]

    def __call__(self, request):
        # تجاهل static و media
        if request.path.startswith('/static/') or request.path.startswith('/media/'):
            return self.get_response(request)

        # لو المستخدم مش في white_list وماعندوش token → رجّعه على login
        if request.path not in self.white_list:
            if not request.session.get('user_token'):
                return redirect('login')

        return self.get_response(request)
