#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script لإعادة معالجة جميع الفيديوهات القديمة
يقرأ الفيديوهات من قاعدة البيانات ويعيد ترميزها لضمان moov atom في البداية
"""

import os
import sys
import django
import subprocess
import shutil
import tempfile
import uuid

# إصلاح encoding في Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# إعداد Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

from ch.models import Message
from ch.utils.ffmpeg_utils import ffmpeg_available, build_ffmpeg_cmd
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

def reencode_video(video_path, output_path):
    """إعادة ترميز الفيديو باستخدام ffmpeg مع faststart"""
    if not ffmpeg_available():
        raise Exception("ffmpeg غير متوفر - يرجى تثبيته أولاً")
    
    cmd = build_ffmpeg_cmd(
        '-i', video_path,
        '-movflags', 'faststart',  # moov atom في البداية
        '-c:v', 'libx264',  # إعادة ترميز الفيديو
        '-preset', 'fast',  # سرعة متوسطة
        '-crf', '23',  # جودة جيدة
        '-c:a', 'aac',  # إعادة ترميز الصوت
        '-b:a', '128k',  # bitrate للصوت
        '-y',
        output_path
    )
    
    print(f"  🔧 إعادة ترميز الفيديو: {os.path.basename(video_path)}")
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300  # 5 دقائق timeout
    )
    
    if result.returncode != 0:
        raise Exception(f"ffmpeg فشل: {result.stderr[:500]}")
    
    # التحقق من أن الملف تم إنشاؤه
    if not os.path.exists(output_path):
        raise Exception("الفيديو المعاد ترميزه غير موجود")
    
    # التحقق من أن moov في البداية
    with open(output_path, 'rb') as f:
        data = f.read(10000)  # قراءة أول 10KB للتحقق
    
    moov_pos = data.find(b'moov')
    mdat_pos = data.find(b'mdat')
    
    if moov_pos != -1 and mdat_pos != -1 and moov_pos < mdat_pos:
        print(f"  ✓ تم إعادة الترميز بنجاح - moov في البداية (moov={moov_pos}, mdat={mdat_pos})")
        return True
    else:
        raise Exception("moov atom لا يزال في النهاية بعد إعادة الترميز")

def process_video_message(message):
    """معالجة فيديو واحد"""
    if not message.video:
        return False
    
    video_path = message.video.path
    
    # التحقق من أن الملف موجود
    if not os.path.exists(video_path):
        print(f"  ⚠️ الملف غير موجود: {video_path}")
        return False
    
    # التحقق من moov atom أولاً
    try:
        with open(video_path, 'rb') as f:
            data = f.read(10000)
        
        moov_pos = data.find(b'moov')
        mdat_pos = data.find(b'mdat')
        
        if moov_pos != -1 and mdat_pos != -1 and moov_pos < mdat_pos:
            print(f"  ✓ الفيديو صحيح بالفعل - moov في البداية")
            return True
    except Exception as e:
        print(f"  ⚠️ خطأ في قراءة الفيديو: {e}")
        return False
    
    # الفيديو يحتاج إعادة ترميز
    print(f"\n🔄 معالجة الفيديو: {message.id}")
    print(f"  📁 المسار: {video_path}")
    
    input_file = None
    output_file = None
    
    try:
        # إنشاء ملفات مؤقتة
        ext = os.path.splitext(video_path)[1] or '.mp4'
        input_file = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
        output_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        
        # نسخ الفيديو الأصلي
        shutil.copy(video_path, input_file.name)
        input_file.close()
        
        # إعادة ترميز الفيديو
        reencode_video(input_file.name, output_file.name)
        
        # قراءة الفيديو المعاد ترميزه
        with open(output_file.name, 'rb') as f:
            reencoded_data = f.read()
        
        if len(reencoded_data) == 0:
            raise Exception("الفيديو المعاد ترميزه فارغ")
        
        # حفظ الفيديو الجديد
        old_path = message.video.path
        message.video.delete(save=False)  # حذف القديم
        
        # حفظ الجديد
        new_filename = f'{uuid.uuid4()}.mp4'
        message.video.save(new_filename, ContentFile(reencoded_data), save=True)
        
        print(f"  ✓ تم حفظ الفيديو المعاد ترميزه بنجاح")
        print(f"  📊 الحجم الأصلي: {os.path.getsize(old_path) if os.path.exists(old_path) else 0} bytes")
        print(f"  📊 الحجم الجديد: {len(reencoded_data)} bytes")
        
        return True
        
    except Exception as e:
        print(f"  ❌ فشل في معالجة الفيديو: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # تنظيف الملفات المؤقتة
        try:
            if input_file and os.path.exists(input_file.name):
                os.unlink(input_file.name)
            if output_file and os.path.exists(output_file.name):
                os.unlink(output_file.name)
        except:
            pass

def main():
    """الدالة الرئيسية"""
    print("=" * 60)
    print("🔄 بدء إعادة معالجة الفيديوهات القديمة...")
    print("=" * 60)
    
    # التحقق من وجود ffmpeg
    if not ffmpeg_available():
        print("❌ خطأ: ffmpeg غير متوفر!")
        print("   يرجى تثبيت ffmpeg أولاً:")
        print("   - Windows: https://ffmpeg.org/download.html")
        print("   - Linux: sudo apt-get install ffmpeg")
        print("   - Mac: brew install ffmpeg")
        return
    
    print("✓ ffmpeg متوفر\n")
    
    # جلب جميع الرسائل التي تحتوي على فيديو
    video_messages = Message.objects.exclude(video='').exclude(video=None)
    total = video_messages.count()
    
    print(f"📊 عدد الفيديوهات: {total}\n")
    
    if total == 0:
        print("✓ لا توجد فيديوهات للمعالجة")
        return
    
    # معالجة كل فيديو
    success_count = 0
    fail_count = 0
    skip_count = 0
    
    for i, message in enumerate(video_messages, 1):
        print(f"\n[{i}/{total}] معالجة رسالة: {message.id}")
        
        try:
            result = process_video_message(message)
            if result:
                success_count += 1
            else:
                skip_count += 1
        except Exception as e:
            print(f"  ❌ خطأ: {e}")
            fail_count += 1
    
    # ملخص النتائج
    print("\n" + "=" * 60)
    print("📊 ملخص النتائج:")
    print("=" * 60)
    print(f"  ✓ نجحت: {success_count}")
    print(f"  ⚠️ تم تخطيها: {skip_count}")
    print(f"  ❌ فشلت: {fail_count}")
    print(f"  📊 المجموع: {total}")
    print("=" * 60)
    
    if success_count > 0:
        print("\n✓ تم إعادة معالجة الفيديوهات بنجاح!")
        print("  يمكنك الآن تجربة تشغيل الفيديوهات - يجب أن تعمل بشكل صحيح")

if __name__ == '__main__':
    main()

