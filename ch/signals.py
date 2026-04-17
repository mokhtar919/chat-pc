"""
Django signals لإعادة ترميز الفيديوهات تلقائياً عند الحفظ
"""

from django.db.models.signals import post_save, post_init
from django.dispatch import receiver
from django.core.files.base import ContentFile
from .models import Message, User
from ch.utils.ffmpeg_utils import ffmpeg_available, build_ffmpeg_cmd
import os
import subprocess
import tempfile
import uuid
from django.utils import timezone


def reencode_video_file(video_path):
    """
    إعادة ترميز ملف فيديو لضمان moov atom في البداية
    """
    if not os.path.exists(video_path):
        return None
    
    # التحقق من moov atom أولاً
    try:
        with open(video_path, 'rb') as f:
            data = f.read(10000)  # قراءة أول 10KB
        
        moov_pos = data.find(b'moov')
        mdat_pos = data.find(b'mdat')
        
        # إذا كان moov في البداية، لا حاجة لإعادة الترميز
        if moov_pos != -1 and mdat_pos != -1 and moov_pos < mdat_pos:
            return None
    except:
        pass
    
    # التحقق من وجود ffmpeg
    if not ffmpeg_available():
        print("⚠️ ffmpeg غير متوفر - لن يتم إعادة ترميز الفيديو")
        return None
    
    input_file = None
    output_file = None
    
    try:
        # إنشاء ملفات مؤقتة
        ext = os.path.splitext(video_path)[1] or '.mp4'
        input_file = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
        output_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        
        # نسخ الفيديو الأصلي
        with open(video_path, 'rb') as f:
            input_file.write(f.read())
        input_file.close()
        
        # إعادة ترميز الفيديو
        cmd = build_ffmpeg_cmd(
            '-i', input_file.name,
            '-movflags', 'faststart',  # moov atom في البداية
            '-c:v', 'libx264',  # إعادة ترميز الفيديو
            '-preset', 'fast',  # سرعة متوسطة
            '-crf', '23',  # جودة جيدة
            '-c:a', 'aac',  # إعادة ترميز الصوت
            '-b:a', '128k',  # bitrate للصوت
            '-y',
            output_file.name
        )
        
        print(f"🔄 إعادة ترميز الفيديو: {os.path.basename(video_path)}")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 دقائق timeout
        )
        
        if result.returncode != 0:
            print(f"⚠️ فشل إعادة الترميز: {result.stderr[:200]}")
            return None
        
        # التحقق من أن الملف تم إنشاؤه
        if not os.path.exists(output_file.name):
            return None
        
        # قراءة الفيديو المعاد ترميزه
        with open(output_file.name, 'rb') as f:
            reencoded_data = f.read()
        
        if len(reencoded_data) == 0:
            return None
        
        # التحقق من أن moov في البداية
        moov_pos = reencoded_data.find(b'moov')
        mdat_pos = reencoded_data.find(b'mdat')
        
        if moov_pos != -1 and mdat_pos != -1 and moov_pos < mdat_pos:
            print(f"✓ تم إعادة الترميز بنجاح - moov في البداية")
            return reencoded_data
        else:
            print(f"⚠️ moov atom لا يزال في النهاية بعد إعادة الترميز")
            return None
            
    except Exception as e:
        print(f"⚠️ خطأ في إعادة ترميز الفيديو: {e}")
        return None
        
    finally:
        # تنظيف الملفات المؤقتة
        try:
            if input_file and os.path.exists(input_file.name):
                os.unlink(input_file.name)
            if output_file and os.path.exists(output_file.name):
                os.unlink(output_file.name)
        except:
            pass


@receiver(post_save, sender=Message)
def process_video_on_save(sender, instance, created, **kwargs):
    """
    معالجة الفيديو تلقائياً عند حفظ الرسالة
    """
    # فقط للمرسلات الجديدة التي تحتوي على فيديو
    if not created or not instance.video:
        return
    
    # تجنب loop - إذا كان الفيديو تم معالجته بالفعل
    if hasattr(instance, '_video_processed'):
        return
    
    try:
        video_path = instance.video.path
        
        # إعادة ترميز الفيديو
        reencoded_data = reencode_video_file(video_path)
        
        if reencoded_data:
            # حفظ الفيديو المعاد ترميزه
            try:
                old_path = instance.video.path if instance.video else None
                old_name = instance.video.name if instance.video else None
                
                # حذف القديم
                if old_path and os.path.exists(old_path):
                    try:
                        os.remove(old_path)
                    except:
                        pass
                
                # حفظ الجديد
                new_filename = f'{uuid.uuid4()}.mp4'
                instance.video.save(new_filename, ContentFile(reencoded_data), save=False)
                
                # حفظ الرسالة مرة أخرى بدون trigger للـ signal (تجنب loop)
                instance._video_processed = True
                Message.objects.filter(id=instance.id).update(video=instance.video.name)
                
                print(f"✓ تم إعادة ترميز وحفظ الفيديو بنجاح: {instance.id}")
            except Exception as save_error:
                print(f"⚠️ خطأ في حفظ الفيديو المعاد ترميزه: {save_error}")
             
    except Exception as e:
        print(f"⚠️ خطأ في معالجة الفيديو: {e}")
        import traceback
        traceback.print_exc()


def send_notification(user_number, notification_type, data):
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        
        channel_layer = get_channel_layer()
        user_group = f'notifications_{user_number}'
        
        if notification_type == 'new_message':
            async_to_sync(channel_layer.group_send)(
                user_group,
                {
                    'type': 'new_message_notification',
                    'chat_id': data.get('chat_id'),
                    'sender_number': data.get('sender_number'),
                    'sender_name': data.get('sender_name'),
                    'content': data.get('content', ''),
                    'timestamp': data.get('timestamp'),
                }
            )
    except Exception as e:
        print(f"Error sending notification: {e}")


@receiver(post_save, sender=Message)
def notify_new_message(sender, instance, created, **kwargs):
    if not created:
        return
    
    try:
        chat = instance.chat
        sender = instance.sender
        
        for user in chat.users.all():
            if user.id != sender.id:
                send_notification(
                    user.number,
                    'new_message',
                    {
                        'chat_id': str(chat.id),
                        'sender_number': sender.number,
                        'sender_name': sender.name,
                        'content': instance.content or '',
                        'timestamp': instance.timestamp.isoformat() if instance.timestamp else None,
                    }
                )
    except Exception as e:
        print(f"Error in notify_new_message: {e}")


@receiver(post_save, sender=User)
def notify_user_online(sender, instance, created, **kwargs):
    """إشعار عند تسجيل دخول المستخدم"""
    if created:
        return
    
    try:
        if instance.is_online and instance.status == 'online':
            from ch.models import Chat
            
            chats = Chat.objects.filter(users=instance)
            notified_users = set()
            
            for chat in chats:
                for user in chat.users.all():
                    if user.id != instance.id and user.id not in notified_users:
                        send_notification(
                            user.number,
                            'user_online',
                            {
                                'user_number': instance.number,
                                'user_name': instance.name,
                            }
                        )
                        notified_users.add(user.id)
    except Exception as e:
        print(f"⚠️ خطأ في إشعار تسجيل الدخول: {e}")

