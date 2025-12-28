from django.urls import path
from . import views

app_name = 'chat_api'

urlpatterns = [
    # Authentication
    path('register/', views.register, name='register'),
    path('login/', views.login, name='login'),
    
    # Users
    path('users/search/', views.search_users, name='search_users'),
    
    # Chats
    path('chats/', views.chat_list, name='chat_list'),
    path('chats/create/<str:user_number>/', views.create_or_get_chat, name='create_chat'),
    
    # Messages
    path('chats/<str:chat_id>/messages/', views.chat_messages, name='chat_messages'),
    path('chats/<str:chat_id>/messages/send/', views.send_message, name='send_message'),
]
