from django.db import models
import random
import uuid
from django.utils import timezone
from datetime import timedelta


class User(models.Model):
    """نموذج المستخدم مع دعم التوكن"""
    number = models.CharField(max_length=6, unique=True)
    name = models.CharField(max_length=255)
    password = models.CharField(max_length=255)
    token = models.CharField(max_length=255, blank=True, null=True)
    session_expiry = models.DateTimeField(blank=True, null=True)
    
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
        self.session_expiry = timezone.now() + timedelta(hours=24)  # صلاحية 24 ساعة
        self.save()
        return self.token
    
    def is_session_valid(self):
        """التحقق إذا كانت الجلسة صالحة"""
        if self.session_expiry and timezone.now() < self.session_expiry:
            return True
        return False

    def save(self, *args, **kwargs):
        # إنشاء token تلقائياً إذا لم يكن موجوداً
        if not self.token:
            self.token = str(uuid.uuid4())
        super().save(*args, **kwargs)
        
    def __str__(self):
        return f"{self.name} ({self.number})"


class Chat(models.Model):
    """نموذج المحادثة بين مستخدمين"""
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    users = models.ManyToManyField(User, related_name='user_chats')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = str(uuid.uuid4())
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Chat {self.id}"
    

class Message(models.Model):
    """نموذج الرسالة مع دعم النصوص والميديا"""
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    chat = models.ForeignKey('Chat', on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey('User', on_delete=models.CASCADE)
    content = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='chat_images/', blank=True, null=True)
    audio = models.FileField(upload_to='chat_audio/', blank=True, null=True)
    video = models.FileField(upload_to='chat_videos/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = str(uuid.uuid4())
        super().save(*args, **kwargs)
    
    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"Message {self.id} from {self.sender.number}"
