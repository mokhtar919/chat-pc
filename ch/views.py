from django.http import JsonResponse
import json
from django.views.decorators.csrf import csrf_exempt
from .models import Message, Chat, User
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
import time
from django.views.decorators.csrf import csrf_exempt
import uuid
import random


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
    chats = Chat.objects.filter(users=user)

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

                # هنا هنرجع بالـ id (UUID string)
                return redirect('chat_detail', chat_id=chat.id)

        except User.DoesNotExist:
            messages.error(request, "User not found!")

    # تجهيز بيانات المحادثات
    chat_data = []
    for chat in chats:
        other_user = chat.users.exclude(id=user.id).first()  # الحصول على المستخدم الآخر في المحادثة
        chat_data.append({
            'id': chat.id,  # ده UUID string
            'other_user_number': other_user.number if other_user else "Unknown"
        })

    # إذا كان الطلب AJAX، نرجع JSON فقط لتحديث المحادثات
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'chats': chat_data})

    return render(request, 'pages/chat_list.html', {'chats': chat_data, 'user': user})



@csrf_exempt  # مؤقتًا للتأكد أن المشكلة ليست بسبب CSRF
def chat_detail(request, chat_id):
    # التحقق من تسجيل الدخول
    user_number = request.session.get('user_number')
    if not user_number:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'error': 'Unauthorized'}, status=401)
        return redirect('login')

    user = get_object_or_404(User, number=user_number)
    chat = get_object_or_404(Chat, id=chat_id, users=user)
    other_user = chat.users.exclude(id=user.id).first()

    # معالجة إرسال رسالة جديدة (POST request)
    if request.method == 'POST':
        # الحصول على محتوى الرسالة والملفات المرفقة
        message_text = request.POST.get('message', '').strip()
        image = request.FILES.get('image')
        audio = request.FILES.get('audio')
        video = request.FILES.get('video')

        # التحقق من أن الرسالة ليست فارغة
        if not message_text and not image and not audio and not video:
            return JsonResponse({'error': 'Empty message'}, status=400)

        # إنشاء الرسالة الجديدة
        new_message = Message.objects.create(
            chat=chat,
            sender=user,
            content=message_text,
            image=image,
            audio=audio,
            video=video
        )

        # إعداد بيانات JSON للرد
        response_data = {
            'id': new_message.id,
            'sender': user.number,
            'content': new_message.content,
            'image': new_message.image.url if new_message.image else None,
            'audio': new_message.audio.url if new_message.audio else None,
            'video': new_message.video.url if new_message.video else None,
            'timestamp': new_message.timestamp.isoformat()
        }

        return JsonResponse(response_data)

    # معالجة طلبات AJAX لجلب الرسائل الجديدة
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        last_id = request.GET.get('last_id', 0)
        
        # تطبيق Long Polling (انتظار حتى توجد رسائل جديدة)
        attempts = 0
        while attempts < 30:  # 30 محاولة كحد أقصى (30 ثانية)
            new_messages = chat.messages.filter(id__gt=last_id).order_by('timestamp')
            if new_messages.exists():
                break
            time.sleep(1)  # انتظر ثانية قبل إعادة المحاولة
            attempts += 1

        # تحضير بيانات الرسائل للرد
        messages_data = []
        for msg in new_messages:
            messages_data.append({
                'id': msg.id,
                'sender': msg.sender.number,
                'content': msg.content,
                'image': msg.image.url if msg.image else None,
                'audio': msg.audio.url if msg.audio else None,
                'video': msg.video.url if msg.video else None,
                'timestamp': msg.timestamp.isoformat()
            })

        return JsonResponse({'new_messages': messages_data})

    # عرض صفحة المحادثة العادية (GET request)
    messages_list = chat.message_set.all().order_by('timestamp')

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
        number = generate_random_number()
     # إنشاء أو الحصول على المستخدم
        user, created = User.objects.get_or_create(number=number)
        
        # إنشاء token إذا لم يكن موجوداً
        if not user.token:
            user.token = str(uuid.uuid4())
            user.save()
        
        # حفظ في الجلسة - تأكد من حفظ الـ token!
        request.session['user_number'] = user.number
        request.session['user_token'] = user.token  # هذا السطر مهم!
        
        messages.success(request, f"تم التسجيل بنجاح! رقمك: {user.number}")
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