from rest_framework import serializers
from .models import User, Chat, Message

def build_media_url(request, media_obj):
    if not media_obj:
        return None
    path = f"/api/media/{media_obj.id}/"
    if request:
        return request.build_absolute_uri(path)
    return path

class UserSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'number', 'name', 'token', 'bio', 'avatar', 'is_online', 'last_seen', 'show_name', 'show_avatar', 'status']
    
    def get_avatar(self, obj):
        request = self.context.get('request')
        if obj.avatar_media and obj.show_avatar:
            return build_media_url(request, obj.avatar_media)
        return None

class MessageSerializer(serializers.ModelSerializer):
    sender_number = serializers.CharField(source='sender.number', read_only=True)
    sender_name = serializers.CharField(source='sender.name', read_only=True)
    receiver_number = serializers.SerializerMethodField()
    
    image = serializers.SerializerMethodField()
    audio = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()
    
    class Meta:
        model = Message
        fields = ['id', 'content', 'image', 'audio', 'video', 'timestamp', 'sender_number', 'sender_name', 'receiver_number', 'seen', 'seen_at']

    def get_receiver_number(self, obj):
        request = self.context.get('request')
        if not request: return None
        for u in obj.chat.users.all():
            if u.id != obj.sender.id:
                return u.number
        return None
    
    def get_image(self, obj):
        return build_media_url(self.context.get('request'), obj.image_media)
    
    def get_audio(self, obj):
        return build_media_url(self.context.get('request'), obj.audio_media)
        
    def get_video(self, obj):
        return build_media_url(self.context.get('request'), obj.video_media)


class ChatSerializer(serializers.ModelSerializer):
    other_user_number = serializers.SerializerMethodField()
    other_user_name = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Chat
        fields = ['id', 'other_user_number', 'other_user_name', 'created_at', 'last_message', 'unread_count']

    def get_other_user_number(self, obj):
        request = self.context.get('request')
        if request and request.user:
            for u in obj.users.all():
                if u.id != request.user.id and u.number != '000000':
                    return u.number
        return None

    def get_other_user_name(self, obj):
        request = self.context.get('request')
        if request and request.user:
            for u in obj.users.all():
                if u.id != request.user.id and u.number != '000000':
                    return u.name if u.show_name else None
        return None

    def get_last_message(self, obj):
        msg = obj.message_set.order_by('-timestamp').first()
        if not msg:
            return None
        
        request = self.context.get('request')

        return {
            'content': msg.content,
            'image': build_media_url(request, msg.image_media),
            'audio': build_media_url(request, msg.audio_media),
            'video': build_media_url(request, msg.video_media),
            'timestamp': msg.timestamp.isoformat() if msg.timestamp else None,
            'sender_number': msg.sender.number if msg.sender else None,
        }

    def get_unread_count(self, obj):
        request = self.context.get('request')
        if request and request.user:
            return obj.message_set.filter(seen=False).exclude(sender=request.user).count()
        return 0

class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(required=False, allow_blank=True)