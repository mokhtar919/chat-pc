# تثبيت FFmpeg لإصلاح مشكلة الفيديو

## المشكلة
الفيديو يتوقف عند ثانية واحدة بسبب أن moov atom (metadata) في نهاية الملف بدلاً من البداية.

## الحل
تم إضافة إعادة ترميز تلقائية للفيديو باستخدام FFmpeg لضمان وضع moov atom في البداية.

## تثبيت FFmpeg

### Windows
1. تحميل FFmpeg من: https://ffmpeg.org/download.html
2. استخراج الملفات
3. إضافة مسار FFmpeg إلى PATH:
   - ابحث عن "Environment Variables" في Windows
   - أضف مسار `bin` من مجلد FFmpeg إلى PATH
   - مثال: `C:\ffmpeg\bin`

### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install ffmpeg
```

### macOS
```bash
brew install ffmpeg
```

### التحقق من التثبيت
```bash
ffmpeg -version
```

إذا ظهرت معلومات عن FFmpeg، فالتثبيت نجح.

## ملاحظات
- إذا لم يكن FFmpeg مثبتاً، سيتم استخدام الفيديو الأصلي (قد يكون هناك مشكلة في التشغيل)
- إعادة الترميز قد تأخذ بضع ثوانٍ حسب حجم الفيديو
- الفيديو المعاد ترميزه سيعمل بشكل صحيح في جميع المتصفحات








