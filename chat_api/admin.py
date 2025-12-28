from django.contrib import admin
from .models import User, Chat, Message


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ['number', 'name', 'session_expiry']
    search_fields = ['number', 'name']
    readonly_fields = ['token', 'session_expiry']


@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ['id', 'created_at']
    filter_horizontal = ['users']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'sender', 'chat', 'timestamp']
    list_filter = ['timestamp']
    search_fields = ['content', 'sender__number']
