# ch/serializers.py
from rest_framework import serializers
from .models import User, Chat, Message

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'number', 'name', 'token']
        read_only_fields = ['id', 'number', 'token']

class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=True)
    password = serializers.CharField(max_length=100, required=True, write_only=True)
    
    def validate_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("الاسم مطلوب")
        return value.strip()
    
    def validate_password(self, value):
        if not value.strip():
            raise serializers.ValidationError("كلمة المرور مطلوبة")
        return value.strip()

class LoginSerializer(serializers.Serializer):
    number = serializers.CharField(required=True)
    
    def validate_number(self, value):
        if not value.strip():
            raise serializers.ValidationError("الرقم مطلوب")
        return value.strip()

class ChatSerializer(serializers.ModelSerializer):
    other_user_number = serializers.SerializerMethodField()
    other_user_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Chat
        fields = ['id', 'other_user_number', 'other_user_name']
    
    def get_other_user_number(self, obj):
        request_user = self.context.get('request_user')
        other_user = obj.users.exclude(id=request_user.id).first()
        return other_user.number if other_user else None
    
    def get_other_user_name(self, obj):
        request_user = self.context.get('request_user')
        other_user = obj.users.exclude(id=request_user.id).first()
        return other_user.name if other_user else None

class MessageSerializer(serializers.ModelSerializer):
    sender = serializers.CharField(source='sender.number', read_only=True)
    
    class Meta:
        model = Message
        fields = ['id', 'sender', 'content', 'image', 'audio', 'video', 'timestamp']
        read_only_fields = ['id', 'sender', 'timestamp']

class SendMessageSerializer(serializers.Serializer):
    message = serializers.CharField(required=False, allow_blank=True)
    content = serializers.CharField(required=False, allow_blank=True)
    image = serializers.ImageField(required=False)
    audio = serializers.FileField(required=False)
    video = serializers.FileField(required=False)
    
    def validate(self, data):
        message_text = (data.get('message') or data.get('content') or '').strip()
        if not message_text and not data.get('image') and not data.get('audio') and not data.get('video'):
            raise serializers.ValidationError("لا يمكن إرسال رسالة فارغة")
        return data