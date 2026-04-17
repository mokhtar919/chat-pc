from django.urls import path
from . import views

app_name = 'ch'

urlpatterns = [
    # API endpoints
    path('register/', views.register, name='register'),
    path('login/', views.login, name='login'),
    path('chats/', views.chat_list, name='chat_list'),
    path('chats/<str:chat_id>/messages/', views.chat_messages, name='chat_messages'),
    path('chats/<str:chat_id>/messages/send/', views.send_message, name='send_message'),
    path('chats/create/<str:user_number>/', views.create_or_get_chat, name='create_chat'),
    path('users/search/', views.search_users, name='search_users'),
    path('profile/status/', views.update_status, name='update_status'),
    path('profile/<str:user_number>/', views.user_profile, name='user_profile'),
    path('profile/', views.profile, name='profile'),

    # DB Media Stream
    path('media/<uuid:media_id>/', views.serve_media_file, name='serve_media'),
]