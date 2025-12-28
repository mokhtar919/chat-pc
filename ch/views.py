import json
import mimetypes
import os
import re
import time
import uuid
import random
from django.conf import settings
from django.http import JsonResponse, FileResponse, StreamingHttpResponse, Http404, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Message, Chat, User
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password


def get_api_user(request):
    """
    مساعد بسيط لجلب المستخدم في مكالمات الـ API (لـ Flutter وغيره)
    - يحاول قراءة التوكن من:
      * Authorization: Token <token>
      * أو من الحقول token / auth_token في GET/POST
    """
    auth_header = request.headers.get("Authorization", "") or request.META.get("HTTP_AUTHORIZATION", "")
    token = None

    if auth_header.lower().startswith("token "):
        token = auth_header.split(" ", 1)[1].strip()
    else:
        token = request.GET.get("token") or request.GET.get("auth_token") \
            or request.POST.get("token") or request.POST.get("auth_token")

    if not token:
        return None

    try:
        return User.objects.get(token=token)
    except User.DoesNotExist:
        return None


@csrf_exempt
def send_message(request, chat_id):
    if request.method == 'POST':
        print("Request received")  # تأكيد استقبال الطلب
        
        user_number = request.session.get('user_number')
        if not user_number:
            print("User not authenticated")
            return JsonResponse({'status': 'error', 'message': 'User not authenticated'}, status=401)

        try:
            user = User.objects.get(number=user_number)
            chat = Chat.objects.get(id=chat_id)

            message_text = request.POST.get('message', '')
            image = request.FILES.get('image')
            audio = request.FILES.get('audio')
            video = request.FILES.get('video')

            message = Message.objects.create(
                chat=chat,
                sender=user,
                content=message_text,
                image=image,
                audio=audio,
                video=video
            )

            if message.video:
                # التحقق من أن الفيديو تمت معالجته (ffmpeg signal) قبل إعادة الرابط
                message.refresh_from_db()

            print("Message saved:", message.content)  # تأكيد حفظ الرسالة
            
            return JsonResponse({'status': 'success', 'message': message.content})

        except Exception as e:
            print("Error:", str(e))  # طباعة الخطأ في التيرمنال
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)

    

def chat_list(request):
    user_number = request.session.get('user_number')
    if not user_number:
        return redirect('login')

    user = get_object_or_404(User, number=user_number)
    chats = Chat.objects.filter(users=user).distinct()

    # البحث عن المستخدمين عبر الرقم العشوائي
    if request.method == 'POST':
        search_number = request.POST.get('search_number')
        try:
            found_user = User.objects.get(number=search_number)

            if found_user == user:
                messages.error(request, "You cannot chat with yourself!")
            else:
                # التحقق مما إذا كان هناك محادثة سابقة بين المستخدمين
                chat = Chat.objects.filter(users=user).filter(users=found_user).first()
                if not chat:
                    chat = Chat.objects.create()
                    chat.users.add(user, found_user)

                # استخدام رقم المستخدم الآخر بدلاً من chat.id
                return redirect('chat_detail', chat_id=found_user.number)

        except User.DoesNotExist:
            messages.error(request, "User not found!")

    # تجهيز بيانات المحادثات - استخدام رقم المستخدم الآخر
    chat_data = []
    for chat in chats:
        other_user = chat.users.exclude(id=user.id).first()
        if other_user:  # التأكد من وجود مستخدم آخر
            chat_data.append({
                'id': other_user.number,  # استخدام رقم المستخدم الآخر
                'other_user_number': other_user.number
            })

    # إذا كان الطلب AJAX، نرجع JSON فقط لتحديث المحادثات
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'chats': chat_data})

    return render(request, 'pages/chat_list.html', {'chats': chat_data, 'user': user})




@csrf_exempt
def chat_detail(request, chat_id):  # chat_id هنا سيكون رقم المستخدم الآخر
    # التحقق من تسجيل الدخول
    user_number = request.session.get('user_number')
    if not user_number:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'error': 'Unauthorized'}, status=401)
        return redirect('login')

    user = get_object_or_404(User, number=user_number)
    
    # البحث عن المستخدم الآخر باستخدام الرقم المرسل
    try:
        other_user = User.objects.get(number=chat_id)
    except User.DoesNotExist:
        messages.error(request, "المستخدم غير موجود!")
        return redirect('chat_list')
    
    # البحث عن المحادثة بين المستخدمين
    chat = Chat.objects.filter(users=user).filter(users=other_user).first()
    if not chat:
        # إنشاء محادثة جديدة إذا لم تكن موجودة
        chat = Chat.objects.create()
        chat.users.add(user, other_user)

    # معالجة إرسال رسالة جديدة (POST request)
    if request.method == 'POST':
        # التحقق من نوع الطلب
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
        
        # الحصول على محتوى الرسالة والملفات المرفقة
        message_text = request.POST.get('message', '').strip()
        image = request.FILES.get('image')
        audio = request.FILES.get('audio')
        video = request.FILES.get('video')

        # التحقق من أن الرسالة ليست فارغة
        if not message_text and not image and not audio and not video:
            if is_ajax:
                return JsonResponse({'error': 'Empty message'}, status=400)
            messages.error(request, "لا يمكن إرسال رسالة فارغة")
            return redirect('chat_detail', chat_id=other_user.number)

        # إنشاء الرسالة الجديدة
        new_message = Message.objects.create(
            chat=chat,
            sender=user,
            content=message_text,
            image=image,
            audio=audio,
            video=video
        )

        if new_message.video:
            # ضمان الحصول على رابط الفيديو بعد المعالجة بـ ffmpeg
            new_message.refresh_from_db()

        # إذا كان طلب AJAX، أرجع JSON
        if is_ajax:
            response_data = {
                'id': str(new_message.id),
                'sender': user.number,
                'content': new_message.content,
                'image': new_message.image.url if new_message.image else None,
                'audio': new_message.audio.url if new_message.audio else None,
                'video': new_message.video.url if new_message.video else None,
                'timestamp': new_message.timestamp.isoformat()
            }
            return JsonResponse(response_data)
        
        # إذا كان طلب عادي، أعد التوجيه
        messages.success(request, "تم إرسال الرسالة بنجاح")
        return redirect('chat_detail', chat_id=other_user.number)

    # معالجة طلبات AJAX لجلب الرسائل الجديدة
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' and request.method == 'GET':
        last_id = request.GET.get('last_id', 0)
        
        # تطبيق Long Polling (انتظار حتى توجد رسائل جديدة)
        attempts = 0
        while attempts < 30:  # 30 محاولة كحد أقصى (30 ثانية)
            new_messages = chat.message_set.filter(id__gt=last_id).order_by('timestamp')
            if new_messages.exists():
                break
            time.sleep(1)  # انتظر ثانية قبل إعادة المحاولة
            attempts += 1

        # تحضير بيانات الرسائل للرد
        messages_data = []
        for msg in new_messages:
            messages_data.append({
                'id': str(msg.id),
                'sender': msg.sender.number,
                'content': msg.content,
                'image': msg.image.url if msg.image else None,
                'audio': msg.audio.url if msg.audio else None,
                'video': msg.video.url if msg.video else None,
                'timestamp': msg.timestamp.isoformat()
            })

        return JsonResponse({'new_messages': messages_data})

    # عرض صفحة المحادثة العادية (GET request)
    messages_qs = chat.message_set.all().order_by('-timestamp')[:200]
    messages_list = list(messages_qs)[::-1]

    return render(request, 'pages/chat_detail.html', {
        'chat': chat,
        'messages': messages_list,
        'user': user,
        'other_user': other_user
    })


def home(request):
    return render(request, 'pages/home.html')


def generate_random_number():
    """توليد رقم عشوائي مكون من 6 أرقام غير مكرر"""
    while True:
        number = str(random.randint(100000, 999999))
        if not User.objects.filter(number=number).exists():
            return number




def register_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        password = request.POST.get('password')

        if not name or not password:
            messages.error(request, "الرجاء إدخال الاسم وكلمة المرور")
            return redirect('register')

        # إنشاء رقم عشوائي
        number = generate_random_number()

        # إنشاء المستخدم الجديد
        user = User.objects.create(
            number=number,
            name=name,
            password=password,  # الأفضل تشفيرها (شوف ملاحظة تحت)
            token=str(uuid.uuid4())
        )

        # حفظ بيانات المستخدم في الجلسة
        request.session['user_number'] = user.number
        request.session['user_token'] = user.token  

        messages.success(request, f"تم إنشاء الحساب بنجاح! رقمك: {user.number}")
        return redirect('register')
    
    return render(request, 'pages/register.html')




def login_view(request):
    if request.method == 'POST':
        number = request.POST.get('number')
        
        try:
            user = User.objects.get(number=number)
            
            # إنشاء token إذا لم يكن موجوداً
            if not user.token:
                user.token = str(uuid.uuid4())
                user.save()
            
            # حفظ في الجلسة - تأكد من حفظ الـ token!
            request.session['user_number'] = user.number
            request.session['user_token'] = user.token  # هذا السطر مهم!
            
            messages.success(request, f"مرحباً بعودتك! {user.number}")
            return redirect('chat_list')
            
        except User.DoesNotExist:
            messages.error(request, "المستخدم غير موجود!")
            return redirect('login')
    
    return render(request, 'pages/login.html')



def search_user(request):
    # ✅ تأكد أن المستخدم مسجل دخول ولن يتم تغييره
    if 'user_number' not in request.session:
        return redirect('login')  # لا يمكن الخروج من الجلسة

    user_number = request.session['user_number']
    user = get_object_or_404(User, number=user_number)  # ✅ تعريف المستخدم الحالي بشكل دقيق

    if request.method == 'POST':
        search_number = request.POST.get('search_number')

        # ✅ التحقق من أن المستخدم لا يبحث عن نفسه
        if search_number == str(user.number):  
            messages.error(request, "You cannot chat with yourself!")
            return redirect('search_and_chat')

        # ✅ البحث عن المستخدم الآخر مع ضمان عدم تعديل الجلسة
        other_user = User.objects.filter(number=search_number).first()
        if not other_user:
            messages.error(request, "User not found!")
            return redirect('search_and_chat')

        # ✅ البحث عن محادثة سابقة بين المستخدمين
        chat = Chat.objects.filter(users=user).filter(users=other_user).first()

        # ✅ إذا لم تكن هناك محادثة، يتم إنشاؤها دون تغيير الجلسة
        if not chat:
            chat = Chat.objects.create()
            chat.users.add(user, other_user)

        # ✅ الجلسة لا تتغير إطلاقًا، المستخدم الحالي ثابت
        return redirect('chat_detail', chat_id=chat.id)  # ✅ الذهاب للمحادثة دون تغيير المستخدم

    return render(request, 'pages/search_and_chat.html', {'user': user})


# =========================
# API endpoints لـ Flutter
# =========================


@csrf_exempt
def api_register(request):
    """تسجيل مستخدم جديد - API فقط (لـ Flutter)."""
    
    # 🔍 Debugging
    print("="*50)
    print("Method:", request.method)
    print("Content-Type:", request.content_type)
    print("Headers:", dict(request.headers))
    print("Body (raw):", request.body)
    print("POST data:", request.POST)
    print("="*50)
    
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    
    try:
        # محاولة قراءة JSON
        if request.content_type == "application/json":
            body_unicode = request.body.decode('utf-8')
            print("Body decoded:", body_unicode)
            data = json.loads(body_unicode)
            print("Data parsed:", data)
        else:
            data = request.POST.dict()
            print("POST dict:", data)
        
        name = data.get("name", "").strip()
        password = data.get("password", "").strip()
        
        print(f"Final - Name: '{name}', Password: '{password}'")
        
        if not name or not password:
            return JsonResponse({
                "error": "الاسم وكلمة المرور مطلوبان",
                "debug": {
                    "received_data": data,
                    "name": name,
                    "password": password
                }
            }, status=400)
        
        number = generate_random_number()
        user = User.objects.create(
            number=number,
            name=name,
            password=password,
            token=str(uuid.uuid4()),
        )
        
        return JsonResponse({
            "id": user.id,
            "number": user.number,
            "name": user.name,
            "token": user.token,
        }, status=201)
        
    except json.JSONDecodeError as e:
        print("JSON Decode Error:", str(e))
        return JsonResponse({"error": f"Invalid JSON: {str(e)}"}, status=400)
    except Exception as e:
        import traceback
        print("Exception:", traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)

@csrf_exempt
def api_login(request):
    """تسجيل الدخول - API (بنفس منطق الويب: بالرقم فقط)."""
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    try:
        if request.content_type == "application/json":
            data = json.loads(request.body.decode("utf-8") or "{}")
            number = (data.get("number") or "").strip()
        else:
            number = (request.POST.get("number") or "").strip()

        if not number:
            return JsonResponse({"error": "الرقم مطلوب"}, status=400)

        user = User.objects.get(number=number)
        if not user.token:
            user.token = str(uuid.uuid4())
            user.save()

        return JsonResponse(
            {
                "id": user.id,
                "number": user.number,
                "name": user.name,
                "token": user.token,
            }
        )
    except User.DoesNotExist:
        return JsonResponse({"error": "المستخدم غير موجود"}, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
def api_chat_list(request):
    """قائمة المحادثات للمستخدم الحالي (API)."""
    user = get_api_user(request)
    if not user:
        return JsonResponse({"error": "مصادقة مطلوبة"}, status=401)

    chats = Chat.objects.filter(users=user).distinct()
    chat_data = []
    for chat in chats:
        other_user = chat.users.exclude(id=user.id).first()
        if other_user:
            chat_data.append(
                {
                    "chat_id": chat.id,
                    "other_user_number": other_user.number,
                    "other_user_name": other_user.name,
                }
            )

    return JsonResponse({"chats": chat_data})


@csrf_exempt
def api_chat_history(request, chat_id):
    """
    جلب رسائل محادثة معينة (API).
    - chat_id هنا رقم المستخدم الآخر (نفس منطق chat_detail).
    """
    user = get_api_user(request)
    if not user:
        return JsonResponse({"error": "مصادقة مطلوبة"}, status=401)

    try:
        other_user = User.objects.get(number=chat_id)
    except User.DoesNotExist:
        return JsonResponse({"error": "المستخدم غير موجود"}, status=404)

    chat = Chat.objects.filter(users=user).filter(users=other_user).first()
    if not chat:
        return JsonResponse({"messages": []})

    messages_qs = chat.message_set.all().order_by("timestamp")
    messages_data = []
    for msg in messages_qs:
        messages_data.append(
            {
                "id": str(msg.id),
                "sender": msg.sender.number,
                "content": msg.content or "",
                "image": msg.image.url if msg.image else None,
                "audio": msg.audio.url if msg.audio else None,
                "video": msg.video.url if msg.video else None,
                "timestamp": msg.timestamp.isoformat(),
            }
        )

    return JsonResponse({"chat_id": chat.id, "messages": messages_data})


@csrf_exempt
def api_send_message(request, chat_id):
    """
    إرسال رسالة نص / صورة / صوت / فيديو عبر API.
    - يعتمد على التوكن بدلاً من الجلسة.
    - chat_id = رقم المستخدم الآخر (مثل chat_detail).
    - يدعم:
        * JSON body (للنص فقط)
        * أو multipart/form-data للميديا (مثل الويب).
    """
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    user = get_api_user(request)
    if not user:
        return JsonResponse({"error": "مصادقة مطلوبة"}, status=401)

    try:
        other_user = User.objects.get(number=chat_id)
    except User.DoesNotExist:
        return JsonResponse({"error": "المستخدم غير موجود"}, status=404)

    chat = Chat.objects.filter(users=user).filter(users=other_user).first()
    if not chat:
        chat = Chat.objects.create()
        chat.users.add(user, other_user)

    # قراءة المحتوى بناءً على نوع الطلب
    message_text = ""
    image = None
    audio = None
    video = None

    if request.content_type and "application/json" in request.content_type:
        data = json.loads(request.body.decode("utf-8") or "{}")
        message_text = (data.get("message") or data.get("content") or "").strip()
        # للميديا في Flutter، استخدم endpoint الرفع الحالي عبر multipart
    else:
        message_text = (request.POST.get("message") or "").strip()
        image = request.FILES.get("image")
        audio = request.FILES.get("audio")
        video = request.FILES.get("video")

    if not message_text and not image and not audio and not video:
        return JsonResponse({"error": "لا يمكن إرسال رسالة فارغة"}, status=400)

    try:
        # إنشاء الرسالة وحفظها في قاعدة البيانات
        new_message = Message.objects.create(
            chat=chat,
            sender=user,
            content=message_text,
            image=image,
            audio=audio,
            video=video,
        )
        
        # التأكد من حفظ الرسالة (save() يتم تلقائياً في create() لكن نضيفه للتأكيد)
        new_message.save()
        print(f"✓ تم حفظ الرسالة في قاعدة البيانات: ID={new_message.id}, من {user.number} إلى {other_user.number}, المحتوى: {message_text[:50] if message_text else 'ميديا'}")
        
        # إذا كان فيديو، ننتظر معالجته
        if new_message.video:
            new_message.refresh_from_db()
        
        # التحقق من أن الرسالة موجودة فعلاً في قاعدة البيانات
        saved_message = Message.objects.get(id=new_message.id)
        print(f"✓ تم التحقق من الرسالة المحفوظة: ID={saved_message.id}, Chat={saved_message.chat.id}")
        
        return JsonResponse(
            {
                "id": str(saved_message.id),
                "sender": saved_message.sender.number,
                "content": saved_message.content or "",
                "image": saved_message.image.url if saved_message.image else None,
                "audio": saved_message.audio.url if saved_message.audio else None,
                "video": saved_message.video.url if saved_message.video else None,
                "timestamp": saved_message.timestamp.isoformat(),
            },
            status=201,
        )
    except Exception as e:
        print(f"❌ خطأ في حفظ الرسالة: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({"error": f"فشل في حفظ الرسالة: {str(e)}"}, status=500)


def serve_media_file(request, path):
    """خادم ملفات يدعم Range لتشغيل الصوت/الفيديو بدون إعادة التشغيل من البداية."""
    media_root = settings.MEDIA_ROOT
    full_path = os.path.join(media_root, path)

    if not os.path.exists(full_path) or not os.path.isfile(full_path):
        raise Http404("الملف غير موجود")

    file_size = os.path.getsize(full_path)
    content_type, encoding = mimetypes.guess_type(full_path)
    content_type = content_type or "application/octet-stream"

    range_header = request.headers.get("Range") or request.META.get("HTTP_RANGE")

    if not range_header:
        response = FileResponse(open(full_path, "rb"), content_type=content_type)
        response["Accept-Ranges"] = "bytes"
        response["Content-Length"] = str(file_size)
        if encoding:
            response["Content-Encoding"] = encoding
        return response

    range_match = re.match(r"bytes=(\d+)-(\d*)", range_header)
    if not range_match:
        response = FileResponse(open(full_path, "rb"), content_type=content_type)
        response["Accept-Ranges"] = "bytes"
        response["Content-Length"] = str(file_size)
        if encoding:
            response["Content-Encoding"] = encoding
        return response

    start = int(range_match.group(1))
    end_str = range_match.group(2)
    end = file_size - 1 if not end_str else min(int(end_str), file_size - 1)

    if start >= file_size or start > end:
        response = HttpResponse(status=416)
        response["Content-Range"] = f"bytes */{file_size}"
        return response

    length = end - start + 1

    def file_iterator(path, offset, length, chunk_size=8192):
        with open(path, "rb") as f:
            f.seek(offset)
            remaining = length
            while remaining > 0:
                read_length = min(chunk_size, remaining)
                data = f.read(read_length)
                if not data:
                    break
                remaining -= len(data)
                yield data

    response = StreamingHttpResponse(
        file_iterator(full_path, start, length),
        status=206,
        content_type=content_type
    )
    response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
    response["Accept-Ranges"] = "bytes"
    response["Content-Length"] = str(length)
    if encoding:
        response["Content-Encoding"] = encoding

    return response