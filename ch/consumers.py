import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

import json
import base64
import uuid
import tempfile
from collections import defaultdict
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from ch.models import Chat, Message, User

class ChunkedUploadManager:
    def __init__(self):
        self.upload_sessions = defaultdict(dict)
        self.temp_files = {}
    
    def handle_chunk(self, temp_id, chunk_index, total_chunks, chunk_data, file_type, file_name, file_size):
        """معالجة قطعة من الملف"""
        try:
            # إنشاء جلسة إذا لم تكن موجودة
            if temp_id not in self.upload_sessions:
                self.upload_sessions[temp_id] = {
                    'chunks': {},
                    'file_type': file_type,
                    'file_name': file_name,
                    'file_size': file_size,
                    'total_chunks': total_chunks
                }
            
            # حفظ القطعة
            self.upload_sessions[temp_id]['chunks'][chunk_index] = chunk_data
            
            print(f"تم استلام القطعة {chunk_index + 1}/{total_chunks} للملف {temp_id}")
            
            # التحقق من اكتمال جميع القطع
            if len(self.upload_sessions[temp_id]['chunks']) == total_chunks:
                print(f"تم استلام جميع القطع للملف {temp_id}")
                return self.assemble_file(temp_id)
            
            return None
            
        except Exception as e:
            print(f"خطأ في معالجة القطعة: {e}")
            self.cleanup_session(temp_id)
            raise
    
    def assemble_file(self, temp_id):
        """تجميع القطع لتكوين الملف الكامل"""
        try:
            session = self.upload_sessions[temp_id]
            chunks = session['chunks']
            file_type = session['file_type']
            
            print(f"بدء تجميع الملف {temp_id} من {len(chunks)} قطعة")
            
            # ترتيب القطع وتجميعها
            assembled_data = ""
            for i in range(session['total_chunks']):
                if i in chunks:
                    chunk_data = chunks[i]
                    # إزالة header من كل قطعة إلا الأولى
                    if i == 0:
                        # القطعة الأولى تحتفظ بالـ header
                        if ';base64,' in chunk_data:
                            assembled_data += chunk_data.split(';base64,', 1)[1]
                        else:
                            assembled_data += chunk_data
                    else:
                        # باقي القطع بدون header
                        assembled_data += chunk_data
            
            # إنشاء البيانات النهائية مع الـ header الصحيح
            final_data = f"data:{self.get_mime_type(file_type)};base64,{assembled_data}"
            
            print(f"تم تجميع الملف {temp_id} بنجاح، الحجم النهائي: {len(final_data)}")
            
            # تنظيف الجلسة
            self.cleanup_session(temp_id)
            
            return final_data
            
        except Exception as e:
            print(f"خطأ في تجميع الملف: {e}")
            self.cleanup_session(temp_id)
            raise
    
    def get_mime_type(self, file_type):
        """الحصول على MIME type"""
        mime_types = {
            'image': 'image/jpeg',
            'audio': 'audio/mpeg',
            'video': 'video/mp4'
        }
        return mime_types.get(file_type, 'application/octet-stream')
    
    def cleanup_session(self, temp_id):
        """تنظيف بيانات الجلسة"""
        if temp_id in self.upload_sessions:
            print(f"تنظيف جلسة الرفع {temp_id}")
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
        
        # استخراج رقم المستخدم و token من query string
        query_string = self.scope['query_string'].decode()
        params = {}
        for param in query_string.split('&'):
            if '=' in param:
                key, value = param.split('=', 1)
                params[key] = value
        
        user_number = params.get('number')
        user_token = params.get('token')
        
        print(f"Connection attempt: number={user_number}, token={user_token}, chat_id={self.chat_id}")
        
        if not user_number or not user_token:
            print("Missing number or token")
            await self.close()
            return
            
        # التحقق من صحة المستخدم
        user = await self.get_user(user_number, user_token)
        if not user:
            print("Invalid user credentials")
            await self.close()
            return
            
        self.user = user
        
        # التحقق من وجود المحادثة
        chat = await self.get_chat(self.chat_id)
        if not chat:
            print("Chat does not exist")
            await self.close()
            return
            
        # التحقق من أن المستخدم مشارك في المحادثة
        if not await self.is_participant(chat, user):
            print("User is not a participant in this chat")
            await self.close()
            return
        
        # الانضمام إلى مجموعة المحادثة
        await self.channel_layer.group_add(
            self.chat_group_name,
            self.channel_name
        )
        
        await self.accept()
        print("WebSocket connection accepted")
        await self.send_chat_history()
        
    async def disconnect(self, close_code):
        # مغادرة مجموعة المحادثة
        await self.channel_layer.group_discard(
            self.chat_group_name,
            self.channel_name
        )
        print(f"WebSocket disconnected with code: {close_code}")
        
    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            print(f"Received message type: {message_type}")
            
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
            elif message_type == 'call_offer':
                await self.handle_call_offer(data)
            elif message_type == 'call_answer':
                await self.handle_call_answer(data)
            elif message_type == 'ice_candidate':
                await self.handle_ice_candidate(data)
            elif message_type == 'end_call':
                await self.handle_end_call(data)
            elif message_type == 'call_rejected':
                await self.handle_call_rejection(data)
            elif message_type == 'ping':
                await self.handle_ping(data)
            else:
                print(f"Unknown message type: {message_type}")
                
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            await self.send_error_message("خطأ في تنسيق البيانات")
        except Exception as e:
            print(f"Error processing message: {e}")
            await self.send_error_message("خطأ في معالجة الرسالة")

    async def handle_file_chunk(self, data):
        """معالجة قطع الملفات"""
        try:
            temp_id = data.get('temp_id')
            chunk_index = data.get('chunk_index')
            total_chunks = data.get('total_chunks')
            chunk_data = data.get('chunk_data')
            file_type = data.get('file_type')
            file_name = data.get('file_name')
            file_size = data.get('file_size')
            
            print(f"معالجة القطعة {chunk_index} من {total_chunks} للملف {temp_id}")
            
            # معالجة القطعة
            complete_file_data = await database_sync_to_async(
                self.chunk_manager.handle_chunk
            )(temp_id, chunk_index, total_chunks, chunk_data, file_type, file_name, file_size)
            
            # إذا تم تجميع الملف بالكامل، حفظه
            if complete_file_data:
                print(f"الملف مكتمل، بدء الحفظ في قاعدة البيانات")
                
                if file_type == 'image':
                    message = await self.save_image_message(complete_file_data)
                    media_url = message.image.url if message.image else None
                elif file_type == 'audio':
                    message = await self.save_audio_message(complete_file_data)
                    media_url = message.audio.url if message.audio else None
                elif file_type == 'video':
                    message = await self.save_video_message(complete_file_data)
                    media_url = message.video.url if message.video else None
                
                # إرسال الرسالة المكتملة
                message_data = {
                    'id': str(message.id),
                    'sender': self.user.number,
                    'timestamp': message.timestamp.isoformat(),
                    'temp_id': temp_id
                }
                message_data[file_type] = media_url
                
                await self.channel_layer.group_send(
                    self.chat_group_name,
                    {
                        'type': 'chat_message',
                        'message': message_data
                    }
                )
                
                print(f"تم إرسال الملف المكتمل {temp_id}")
                
            else:
                # إرسال تأكيد استلام القطعة
                progress = round(((chunk_index + 1) / total_chunks) * 100)
                await self.send(text_data=json.dumps({
                    'type': 'chunk_received',
                    'temp_id': temp_id,
                    'chunk_index': chunk_index,
                    'progress': progress
                }))
                print(f"تم إرسال تأكيد القطعة {chunk_index}, التقدم: {progress}%")
                
        except Exception as e:
            print(f"Error in handle_file_chunk: {e}")
            await self.send_error_message("فشل في معالجة قطعة الملف")

    async def send_error_message(self, error_text):
        """إرسال رسالة خطأ للعميل"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': error_text
            }))
        except Exception as e:
            print(f"Failed to send error message: {e}")

    async def handle_ping(self, data):
        """معالجة ping وإرسال pong"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'pong'
            }))
        except Exception as e:
            print(f"Failed to send pong: {e}")
                
    async def handle_message(self, data):
        try:
            content = data.get('content', '').strip()
            if not content:
                await self.send_error_message("محتوى الرسالة فارغ")
                return
                
            # حفظ الرسالة
            message = await self.save_message(content)
            
            # إرسال للجميع (بما فيهم المرسل للتأكيد)
            message_data = {
                'id': str(message.id),
                'content': message.content,
                'sender': self.user.number,
                'timestamp': message.timestamp.isoformat(),
                'temp_id': data.get('temp_id')
            }
            
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'chat_message',
                    'message': message_data
                }
            )
            
            print(f"Message sent successfully: {message_data}")
            
        except Exception as e:
            print(f"Error in handle_message: {e}")
            await self.send_error_message("فشل في إرسال الرسالة")
        
    async def handle_image_upload(self, data):
        try:
            if not data.get('image'):
                await self.send_error_message("بيانات الصورة مفقودة")
                return
                
            message = await self.save_image_message(data['image'])
            
            await self.channel_layer.group_send(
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
            
        except Exception as e:
            print(f"Error in handle_image_upload: {e}")
            await self.send_error_message("فشل في تحميل الصورة")
        
    async def handle_audio_upload(self, data):
        try:
            if not data.get('audio'):
                await self.send_error_message("بيانات الصوت مفقودة")
                return
                
            message = await self.save_audio_message(data['audio'])
            
            await self.channel_layer.group_send(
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
            
        except Exception as e:
            print(f"Error in handle_audio_upload: {e}")
            await self.send_error_message("فشل في تحميل الصوت")
        
    async def handle_video_upload(self, data):
        try:
            if not data.get('video'):
                await self.send_error_message("بيانات الفيديو مفقودة")
                return
                
            message = await self.save_video_message(data['video'])
            
            await self.channel_layer.group_send(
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
            
        except Exception as e:
            print(f"Error in handle_video_upload: {e}")
            await self.send_error_message("فشل في تحميل الفيديو")

    # باقي الكود نفس ما هو موجود...
    async def handle_call_offer(self, data):
        try:
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'call_offer',
                    'offer': data['offer'],
                    'call_type': data['call_type'],
                    'sender': self.user.number
                }
            )
        except Exception as e:
            print(f"Error in handle_call_offer: {e}")
        
    async def handle_call_answer(self, data):
        try:
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'call_answer',
                    'answer': data['answer'],
                    'sender': self.user.number
                }
            )
        except Exception as e:
            print(f"Error in handle_call_answer: {e}")
        
    async def handle_ice_candidate(self, data):
        try:
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'ice_candidate',
                    'candidate': data['candidate'],
                    'sender': self.user.number
                }
            )
        except Exception as e:
            print(f"Error in handle_ice_candidate: {e}")
        
    async def handle_end_call(self, data):
        try:
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'end_call',
                    'sender': self.user.number
                }
            )
        except Exception as e:
            print(f"Error in handle_end_call: {e}")
        
    async def handle_call_rejection(self, data):
        try:
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'call_rejected',
                    'sender': self.user.number
                }
            )
        except Exception as e:
            print(f"Error in handle_call_rejection: {e}")
        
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
            print(f"Error in send_chat_history: {e}")
    
    @database_sync_to_async
    def prepare_message_data(self, msg):
        try:
            return {
                'id': str(msg.id),
                'content': msg.content or '',
                'sender': msg.sender.number,
                'image': msg.image.url if msg.image else None,
                'audio': msg.audio.url if msg.audio else None,
                'video': msg.video.url if msg.video else None,
                'timestamp': msg.timestamp.isoformat()
            }
        except Exception as e:
            print(f"Error preparing message data: {e}")
            return {
                'id': str(msg.id),
                'content': 'خطأ في تحميل الرسالة',
                'sender': getattr(msg.sender, 'number', 'Unknown'),
                'image': None,
                'audio': None,
                'video': None,
                'timestamp': datetime.now().isoformat()
            }
    
    async def chat_message(self, event):
        try:
            message = event['message']
            await self.send(text_data=json.dumps({
                'type': 'chat_message',
                'message': message
            }))
        except Exception as e:
            print(f"Error in chat_message: {e}")
        
    async def call_offer(self, event):
        try:
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'call_offer',
                'offer': event['offer'],
                'call_type': event['call_type']
            }))
        except Exception as e:
            print(f"Error in call_offer: {e}")
        
    async def call_answer(self, event):
        try:
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'call_answer',
                'answer': event['answer']
            }))
        except Exception as e:
            print(f"Error in call_answer: {e}")
        
    async def ice_candidate(self, event):
        try:
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'ice_candidate',
                'candidate': event['candidate']
            }))
        except Exception as e:
            print(f"Error in ice_candidate: {e}")
        
    async def end_call(self, event):
        try:
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'end_call'
            }))
        except Exception as e:
            print(f"Error in end_call: {e}")
        
    async def call_rejected(self, event):
        try:
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'call_rejected'
            }))
        except Exception as e:
            print(f"Error in call_rejected: {e}")
    
    @database_sync_to_async
    def get_user(self, number, token):
        try:
            return User.objects.get(number=number, token=token)
        except User.DoesNotExist:
            return None
        except Exception as e:
            print(f"Error getting user: {e}")
            return None
            
    @database_sync_to_async
    def get_chat(self, chat_id):
        try:
            return Chat.objects.get(id=chat_id)
        except Chat.DoesNotExist:
            return None
        except Exception as e:
            print(f"Error getting chat: {e}")
            return None
            
    @database_sync_to_async
    def is_participant(self, chat, user):
        try:
            return chat.users.filter(id=user.id).exists()
        except Exception as e:
            print(f"Error checking participation: {e}")
            return False
            
    @database_sync_to_async
    def get_chat_messages(self):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            return list(Message.objects.filter(chat=chat).order_by('timestamp')[:50])
        except Chat.DoesNotExist:
            return []
        except Exception as e:
            print(f"Error getting messages: {e}")
            return []
            
    @database_sync_to_async
    def save_message(self, content):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            message = Message.objects.create(
                chat=chat,
                sender=self.user,
                content=content
            )
            return message
        except Exception as e:
            print(f"Error saving message: {e}")
            raise
        
    @database_sync_to_async
    def save_image_message(self, image_data):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' not in image_data:
                raise ValueError("تنسيق بيانات الصورة غير صحيح")
                
            format, imgstr = image_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            allowed_extensions = ['jpeg', 'jpg', 'png', 'gif', 'webp']
            if ext not in allowed_extensions:
                raise ValueError(f"امتداد الصورة غير مدعوم: {ext}")
            
            data = ContentFile(base64.b64decode(imgstr), name=f'{uuid.uuid4()}.{ext}')
            
            message = Message.objects.create(
                chat=chat,
                sender=self.user,
                image=data
            )
            return message
        except Exception as e:
            print(f"Error saving image: {e}")
            raise
        
    @database_sync_to_async
    def save_audio_message(self, audio_data):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' not in audio_data:
                raise ValueError("تنسيق بيانات الصوت غير صحيح")
                
            format, audstr = audio_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            allowed_extensions = ['mp3', 'wav', 'ogg', 'm4a', 'aac']
            if ext not in allowed_extensions:
                raise ValueError(f"امتداد الصوت غير مدعوم: {ext}")
            
            data = ContentFile(base64.b64decode(audstr), name=f'{uuid.uuid4()}.{ext}')
            
            message = Message.objects.create(
                chat=chat,
                sender=self.user,
                audio=data
            )
            return message
        except Exception as e:
            print(f"Error saving audio: {e}")
            raise
        
    @database_sync_to_async
    def save_video_message(self, video_data):
        try:
            chat = Chat.objects.get(id=self.chat_id)
            
            if ';base64,' not in video_data:
                raise ValueError("تنسيق بيانات الفيديو غير صحيح")
                
            format, vidstr = video_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            allowed_extensions = ['mp4', 'webm', 'avi', 'mov']
            if ext not in allowed_extensions:
                raise ValueError(f"امتداد الفيديو غير مدعوم: {ext}")
            
            data = ContentFile(base64.b64decode(vidstr), name=f'{uuid.uuid4()}.{ext}')
            
            message = Message.objects.create(
                chat=chat,
                sender=self.user,
                video=data
            )
            return message
        except Exception as e:
            print(f"Error saving video: {e}")
            raise