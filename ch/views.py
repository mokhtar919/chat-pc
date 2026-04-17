import mimetypes
import os
import re
from django.conf import settings
from django.http import FileResponse, StreamingHttpResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from django.utils import timezone
import logging

from .models import User, Chat, Message, MediaStorage
from .authentication import TokenAuthentication
from .serializers import UserSerializer, ChatSerializer, MessageSerializer

logger = logging.getLogger(__name__)

def serve_media_file(request, media_id):
    """خادم ملفات يقرأ من جدول قاعدة البيانات ويدعم الـ Range لتسريع الفيديوهات والصوتيات."""
    media = get_object_or_404(MediaStorage, id=media_id)
    
    file_size = len(media.data)
    content_type = media.content_type
    
    range_header = request.headers.get("Range") or request.META.get("HTTP_RANGE")
    
    if not range_header:
        response = HttpResponse(media.data, content_type=content_type)
        response["Accept-Ranges"] = "bytes"
        response["Content-Length"] = str(file_size)
        return response

    range_match = re.match(r"bytes=(\d+)-(\d*)", range_header)
    if not range_match:
        response = HttpResponse(media.data, content_type=content_type)
        response["Accept-Ranges"] = "bytes"
        response["Content-Length"] = str(file_size)
        return response

    start = int(range_match.group(1))
    end_str = range_match.group(2)
    end = file_size - 1 if not end_str else min(int(end_str), file_size - 1)

    if start >= file_size or start > end:
        response = HttpResponse(status=416)
        response["Content-Range"] = f"bytes */{file_size}"
        return response

    length = end - start + 1
    
    chunk = media.data[start:end+1]
    
    response = HttpResponse(chunk, status=206, content_type=content_type)
    response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
    response["Accept-Ranges"] = "bytes"
    response["Content-Length"] = str(length)
    
    return response


# --- DRF API VIEWS ---

def save_media_to_db(file_obj):
    """تحويل أي ملف مدخل (من request) إلى قيد ثنائي مسجل بقاعدة البيانات."""
    if not file_obj: 
        return None
    content_type = file_obj.content_type
    if not content_type:
        content_type = mimetypes.guess_type(file_obj.name)[0] or "application/octet-stream"
    
    return MediaStorage.objects.create(
        file_name=file_obj.name,
        content_type=content_type,
        data=file_obj.read()
    )


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    name = request.data.get('name')
    password = request.data.get('password')
    
    if not name or not password:
        return Response({'success': False, 'message': 'الاسم وكلمة المرور مطلوبان'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        number = User.generate_unique_number()
        user = User.objects.create(number=number, name=name, password=password)
        user.generate_session_token()
        
        return Response({
            'success': True,
            'message': 'تم التسجيل بنجاح',
            'user': UserSerializer(user, context={'request': request}).data
        }, status=status.HTTP_201_CREATED)
    except Exception as e:
        logger.error(f"Register error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    number = request.data.get('number')
    password = request.data.get('password')
    
    if not number or not password:
        return Response({'success': False, 'message': 'الرقم وكلمة المرور مطلوبان'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        user = User.objects.get(number=number)
        if user.password == password:
            user.generate_session_token()
            return Response({
                'success': True,
                'message': 'تم تسجيل الدخول بنجاح',
                'user': UserSerializer(user, context={'request': request}).data
            }, status=status.HTTP_200_OK)
        return Response({'success': False, 'message': 'كلمة المرور غير صحيحة'}, status=status.HTTP_401_UNAUTHORIZED)
    except User.DoesNotExist:
        return Response({'success': False, 'message': 'المستخدم غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def chat_list(request):
    try:
        user = request.user
        chats = Chat.objects.filter(users=user).prefetch_related('users', 'message_set').order_by('-created_at')
        
        valid_chats = [chat for chat in chats if chat.users.exclude(id=user.id).exclude(number='000000').exists()]
        serializer = ChatSerializer(valid_chats, many=True, context={'request': request})
        
        return Response({
            'success': True,
            'chats': serializer.data
        }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Chat list error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def chat_messages(request, chat_id):
    try:
        user = request.user
        try:
            chat = Chat.objects.prefetch_related('users').get(id=chat_id)
            if not chat.users.filter(id=user.id).exists():
                return Response({'success': False, 'message': 'غير مصرح'}, status=status.HTTP_403_FORBIDDEN)
        except Chat.DoesNotExist:
            return Response({'success': False, 'message': 'المحادثة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
        
        limit = int(request.GET.get('limit', 100))
        offset = int(request.GET.get('offset', 0))
        
        all_messages = chat.message_set.all().order_by('timestamp')
        total_count = all_messages.count()
        messages = list(all_messages[offset:offset + limit])
        
        unseen_messages = [msg for msg in messages if msg.sender_id != user.id and not msg.seen]
        if unseen_messages:
            now = timezone.now()
            for msg in unseen_messages:
                msg.seen = True
                msg.seen_at = now
            Message.objects.bulk_update(unseen_messages, ['seen', 'seen_at'])
        
        serializer = MessageSerializer(messages, many=True, context={'request': request})
        return Response({
            'success': True,
            'messages': serializer.data,
            'total': total_count,
            'limit': limit,
            'offset': offset
        }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Chat messages error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def send_message(request, chat_id):
    try:
        user = request.user
        try:
            chat = Chat.objects.get(id=chat_id)
            if not chat.users.filter(id=user.id).exists():
                return Response({'success': False, 'message': 'غير مصرح'}, status=status.HTTP_403_FORBIDDEN)
        except Chat.DoesNotExist:
            return Response({'success': False, 'message': 'المحادثة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

        content = request.data.get('content', '')
        
        # حفظ الميديا في قاعدة البيانات بمجرد استقباله
        img_db = save_media_to_db(request.FILES.get('image'))
        aud_db = save_media_to_db(request.FILES.get('audio'))
        vid_db = save_media_to_db(request.FILES.get('video'))

        message = Message.objects.create(
            chat=chat, 
            sender=user, 
            content=content, 
            image_media=img_db, 
            audio_media=aud_db, 
            video_media=vid_db
        )
        
        serializer = MessageSerializer(message, context={'request': request})
        msg_data = serializer.data

        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                f'chat_{chat_id}',
                {
                    'type': 'chat_message',
                    'message': {
                        'id': msg_data['id'],
                        'content': msg_data['content'],
                        'sender': msg_data['sender_number'],
                        'image': msg_data.get('image'),
                        'audio': msg_data.get('audio'),
                        'video': msg_data.get('video'),
                        'timestamp': msg_data['timestamp'],
                    }
                }
            )
        except Exception as e:
            logger.error(f"WebSocket broadcast error: {str(e)}")

        return Response({
            'success': True,
            'message': msg_data
        }, status=status.HTTP_201_CREATED)
    except Exception as e:
        logger.error(f"Send message error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def create_or_get_chat(request, user_number):
    try:
        current_user = request.user
        try:
            other_user = User.objects.get(number=user_number)
        except User.DoesNotExist:
            return Response({'success': False, 'message': 'المستخدم غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        
        if current_user.id == other_user.id:
            return Response({'success': False, 'message': 'لا يمكنك إنشاء محادثة مع نفسك'}, status=status.HTTP_400_BAD_REQUEST)
        
        chat = Chat.objects.filter(users=current_user).filter(users=other_user).first()
        if not chat:
            chat = Chat.objects.create()
            chat.users.add(current_user, other_user)
        
        return Response({
            'success': True,
            'message': 'تم إنشاء المحادثة بنجاح',
            'chat': ChatSerializer(chat, context={'request': request}).data
        }, status=status.HTTP_201_CREATED)
    except Exception as e:
        logger.error(f"Create chat error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def search_users(request):
    try:
        query = request.GET.get('q', '').strip()
        if not query:
            return Response({'success': False, 'message': 'يرجى إدخال كلمة البحث'}, status=status.HTTP_400_BAD_REQUEST)
        
        users = User.objects.filter(number__icontains=query).exclude(id=request.user.id)[:10]
        serializer = UserSerializer(users, many=True, context={'request': request})
        return Response({
            'success': True,
            'users': serializer.data
        }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Search users error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET', 'PUT'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def profile(request):
    try:
        user = request.user
        if request.method == 'GET':
            return Response({'success': True, 'profile': UserSerializer(user, context={'request': request}).data}, status=status.HTTP_200_OK)

        elif request.method == 'PUT':
            data = request.data
            if 'name' in data: user.name = data['name']
            if 'bio' in data: user.bio = data['bio']
            if 'show_name' in data: user.show_name = str(data['show_name']).lower() in ['true', '1']
            if 'show_avatar' in data: user.show_avatar = str(data['show_avatar']).lower() in ['true', '1']
            
            if 'avatar' in request.FILES: 
                user.avatar_media = save_media_to_db(request.FILES['avatar'])
            
            user.save()
            
            return Response({
                'success': True,
                'message': 'تم تحديث الملف الشخصي',
                'profile': UserSerializer(user, context={'request': request}).data
            }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Profile error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def update_status(request):
    try:
        user = request.user
        status_value = request.data.get('status', 'offline')
        user.status = status_value
        user.is_online = status_value != 'offline'
        user.save()
        return Response({'success': True, 'message': 'تم تحديث الحالة'}, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Update status error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def user_profile(request, user_number):
    try:
        user = User.objects.get(number=user_number)
        profile_data = UserSerializer(user, context={'request': request}).data
        
        # Override fields for privacy
        if not user.show_name: profile_data['name'] = None
        if not user.show_avatar: profile_data['avatar'] = None
        
        return Response({'success': True, 'profile': profile_data}, status=status.HTTP_200_OK)
    except User.DoesNotExist:
        return Response({'success': False, 'message': 'المستخدم غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"User profile error: {str(e)}")
        return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)