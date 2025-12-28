from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes, authentication_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth.hashers import make_password, check_password
from django.db.models import Q
from .models import User, Chat, Message
from .serializers import (
    UserSerializer, RegisterSerializer, LoginSerializer,
    ChatSerializer, MessageSerializer, SendMessageSerializer
)
from .authentication import TokenAuthentication
from rest_framework.authentication import SessionAuthentication


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    """
    تسجيل مستخدم جديد
    POST /api/register/
    Body: {"name": "...", "password": "..."}
    """
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        name = serializer.validated_data['name']
        password = serializer.validated_data['password']
        
        # توليد رقم فريد
        number = User.generate_unique_number()
        
        # إنشاء المستخدم
        user = User.objects.create(
            number=number,
            name=name,
            password=make_password(password)
        )
        
        # توليد التوكن
        token = user.generate_session_token()
        
        return Response({
            'success': True,
            'message': 'تم التسجيل بنجاح',
            'user': {
                'id': user.id,
                'number': user.number,
                'name': user.name,
                'token': token
            }
        }, status=status.HTTP_201_CREATED)
    
    return Response({
        'success': False,
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    """
    تسجيل الدخول
    POST /api/login/
    Body: {"number": "...", "password": "..."}
    """
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        number = serializer.validated_data['number']
        password = serializer.validated_data['password']
        
        try:
            user = User.objects.get(number=number)
            if check_password(password, user.password):
                # توليد توكن جديد
                token = user.generate_session_token()
                
                return Response({
                    'success': True,
                    'message': 'تم تسجيل الدخول بنجاح',
                    'user': {
                        'id': user.id,
                        'number': user.number,
                        'name': user.name,
                        'token': token
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'message': 'كلمة المرور غير صحيحة'
                }, status=status.HTTP_401_UNAUTHORIZED)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'المستخدم غير موجود'
            }, status=status.HTTP_404_NOT_FOUND)
    
    return Response({
        'success': False,
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def chat_list(request):
    """
    قائمة المحادثات للمستخدم الحالي
    GET /api/chats/
    Headers: Authorization: Token <token>
    """
    user = request.user
    
    # التحقق من أن المستخدم هو من نوع ChatUser (تجنب تعارض الـ Django Admin user)
    if not hasattr(user, 'number'):
        return Response({
            'success': False,
            'message': 'يجب استخدام Token Authentication أو تسجيل الدخول كمستخدم API'
        }, status=status.HTTP_401_UNAUTHORIZED)
        
    chats = Chat.objects.filter(users=user).order_by('-created_at')
    serializer = ChatSerializer(chats, many=True, context={'request_user': user})
    
    return Response({
        'success': True,
        'chats': serializer.data
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def chat_messages(request, chat_id):
    """
    قائمة الرسائل في محادثة معينة
    GET /api/chats/<chat_id>/messages/
    Headers: Authorization: Token <token>
    """
    user = request.user
    
    if not hasattr(user, 'number'):
        return Response({
            'success': False,
            'message': 'يجب تسجيل الدخول كمستخدم API'
        }, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        chat = Chat.objects.get(id=chat_id, users=user)
        messages = chat.messages.all().order_by('timestamp')
        serializer = MessageSerializer(messages, many=True)
        
        return Response({
            'success': True,
            'messages': serializer.data
        }, status=status.HTTP_200_OK)
    except Chat.DoesNotExist:
        return Response({
            'success': False,
            'message': 'المحادثة غير موجودة'
        }, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def send_message(request, chat_id):
    """
    إرسال رسالة في محادثة
    POST /api/chats/<chat_id>/messages/
    Headers: Authorization: Token <token>
    Body: {"content": "...", "image": file, "audio": file, "video": file}
    """
    user = request.user
    
    if not hasattr(user, 'number'):
        return Response({
            'success': False,
            'message': 'يجب تسجيل الدخول كمستخدم API'
        }, status=status.HTTP_401_UNAUTHORIZED)
        
    try:
        chat = Chat.objects.get(id=chat_id, users=user)
    except Chat.DoesNotExist:
        return Response({
            'success': False,
            'message': 'المحادثة غير موجودة'
        }, status=status.HTTP_404_NOT_FOUND)
    
    serializer = SendMessageSerializer(data=request.data)
    if serializer.is_valid():
        # إنشاء الرسالة
        message = Message.objects.create(
            chat=chat,
            sender=user,
            content=serializer.validated_data.get('content', ''),
            image=serializer.validated_data.get('image'),
            audio=serializer.validated_data.get('audio'),
            video=serializer.validated_data.get('video')
        )
        
        response_serializer = MessageSerializer(message)
        return Response({
            'success': True,
            'message': 'تم إرسال الرسالة بنجاح',
            'data': response_serializer.data
        }, status=status.HTTP_201_CREATED)
    
    return Response({
        'success': False,
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def create_or_get_chat(request, user_number):
    """
    إنشاء محادثة جديدة أو الحصول على محادثة موجودة
    POST /api/chats/create/<user_number>/
    Headers: Authorization: Token <token>
    """
    current_user = request.user
    
    try:
        other_user = User.objects.get(number=user_number)
    except User.DoesNotExist:
        return Response({
            'success': False,
            'message': 'المستخدم غير موجود'
        }, status=status.HTTP_404_NOT_FOUND)
    
    if current_user.id == other_user.id:
        return Response({
            'success': False,
            'message': 'لا يمكنك إنشاء محادثة مع نفسك'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # البحث عن محادثة موجودة
    chat = Chat.objects.filter(users=current_user).filter(users=other_user).first()
    
    if not chat:
        # إنشاء محادثة جديدة
        chat = Chat.objects.create()
        chat.users.add(current_user, other_user)
        chat.save()
    
    serializer = ChatSerializer(chat, context={'request_user': current_user})
    return Response({
        'success': True,
        'message': 'تم إنشاء المحادثة بنجاح' if not chat else 'المحادثة موجودة بالفعل',
        'chat': serializer.data
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def search_users(request):
    """
    البحث عن مستخدمين
    GET /api/users/search/?q=<query>
    Headers: Authorization: Token <token>
    """
    user = request.user
    if not hasattr(user, 'number'):
        return Response({'success': False, 'message': 'Authentication Error'}, status=401)
        
    query = request.GET.get('q', '').strip()
    
    if not query:
        return Response({
            'success': False,
            'message': 'يرجى إدخال كلمة البحث'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # البحث بالرقم أو الاسم
    users = User.objects.filter(
        Q(number__icontains=query) | Q(name__icontains=query)
    ).exclude(id=request.user.id)[:10]  # أول 10 نتائج
    
    serializer = UserSerializer(users, many=True)
    return Response({
        'success': True,
        'users': serializer.data
    }, status=status.HTTP_200_OK)
