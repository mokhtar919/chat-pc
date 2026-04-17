import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

import json
import base64
import uuid
import tempfile
import subprocess
from collections import defaultdict
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from ch.models import Chat, Message, User
from ch.utils.ffmpeg_utils import ffmpeg_available, build_ffmpeg_cmd

class ChunkedUploadManager:
    def __init__(self):
        self.upload_sessions = defaultdict(dict)
        self.temp_files = {}
    
    def handle_chunk(self, temp_id, chunk_index, total_chunks, chunk_data, file_type, file_name, file_size):
        """معالجة قطعة من الملف"""
        try:
            if temp_id not in self.upload_sessions:
                self.upload_sessions[temp_id] = {
                    'chunks': {},
                    'file_type': file_type,
                    'file_name': file_name,
                    'file_size': file_size,
                    'total_chunks': total_chunks,
                    'mime_type': None
                }
            
            session = self.upload_sessions[temp_id]
            
            # استخراج الـ base64 الصافي من القطعة الحالية
            chunk_base64 = chunk_data
            if ';base64,' in chunk_data:
                header, chunk_base64 = chunk_data.split(';base64,', 1)
                if session.get('mime_type') is None and header.startswith('data:'):
                    session['mime_type'] = header[5:]
            
            chunk_base64 = chunk_base64.strip()
            
            # ضمان صحة padding لكل قطعة
            padding_needed = (-len(chunk_base64)) % 4
            if padding_needed:
                chunk_base64 += '=' * padding_needed
            
            binary_chunk = base64.b64decode(chunk_base64)
            
            # حفظ القطعة بعد فك التشفير لضمان إعادة البناء بشكل صحيح
            session['chunks'][chunk_index] = binary_chunk
            
            print(f"✓ استلام قطعة {chunk_index + 1}/{total_chunks} للملف {temp_id}")
            
            received_chunks = len(session['chunks'])
            
            if received_chunks == total_chunks:
                print(f"✓ اكتمال جميع القطع ({total_chunks}) - بدء التجميع...")
                # التحقق من عدم وجود قطع مفقودة
                for i in range(total_chunks):
                    if i not in self.upload_sessions[temp_id]['chunks']:
                        print(f"❌ القطعة {i} مفقودة!")
                        return None
                
                return self.assemble_file(temp_id)
            
            return None
            
        except Exception as e:
            print(f"❌ خطأ في معالجة القطعة: {e}")
            self.cleanup_session(temp_id)
            raise
    
    def assemble_file(self, temp_id):
        """تجميع القطع - مصحح"""
        try:
            session = self.upload_sessions[temp_id]
            chunks = session['chunks']
            file_type = session['file_type']
            total_chunks = session['total_chunks']
            mime_type = session.get('mime_type')
            
            print(f"🔧 بدء تجميع {total_chunks} قطعة...")
            
            # ترتيب القطع حسب الفهرس
            sorted_chunks = sorted(chunks.items(), key=lambda x: x[0])
            
            # دمج جميع القطع بعد فك التشفير لضمان التسلسل الصحيح
            assembled_bytes = b''.join(chunk_data for _, chunk_data in sorted_chunks)
            
            if not mime_type:
                mime_type = self.get_mime_type(file_type)
            
            assembled_base64 = base64.b64encode(assembled_bytes).decode('ascii')
            final_data = f"data:{mime_type};base64,{assembled_base64}"
            
            print(f"✓ تم التجميع: {len(assembled_bytes)} bytes ({len(assembled_base64)} chars base64)")
            
            self.cleanup_session(temp_id)
            return final_data
            
        except Exception as e:
            print(f"❌ خطأ في التجميع: {e}")
            import traceback
            traceback.print_exc()
            self.cleanup_session(temp_id)
            raise
    
    def get_mime_type(self, file_type):
        mime_types = {
            'image': 'image/jpeg',
            'audio': 'audio/mpeg',
            'video': 'video/mp4'
        }
        return mime_types.get(file_type, 'application/octet-stream')
    
    def cleanup_session(self, temp_id):
        if temp_id in self.upload_sessions:
            del self.upload_sessions[temp_id]
        if temp_id in self.temp_files:
            try:
                os.unlink(self.temp_files[temp_id])
                del self.temp_files[temp_id]
            except:
                pass

class ChatConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.chunk_manager = ChunkedUploadManager()
    
    async def connect(self):
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.chat_group_name = f'chat_{self.chat_id}'
        
        query_string = self.scope['query_string'].decode()
        params = {}
        for param in query_string.split('&'):
            if '=' in param:
                key, value = param.split('=', 1)
                params[key] = value
        
        user_number = params.get('number')
        user_token = params.get('token')
        
        if not user_number or not user_token:
            await self.close()
            return
            
        user = await self.get_user(user_number, user_token)
        if not user:
            await self.close()
            return
        
        self.user = user
        
        chat = await self.get_chat(self.chat_id)
        if not chat:
            await self.close()
            return
            
        if not await self.is_participant(chat, user):
            await self.close()
            return
        
        await self.channel_layer.group_add(
            self.chat_group_name,
            self.channel_name
        )
        
        await self.accept()
        await self.send_chat_history()
    
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.chat_group_name,
            self.channel_name
        )
        
    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'message':
                await self.handle_message(data)
            elif message_type == 'image_upload':
                await self.handle_image_upload(data)
            elif message_type == 'audio_upload':
                await self.handle_audio_upload(data)
            elif message_type == 'video_upload':
                await self.handle_video_upload(data)
            elif message_type == 'file_chunk':
                await self.handle_file_chunk(data)
            elif message_type == 'ping':
                await self.send(text_data=json.dumps({'type': 'pong'}))
                
        except Exception as e:
            print(f"❌ خطأ: {e}")
            await self.send_error_message("خطأ في معالجة الرسالة")

    async def handle_file_chunk(self, data):
        try:
            temp_id = data.get('temp_id')
            chunk_index = data.get('chunk_index')
            total_chunks = data.get('total_chunks')
            chunk_data = data.get('chunk_data')
            file_type = data.get('file_type')
            file_name = data.get('file_name')
            file_size = data.get('file_size')
            
            if not all([temp_id, chunk_index is not None, total_chunks, chunk_data, file_type]):
                await self.send_error_message("بيانات القطعة غير مكتملة")
                return
            
            complete_file_data = await database_sync_to_async(
                self.chunk_manager.handle_chunk
            )(temp_id, chunk_index, total_chunks, chunk_data, file_type, file_name, file_size)
            
            if complete_file_data:
                print(f"✓ الملف مكتمل - بدء الحفظ...")
                
                if file_type == 'video':
                    message = await self.save_video_message(complete_file_data)
                    media_url = message.video.url if message.video else None
                elif file_type == 'image':
                    message = await self.save_image_message(complete_file_data)
                    media_url = message.image.url if message.image else None
                elif file_type == 'audio':
                    message = await self.save_audio_message(complete_file_data)
                    media_url = message.audio.url if message.audio else None
                
                message_data = {
                    'id': str(message.id),
                    'sender': self.user.number,
                    'timestamp': message.timestamp.isoformat(),
                    'temp_id': temp_id
                }
                message_data[file_type] = media_url
                
                from asgiref.sync import async_to_sync
                async_to_sync(self.channel_layer.group_send)(
                    self.chat_group_name,
                    {'type': 'chat_message', 'message': message_data}
                )
                
                await self.send_notifications_to_other_users(message)
                
            else:
                # تأكيد استلام القطعة
                progress = round(((chunk_index + 1) / total_chunks) * 100)
                await self.send(text_data=json.dumps({
                    'type': 'chunk_received',
                    'temp_id': temp_id,
                    'chunk_index': chunk_index,
                    'progress': progress
                }))
                
        except Exception as e:
            print(f"❌ خطأ: {e}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'فشل في معالجة الملف: {str(e)}',
                'temp_id': data.get('temp_id')
            }))

    async def send_error_message(self, error_text):
        await self.send(text_data=json.dumps({'type': 'error', 'message': error_text}))

    async def handle_message(self, data):
        try:
            content = data.get('content', '').strip()
            if not content:
                return
                
            message = await self.save_message(content)
            
            from asgiref.sync import async_to_sync
            async_to_sync(self.channel_layer.group_send)(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': {
                        'id': str(message.id),
                        'content': message.content,
                        'sender': self.user.number,
                        'timestamp': message.timestamp.isoformat(),
                        'temp_id': data.get('temp_id')
                    }
                }
            )
            
            print(f"📢 Message sent to group {self.chat_group_name}")
            await self.send_notifications_to_other_users(message)
            
        except Exception as e:
            print(f"❌ خطأ: {e}")
    
    async def handle_image_upload(self, data):
        try:
            message = await self.save_image_message(data['image'])
            
            from asgiref.sync import async_to_sync
            async_to_sync(self.channel_layer.group_send)(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': {
                        'id': str(message.id),
                        'sender': self.user.number,
                        'image': message.image.url if message.image else None,
                        'timestamp': message.timestamp.isoformat(),
                        'temp_id': data.get('temp_id')
                    }
                }
            )
            print(f"📢 Image sent to group {self.chat_group_name}")
            await self.send_notifications_to_other_users(message)
        except Exception as e:
            print(f"❌ خطأ: {e}")
    
    async def handle_audio_upload(self, data):
        try:
            message = await self.save_audio_message(data['audio'])
            
            from asgiref.sync import async_to_sync
            async_to_sync(self.channel_layer.group_send)(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': {
                        'id': str(message.id),
                        'sender': self.user.number,
                        'audio': message.audio.url if message.audio else None,
                        'timestamp': message.timestamp.isoformat(),
                        'temp_id': data.get('temp_id')
                    }
                }
            )
            print(f"📢 Audio sent to group {self.chat_group_name}")
            await self.send_notifications_to_other_users(message)
        except Exception as e:
            print(f"❌ خطأ: {e}")
    
    async def handle_video_upload(self, data):
        try:
            message = await self.save_video_message(data['video'])
            
            from asgiref.sync import async_to_sync
            async_to_sync(self.channel_layer.group_send)(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': {
                        'id': str(message.id),
                        'sender': self.user.number,
                        'video': message.video.url if message.video else None,
                        'timestamp': message.timestamp.isoformat(),
                        'temp_id': data.get('temp_id')
                    }
                }
            )
            print(f"📢 Video sent to group {self.chat_group_name}")
            await self.send_notifications_to_other_users(message)
        except Exception as e:
            print(f"❌ خطأ: {e}")
    
    async def send_chat_history(self):
        try:
            messages = await self.get_chat_messages()
            messages_data = []
            for msg in messages:
                message_data = await self.prepare_message_data(msg)
                messages_data.append(message_data)
            
            await self.send(text_data=json.dumps({
                'type': 'history',
                'messages': messages_data
            }))
        except Exception as e:
            print(f"❌ خطأ: {e}")
    
    @database_sync_to_async
    def prepare_message_data(self, msg):
        return {
            'id': str(msg.id),
            'content': msg.content or '',
            'sender': msg.sender.number,
            'image': msg.image.url if msg.image else None,
            'audio': msg.audio.url if msg.audio else None,
            'video': msg.video.url if msg.video else None,
            'timestamp': msg.timestamp.isoformat()
        }
    
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'chat_message',
            'message': event['message']
        }))
    
    @database_sync_to_async
    def get_user(self, number, token):
        try:
            return User.objects.get(number=number, token=token)
        except:
            return None
            
    @database_sync_to_async
    def get_chat(self, chat_id):
        try:
            return Chat.objects.get(id=chat_id)
        except:
            return None
            
    @database_sync_to_async
    def is_participant(self, chat, user):
        return chat.users.filter(id=user.id).exists()
            
    @database_sync_to_async
    def get_chat_messages(self):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            messages = list(
                Message.objects
                .filter(chat=chat)
                .order_by('-timestamp')[:200]
            )
            messages.reverse()
            return messages
        except:
            return []
            
    @database_sync_to_async
    def save_message(self, content):
        chat = Chat.objects.get(id=self.chat_id)
        message = Message.objects.create(chat=chat, sender=self.user, content=content)
        message.save()  # التأكد من الحفظ
        print(f"✓ WebSocket: تم حفظ الرسالة في قاعدة البيانات: ID={message.id}, Chat={chat.id}, من {self.user.number}")
        return message
        
    @database_sync_to_async
    def save_image_message(self, image_data):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' in image_data:
                format_part, imgstr = image_data.split(';base64,', 1)
            else:
                format_part = 'data:image/jpeg'
                imgstr = image_data
            
            ext = format_part.split('/')[-1].split(';')[0] if '/' in format_part else 'jpg'
            
            missing_padding = len(imgstr) % 4
            if missing_padding:
                imgstr += '=' * (4 - missing_padding)
            
            decoded_data = base64.b64decode(imgstr)
            data = ContentFile(decoded_data, name=f'{uuid.uuid4()}.{ext}')
            return Message.objects.create(chat=chat, sender=self.user, image=data)
        except Exception as e:
            print(f"❌ Error saving image: {e}")
            return None
        
    @database_sync_to_async
    def save_audio_message(self, audio_data):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' in audio_data:
                format_part, audstr = audio_data.split(';base64,', 1)
            else:
                format_part = 'data:audio/mpeg'
                audstr = audio_data
            
            ext = format_part.split('/')[-1].split(';')[0] if '/' in format_part else 'mp3'
            
            missing_padding = len(audstr) % 4
            if missing_padding:
                audstr += '=' * (4 - missing_padding)
            
            decoded_data = base64.b64decode(audstr)
            data = ContentFile(decoded_data, name=f'{uuid.uuid4()}.{ext}')
            return Message.objects.create(chat=chat, sender=self.user, audio=data)
        except Exception as e:
            print(f"❌ Error saving audio: {e}")
            return None
        
    @database_sync_to_async
    def save_video_message(self, video_data):
        """حفظ الفيديو مع إصلاح moov atom - مبسط وفعال"""
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' in video_data:
                format_part, vidstr = video_data.split(';base64,', 1)
            else:
                vidstr = video_data
            
            ext = 'mp4'
            
            missing_padding = len(vidstr) % 4
            if missing_padding:
                vidstr += '=' * (4 - missing_padding)
            
            decoded_data = base64.b64decode(vidstr)
            print(f"✓ فك تشفير الفيديو: {len(decoded_data)} bytes")
            
            if ffmpeg_available():
                try:
                    decoded_data = self.fix_video_with_ffmpeg(decoded_data)
                    print(f"✓ تم إصلاح moov atom بنجاح")
                except Exception as e:
                    print(f"⚠️ تحذير: فشل إصلاح moov: {e}")
            
            return decoded_data
        except Exception as e:
            print(f"❌ خطأ في حفظ الفيديو: {e}")
            import traceback
            traceback.print_exc()
            return None


    async def send_notifications_to_other_users(self, message):
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            
            chat = await self.get_chat_async(self.chat_id)
            if not chat:
                return
            
            channel_layer = get_channel_layer()
            
            for user in chat.users.all():
                if user.id != self.user.id:
                    user_group = f'notifications_{user.number}'
                    async_to_sync(channel_layer.group_send)(
                        user_group,
                        {
                            'type': 'new_message_notification',
                            'chat_id': str(chat.id),
                            'sender_number': self.user.number,
                            'sender_name': self.user.name,
                            'content': message.content or '',
                            'timestamp': message.timestamp.isoformat() if message.timestamp else None,
                        }
                    )
        except Exception as e:
            print(f"Error sending notifications: {e}")
    
    async def get_chat_async(self, chat_id):
        return await self.get_chat(chat_id)


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        query_string = self.scope['query_string'].decode()
        params = {}
        for param in query_string.split('&'):
            if '=' in param:
                key, value = param.split('=', 1)
                params[key] = value
        
        user_number = params.get('number')
        user_token = params.get('token')
        
        if not user_number or not user_token:
            await self.close()
            return
        
        user = await self.get_user(user_number, user_token)
        if not user:
            await self.close()
            return
        
        self.user = user
        self.user_group_name = f'notifications_{user_number}'
        
        await self.channel_layer.group_add(
            self.user_group_name,
            self.channel_name
        )
        
        print(f"   ✅ Added to group: {self.user_group_name}")
        
        await self.accept()
        
        await self.send(text_data=json.dumps({
            'type': 'notification_connected',
            'message': 'تم الاتصال بإشعاراتها'
        }))
    
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.user_group_name,
            self.channel_name
        )
    
    @database_sync_to_async
    def get_user(self, number, token):
        try:
            return User.objects.get(number=number, token=token)
        except:
            return None
    
    async def new_message_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'chat_id': event.get('chat_id'),
            'sender_number': event.get('sender_number'),
            'sender_name': event.get('sender_name'),
            'content': event.get('content', ''),
            'timestamp': event.get('timestamp'),
        }))
    
    async def user_online_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'user_online',
            'user_number': event.get('user_number'),
            'user_name': event.get('user_name'),
        }))