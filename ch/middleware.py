from django.shortcuts import redirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django.http import JsonResponse, HttpResponse


class DisableCSRFForAPI(MiddlewareMixin):
    """Middleware لإعفاء الـ API endpoints من CSRF protection"""
    def process_request(self, request):
        # إعفاء كل الـ API endpoints من CSRF
        if request.path.startswith('/api/'):
            setattr(request, '_dont_enforce_csrf_checks', True)
        return None


class CorsMiddleware:
    """Custom CORS middleware for handling preflight requests"""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Add CORS headers to all responses
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, PATCH, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-CSRFToken, Accept, Origin, X-Requested-With'
        response['Access-Control-Max-Age'] = '86400'
        
        return response