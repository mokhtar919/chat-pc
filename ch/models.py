from django.db import models
import random
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.urls import path
import hashlib
import time
import random
import uuid
from django.utils import timezone
from datetime import timedelta


class User(models.Model):
    # الحقول الأخرى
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
        self.token = str(uuid.uuid4())  # توليد UUID
        self.session_expiry = timezone.now() + timedelta(hours=1)  # تحديد صلاحية الجلسة لمدة ساعة
        self.save()  # حفظ التوكن في قاعدة البيانات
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
    
    def generate_token(self):
        """Generate an authentication token for this user"""
        # Combine user number with timestamp and secret key for uniqueness
        string_to_hash = f"{self.number}:{time.time()}:YOUR_SECRET_KEY"
        # Create SHA-256 hash
        token = hashlib.sha256(string_to_hash.encode()).hexdigest()
        return token
    

class Chat(models.Model):
    users = models.ManyToManyField(User)
    created_at = models.DateTimeField(auto_now_add=True)
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    participants = models.ManyToManyField(User, related_name='chats')
    created_at = models.DateTimeField(auto_now_add=True)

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
    image = models.ImageField(upload_to='chat_images/', blank=True, null=True)
    audio = models.FileField(upload_to='chat_audio/', blank=True, null=True)
    video = models.FileField(upload_to='chat_videos/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = str(uuid.uuid4())
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Message {self.id} from {self.sender.number}"