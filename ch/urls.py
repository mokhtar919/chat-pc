from django.urls import path, re_path
from django.conf import settings
from django.conf.urls.static import static
from .views import (
    home,
    register_view,
    login_view,
    chat_list,
    chat_detail,
    search_user,
    send_message,
    serve_media_file,
    # API views
    api_register,
    api_login,
    api_chat_list,
    api_chat_history,
    api_send_message,
)

urlpatterns = [
    # Web routes
    path('', home, name='home'),
    path('register/', register_view, name='register'),
    path('login/', login_view, name='login'),
    path('chats/', chat_list, name='chat_list'),
    path('chat/<str:chat_id>/', chat_detail, name='chat_detail'),
    path('search/', search_user, name='search_user'),
    path('chat/<int:chat_id>/send/', send_message, name='send_message'),

    # Media (Range-enabled)
    re_path(r'^media/(?P<path>.*)$', serve_media_file, name='serve_media'),

    # API routes for Flutter
    path('api/register/', api_register, name='api_register'),
    path('api/login/', api_login, name='api_login'),
    path('api/chats/', api_chat_list, name='api_chat_list'),
    path('api/chats/<str:chat_id>/history/', api_chat_history, name='api_chat_history'),
    path('api/chats/<str:chat_id>/send/', api_send_message, name='api_send_message'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)