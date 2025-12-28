# Chat API Endpoints - للـ Flutter

## Base URL
```
http://127.0.0.1:8000
```
**للـ Production:** استبدل بـ URL السيرفر الخاص بك

---

## 1️⃣ التسجيل (Register)

### Endpoint
```
POST /api/register/
```

### Request Body
```json
{
    "name": "اسم المستخدم",
    "password": "كلمة المرور"
}
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم التسجيل بنجاح",
    "user": {
        "id": 1,
        "number": "123456",
        "name": "اسم المستخدم",
        "token": "uuid-token-here"
    }
}
```

### Response (Error - 400)
```json
{
    "success": false,
    "errors": {
        "name": ["الاسم مطلوب"],
        "password": ["كلمة المرور مطلوبة"]
    }
}
```

---

## 2️⃣ تسجيل الدخول (Login)

### Endpoint
```
POST /api/login/
```

### Request Body
```json
{
    "number": "123456",
    "password": "كلمة المرور"
}
```

### Response (Success - 200)
```json
{
    "success": true,
    "message": "تم تسجيل الدخول بنجاح",
    "user": {
        "id": 1,
        "number": "123456",
        "name": "اسم المستخدم",
        "token": "uuid-token-here"
    }
}
```

### Response (Error - 404)
```json
{
    "success": false,
    "message": "المستخدم غير موجود"
}
```

### Response (Error - 401)
```json
{
    "success": false,
    "message": "كلمة المرور غير صحيحة"
}
```

---

## 3️⃣ البحث عن مستخدمين (Search Users)

### Endpoint
```
GET /api/users/search/?q=<query>
```

### Headers
```
Authorization: Token <your_token>
```

### Example
```
GET /api/users/search/?q=ahmed
```

### Response (Success - 200)
```json
{
    "success": true,
    "users": [
        {
            "id": 2,
            "number": "654321",
            "name": "أحمد محمد",
            "token": "..."
        },
        {
            "id": 3,
            "number": "789012",
            "name": "أحمد علي",
            "token": "..."
        }
    ]
}
```

---

## 4️⃣ قائمة المحادثات (Chat List)

### Endpoint
```
GET /api/chats/
```

### Headers
```
Authorization: Token <your_token>
```

### Response (Success - 200)
```json
{
    "success": true,
    "chats": [
        {
            "id": "chat-uuid-123",
            "other_user_number": "654321",
            "other_user_name": "أحمد محمد",
            "last_message": {
                "content": "مرحبا كيف حالك؟",
                "timestamp": "2025-12-28T16:30:00Z",
                "sender": "654321"
            },
            "created_at": "2025-12-28T10:00:00Z"
        }
    ]
}
```

---

## 5️⃣ إنشاء محادثة (Create Chat)

### Endpoint
```
POST /api/chats/create/<user_number>/
```

### Headers
```
Authorization: Token <your_token>
```

### Example
```
POST /api/chats/create/654321/
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم إنشاء المحادثة بنجاح",
    "chat": {
        "id": "chat-uuid-123",
        "other_user_number": "654321",
        "other_user_name": "أحمد محمد",
        "last_message": null,
        "created_at": "2025-12-28T16:40:00Z"
    }
}
```

### Response (Error - 404)
```json
{
    "success": false,
    "message": "المستخدم غير موجود"
}
```

---

## 6️⃣ رسائل المحادثة (Chat Messages)

### Endpoint
```
GET /api/chats/<chat_id>/messages/
```

### Headers
```
Authorization: Token <your_token>
```

### Example
```
GET /api/chats/chat-uuid-123/messages/
```

### Response (Success - 200)
```json
{
    "success": true,
    "messages": [
        {
            "id": "msg-uuid-1",
            "sender_number": "123456",
            "sender_name": "أنت",
            "content": "مرحبا",
            "image": null,
            "audio": null,
            "video": null,
            "timestamp": "2025-12-28T16:30:00Z"
        },
        {
            "id": "msg-uuid-2",
            "sender_number": "654321",
            "sender_name": "أحمد محمد",
            "content": "أهلا بك",
            "image": "/media/chat_images/image123.jpg",
            "audio": null,
            "video": null,
            "timestamp": "2025-12-28T16:31:00Z"
        }
    ]
}
```

---

## 7️⃣ إرسال رسالة نصية (Send Text Message)

### Endpoint
```
POST /api/chats/<chat_id>/messages/send/
```

### Headers
```
Authorization: Token <your_token>
Content-Type: application/json
```

### Request Body
```json
{
    "content": "مرحبا كيف حالك؟"
}
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم إرسال الرسالة بنجاح",
    "data": {
        "id": "msg-uuid-123",
        "sender_number": "123456",
        "sender_name": "اسمك",
        "content": "مرحبا كيف حالك؟",
        "image": null,
        "audio": null,
        "video": null,
        "timestamp": "2025-12-28T16:40:00Z"
    }
}
```

---

## 8️⃣ إرسال رسالة مع صورة (Send Message with Image)

### Endpoint
```
POST /api/chats/<chat_id>/messages/send/
```

### Headers
```
Authorization: Token <your_token>
Content-Type: multipart/form-data
```

### Request Body (Form Data)
```
content: "شوف الصورة دي" (اختياري)
image: <file>
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم إرسال الرسالة بنجاح",
    "data": {
        "id": "msg-uuid-456",
        "sender_number": "123456",
        "sender_name": "اسمك",
        "content": "شوف الصورة دي",
        "image": "/media/chat_images/image_xyz.jpg",
        "audio": null,
        "video": null,
        "timestamp": "2025-12-28T16:45:00Z"
    }
}
```

---

## 9️⃣ إرسال رسالة مع صوت (Send Message with Audio)

### Endpoint
```
POST /api/chats/<chat_id>/messages/send/
```

### Headers
```
Authorization: Token <your_token>
Content-Type: multipart/form-data
```

### Request Body (Form Data)
```
audio: <file>
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم إرسال الرسالة بنجاح",
    "data": {
        "id": "msg-uuid-789",
        "sender_number": "123456",
        "sender_name": "اسمك",
        "content": "",
        "image": null,
        "audio": "/media/chat_audio/audio_xyz.mp3",
        "video": null,
        "timestamp": "2025-12-28T16:50:00Z"
    }
}
```

---

## 🔟 إرسال رسالة مع فيديو (Send Message with Video)

### Endpoint
```
POST /api/chats/<chat_id>/messages/send/
```

### Headers
```
Authorization: Token <your_token>
Content-Type: multipart/form-data
```

### Request Body (Form Data)
```
video: <file>
```

### Response (Success - 201)
```json
{
    "success": true,
    "message": "تم إرسال الرسالة بنجاح",
    "data": {
        "id": "msg-uuid-101",
        "sender_number": "123456",
        "sender_name": "اسمك",
        "content": "",
        "image": null,
        "audio": null,
        "video": "/media/chat_videos/video_xyz.mp4",
        "timestamp": "2025-12-28T16:55:00Z"
    }
}
```

---

## 📝 ملاحظات مهمة للـ Flutter

### 1. حفظ التوكن
بعد التسجيل أو تسجيل الدخول، احفظ التوكن في SharedPreferences:
```dart
final prefs = await SharedPreferences.getInstance();
await prefs.setString('token', token);
```

### 2. إضافة التوكن للطلبات
```dart
final token = prefs.getString('token');
final response = await http.get(
  Uri.parse('$baseUrl/api/chats/'),
  headers: {
    'Authorization': 'Token $token',
  },
);
```

### 3. إرسال ملفات
```dart
var request = http.MultipartRequest(
  'POST',
  Uri.parse('$baseUrl/api/chats/$chatId/messages/send/'),
);

request.headers['Authorization'] = 'Token $token';
request.fields['content'] = 'نص الرسالة';
request.files.add(
  await http.MultipartFile.fromPath('image', imagePath),
);

final response = await request.send();
```

### 4. عرض الميديا
```dart
// الصور
Image.network('$baseUrl${message.image}')

// الصوت والفيديو
VideoPlayerController.network('$baseUrl${message.video}')
```

### 5. معالجة الأخطاء
```dart
final data = jsonDecode(response.body);
if (data['success']) {
  // نجح
} else {
  // فشل
  print(data['message'] ?? data['errors']);
}
```

---

## 🔒 Authentication

- **التوكن صالح لمدة:** 24 ساعة
- **طريقة الإرسال:** في الـ Header كـ `Authorization: Token <token>`
- **عند انتهاء الصلاحية:** سيرجع خطأ 401، قم بتسجيل الدخول مرة أخرى

---

## 🌐 Status Codes

| Code | المعنى |
|------|--------|
| 200 | نجح الطلب |
| 201 | تم الإنشاء بنجاح |
| 400 | خطأ في البيانات |
| 401 | التوكن غير صالح |
| 404 | غير موجود |

---

## 🔌 WebSockets (Real-time Messaging)

يستخدم التطبيق WebSockets للرسائل الفورية ورفع الملفات الكبيرة بقطع صغيرة (Chunks).

### Connection URL
```
ws://127.0.0.1:8000/ws/api/chat/<chat_id>/?token=<your_token>
```
**مثال:** `ws://127.0.0.1:8000/ws/api/chat/chat-uuid-123/?token=your-token-here`

---

### 1️⃣ إرسال رسالة نصية (WebSocket)

**كائن الإرسال:**
```json
{
    "type": "message",
    "content": "نص الرسالة",
    "temp_id": "unique-id-from-flutter"
}
```

---

### 2️⃣ رفع ملف كبير بقطع (Chunked Upload)

لرفع فيديو أو ملف كبير، يتم تقسيمه إلى قطع وإرسالها عبر WebSocket:

**كائن إرسال القطعة:**
```json
{
    "type": "file_chunk",
    "temp_id": "file-unique-id",
    "chunk_index": 0,
    "total_chunks": 10,
    "chunk_data": "base64-content",
    "file_type": "video", // أو image أو audio
    "file_name": "video.mp4",
    "file_size": 1048576
}
```

---

### 3️⃣ استقبال الرسائل (WebSocket Event)

عندما يرسل أي شخص رسالة (أو عند اكتمال رفع ملف)، سيصلك هذا الكائن:

**كائن الاستلام:**
```json
{
    "type": "chat_message",
    "message": {
        "id": "msg-uuid",
        "sender_number": "123456",
        "sender_name": "اسم المرسل",
        "content": "نص الرسالة",
        "image": null, // أو URL الصورة
        "audio": null, // أو URL الصوت
        "video": null, // أو URL الفيديو
        "timestamp": "2025-12-28T17:00:00Z",
        "temp_id": "unique-id-from-flutter"
    }
}
```

---

### 4️⃣ تأكيد استلام القطعة (Chunk Received)

ترجع بعد كل قطعة ترسلها للتأكد من وصولها:
```json
{
    "type": "chunk_received",
    "temp_id": "file-unique-id",
    "chunk_index": 0
}
```

---

## 🔒 الميزات التقنية المضافة:
- **Video Fixing**: يتم إصلاح moov atom للفيديو تلقائياً ليعمل على الـ iOS والـ Web.
- **Chunked Upload**: يدعم رفع الملفات مهما كان حجمها بدون استهلاك الذاكرة.
- **Real-time**: تحديث فوري للمحادثة لجميع الأطراف.
