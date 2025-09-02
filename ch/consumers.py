import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

import json
import base64
import uuid
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from ch.models import Chat, Message, User

class ChatConsumer(AsyncWebsocketConsumer):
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
                
            # حفظ الصورة في قاعدة البيانات
            message = await self.save_image_message(data['image'])
            
            # إرسال الرسالة مع الصورة إلى جميع المشاركين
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
                
            # حفظ الملف الصوتي في قاعدة البيانات
            message = await self.save_audio_message(data['audio'])
            
            # إرسال الرسالة مع الملف الصوتي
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
                
            # حفظ الفيديو في قاعدة البيانات
            message = await self.save_video_message(data['video'])
            
            # إرسال الرسالة مع الفيديو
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
        
    async def handle_call_offer(self, data):
        try:
            # إرسال عرض المكالمة إلى المستخدم الآخر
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
            # إرسال إجابة المكالمة إلى المستخدم الآخر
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
            # إرسال مرشح ICE إلى المستخدم الآخر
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
            # إرسال إنهاء المكالمة إلى المستخدم الآخر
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
            # إرسال رفض المكالمة إلى المستخدم الآخر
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
            # إرسال سجل المحادثة للمستخدم
            messages = await self.get_chat_messages()
            
            # تحضير الرسائل بشكل غير متزامن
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
        """تحضير بيانات الرسالة للتحويل إلى JSON"""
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
            
            # إرسال الرسالة لجميع المشاركين (بما فيهم المرسل للتأكيد)
            await self.send(text_data=json.dumps({
                'type': 'chat_message',
                'message': message
            }))
        except Exception as e:
            print(f"Error in chat_message: {e}")
        
    async def call_offer(self, event):
        try:
            # إرسال عرض مكالمة إلى العميل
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
            # إرسال إجابة مكالمة إلى العميل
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
            # إرسال مرشح ICE إلى العميل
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
            # إرسال إنهاء مكالمة إلى العميل
            if event['sender'] == self.user.number:
                return
                
            await self.send(text_data=json.dumps({
                'type': 'end_call'
            }))
        except Exception as e:
            print(f"Error in end_call: {e}")
        
    async def call_rejected(self, event):
        try:
            # إرسال رفض مكالمة إلى العميل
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
            
            # تحويل base64 إلى صورة
            if ';base64,' not in image_data:
                raise ValueError("تنسيق بيانات الصورة غير صحيح")
                
            format, imgstr = image_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            # التحقق من أن الامتداد مدعوم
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
            
            # تحويل base64 إلى ملف صوتي
            if ';base64,' not in audio_data:
                raise ValueError("تنسيق بيانات الصوت غير صحيح")
                
            format, audstr = audio_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            # التحقق من أن الامتداد مدعوم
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
            
            # تحويل base64 إلى فيديو
            if ';base64,' not in video_data:
                raise ValueError("تنسيق بيانات الفيديو غير صحيح")
                
            format, vidstr = video_data.split(';base64,', 1)
            ext = format.split('/')[-1]
            
            # التحقق من أن الامتداد مدعوم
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