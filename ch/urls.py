from django.urls import path
from .views import register_view, login_view, chat_list, chat_detail, home, search_user, send_message
from django.conf import settings
from django.conf.urls.static import static
from . import views

urlpatterns = [
    path('', home, name='home'),
    path('register/', register_view, name='register'),
    path('login/', login_view, name='login'),
    path('chats/', chat_list, name='chat_list'),
    path('chat/<str:chat_id>/', chat_detail, name='chat_detail'),
    path('search/', search_user, name='search_user'),
    path('chat/<int:chat_id>/send/', send_message, name='send_message'),
    
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)