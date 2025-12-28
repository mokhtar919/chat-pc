# Chat API Documentation

## نظرة عامة

تطبيق Chat API يوفر واجهة RESTful API للتواصل مع تطبيق Flutter. يدعم التسجيل، تسجيل الدخول، المحادثات، والرسائل (نص، صور، صوت، فيديو).

## Base URL

```
http://localhost:8000/api/
```

## Authentication

جميع الـ endpoints (ماعدا التسجيل وتسجيل الدخول) تتطلب token authentication.

### طريقة الإرسال:

**في الـ Header:**
```
Authorization: Token <your_token>
```

**أو في الـ Query Parameters:**
```
?token=<your_token>
```

## API Endpoints

### 1. التسجيل (Register)

**Endpoint:** `POST /api/register/`

**Body:**
```json
{
    "name": "اسم المستخدم",
    "password": "كلمة المرور"
}
```

**Response (Success):**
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

---

### 2. تسجيل الدخول (Login)

**Endpoint:** `POST /api/login/`

**Body:**
```json
{
    "number": "123456",
    "password": "كلمة المرور"
}
```

**Response (Success):**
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

---

### 3. البحث عن مستخدمين (Search Users)

**Endpoint:** `GET /api/users/search/?q=<query>`

**Headers:** `Authorization: Token <token>`

**Response (Success):**
```json
{
    "success": true,
    "users": [
        {
            "id": 2,
            "number": "654321",
            "name": "مستخدم آخر",
            "token": "..."
        }
    ]
}
```

---

### 4. قائمة المحادثات (Chat List)

**Endpoint:** `GET /api/chats/`

**Headers:** `Authorization: Token <token>`

**Response (Success):**
```json
{
    "success": true,
    "chats": [
        {
            "id": "chat-uuid",
            "other_user_number": "654321",
            "other_user_name": "مستخدم آخر",
            "last_message": {
                "content": "آخر رسالة",
                "timestamp": "2025-12-28T16:30:00Z",
                "sender": "654321"
            },
            "created_at": "2025-12-28T16:00:00Z"
        }
    ]
}
```

---

### 5. إنشاء محادثة (Create or Get Chat)

**Endpoint:** `POST /api/chats/create/<user_number>/`

**Headers:** `Authorization: Token <token>`

**Response (Success):**
```json
{
    "success": true,
    "message": "تم إنشاء المحادثة بنجاح",
    "chat": {
        "id": "chat-uuid",
        "other_user_number": "654321",
        "other_user_name": "مستخدم آخر",
        "last_message": null,
        "created_at": "2025-12-28T16:30:00Z"
    }
}
```

---

### 6. رسائل المحادثة (Chat Messages)

**Endpoint:** `GET /api/chats/<chat_id>/messages/`

**Headers:** `Authorization: Token <token>`

**Response (Success):**
```json
{
    "success": true,
    "messages": [
        {
            "id": "message-uuid",
            "sender_number": "123456",
            "sender_name": "اسم المستخدم",
            "content": "مرحبا",
            "image": null,
            "audio": null,
            "video": null,
            "timestamp": "2025-12-28T16:30:00Z"
        }
    ]
}
```

---

### 7. إرسال رسالة (Send Message)

**Endpoint:** `POST /api/chats/<chat_id>/messages/send/`

**Headers:** `Authorization: Token <token>`

**Body (JSON - للنص فقط):**
```json
{
    "content": "نص الرسالة"
}
```

**Body (Form Data - للميديا):**
```
content: نص الرسالة (اختياري)
image: ملف صورة (اختياري)
audio: ملف صوت (اختياري)
video: ملف فيديو (اختياري)
```

**Response (Success):**
```json
{
    "success": true,
    "message": "تم إرسال الرسالة بنجاح",
    "data": {
        "id": "message-uuid",
        "sender_number": "123456",
        "sender_name": "اسم المستخدم",
        "content": "نص الرسالة",
        "image": "/media/chat_images/image.jpg",
        "audio": null,
        "video": null,
        "timestamp": "2025-12-28T16:30:00Z"
    }
}
```

---

## Error Responses

جميع الـ endpoints ترجع error responses بنفس الصيغة:

```json
{
    "success": false,
    "message": "رسالة الخطأ",
    "errors": {
        "field_name": ["error message"]
    }
}
```

## Status Codes

- `200 OK` - نجاح العملية
- `201 Created` - تم إنشاء المورد بنجاح
- `400 Bad Request` - خطأ في البيانات المرسلة
- `401 Unauthorized` - التوكن غير صالح أو منتهي الصلاحية
- `404 Not Found` - المورد غير موجود

## ملاحظات للـ Flutter

1. **التوكن:** احفظ التوكن بعد التسجيل/تسجيل الدخول واستخدمه في جميع الطلبات
2. **صلاحية التوكن:** 24 ساعة
3. **الميديا:** استخدم `multipart/form-data` لإرسال الصور/الصوت/الفيديو
4. **الـ URLs:** جميع الـ media URLs تكون relative، أضف base URL قبلها
