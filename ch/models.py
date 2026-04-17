from django.db import models
import random
import uuid
from django.utils import timezone
from datetime import timedelta

class MediaStorage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    data = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Media {self.file_name} ({self.content_type})"

class User(models.Model):
    number = models.CharField(max_length=6, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    password = models.CharField(max_length=255)
    token = models.CharField(max_length=255, blank=True, null=True, db_index=True)
    session_expiry = models.DateTimeField(blank=True, null=True)
    
    avatar_media = models.ForeignKey(MediaStorage, related_name='user_avatars', on_delete=models.SET_NULL, null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True, null=True)
    status = models.CharField(max_length=50, default='offline')
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(auto_now=True)
    show_name = models.BooleanField(default=True)
    show_avatar = models.BooleanField(default=True)
    
    @staticmethod
    def generate_unique_number():
        """توليد رقم عشوائي مكوّن من 6 أرقام غير مكرر"""
        while True:
            number = ''.join(random.choices('0123456789', k=6))
            if not User.objects.filter(number=number).exists():
                return number
    
    def generate_session_token(self):
        """توليد توكن فريد للجلسة"""
        self.token = str(uuid.uuid4())
        self.session_expiry = timezone.now() + timedelta(hours=1)
        self.save()
        return self.token
    
    def is_session_valid(self):
        """التحقق إذا كانت الجلسة صالحة"""
        if self.session_expiry and timezone.now() < self.session_expiry:
            return True
        return False

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = str(uuid.uuid4())
        super().save(*args, **kwargs)
        
    def __str__(self):
        return f"{self.name} ({self.number})"


class Chat(models.Model):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    users = models.ManyToManyField(User, related_name='user_chats')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = str(uuid.uuid4())
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Chat {self.id}"
    
  
class Message(models.Model):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    chat = models.ForeignKey('Chat', on_delete=models.CASCADE)
    sender = models.ForeignKey('User', on_delete=models.CASCADE)
    content = models.TextField(blank=True, null=True)
    
    image_media = models.ForeignKey(MediaStorage, related_name='image_msgs', on_delete=models.SET_NULL, null=True, blank=True)
    audio_media = models.ForeignKey(MediaStorage, related_name='audio_msgs', on_delete=models.SET_NULL, null=True, blank=True)
    video_media = models.ForeignKey(MediaStorage, related_name='video_msgs', on_delete=models.SET_NULL, null=True, blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    seen = models.BooleanField(default=False)
    seen_at = models.DateTimeField(blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = str(uuid.uuid4())
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Message {self.id} from {self.sender.number}"