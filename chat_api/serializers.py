from rest_framework import serializers
from .models import User, Chat, Message


class UserSerializer(serializers.ModelSerializer):
    """Serializer لعرض بيانات المستخدم"""
    class Meta:
        model = User
        fields = ['id', 'number', 'name', 'token']
        read_only_fields = ['id', 'number', 'token']


class RegisterSerializer(serializers.Serializer):
    """Serializer للتسجيل"""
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
    """Serializer لتسجيل الدخول"""
    number = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)
    
    def validate_number(self, value):
        if not value.strip():
            raise serializers.ValidationError("الرقم مطلوب")
        return value.strip()
    
    def validate_password(self, value):
        if not value.strip():
            raise serializers.ValidationError("كلمة المرور مطلوبة")
        return value.strip()


class ChatSerializer(serializers.ModelSerializer):
    """Serializer لعرض المحادثات"""
    other_user_number = serializers.SerializerMethodField()
    other_user_name = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    
    class Meta:
        model = Chat
        fields = ['id', 'other_user_number', 'other_user_name', 'last_message', 'created_at']
    
    def get_other_user_number(self, obj):
        request_user = self.context.get('request_user')
        if request_user:
            other_user = obj.users.exclude(id=request_user.id).first()
            return other_user.number if other_user else None
        return None
    
    def get_other_user_name(self, obj):
        request_user = self.context.get('request_user')
        if request_user:
            other_user = obj.users.exclude(id=request_user.id).first()
            return other_user.name if other_user else None
        return None
    
    def get_last_message(self, obj):
        last_msg = obj.messages.order_by('-timestamp').first()
        if last_msg:
            return {
                'content': last_msg.content,
                'timestamp': last_msg.timestamp,
                'sender': last_msg.sender.number
            }
        return None


class MessageSerializer(serializers.ModelSerializer):
    """Serializer لعرض الرسائل"""
    sender_number = serializers.CharField(source='sender.number', read_only=True)
    sender_name = serializers.CharField(source='sender.name', read_only=True)
    
    class Meta:
        model = Message
        fields = ['id', 'sender_number', 'sender_name', 'content', 'image', 'audio', 'video', 'timestamp']
        read_only_fields = ['id', 'sender_number', 'sender_name', 'timestamp']


class SendMessageSerializer(serializers.Serializer):
    """Serializer لإرسال رسالة"""
    content = serializers.CharField(required=False, allow_blank=True)
    image = serializers.ImageField(required=False)
    audio = serializers.FileField(required=False)
    video = serializers.FileField(required=False)
    
    def validate(self, data):
        content = (data.get('content') or '').strip()
        if not content and not data.get('image') and not data.get('audio') and not data.get('video'):
            raise serializers.ValidationError("لا يمكن إرسال رسالة فارغة")
        return data
