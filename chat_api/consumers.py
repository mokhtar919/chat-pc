import json
import base64
import uuid
import tempfile
import subprocess
import os
from collections import defaultdict
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.files.base import ContentFile
from .models import Chat, Message, User
from ch.utils.ffmpeg_utils import ffmpeg_available, build_ffmpeg_cmd


class ChunkedUploadManager:
    """إدارة رفع الملفات الكبيرة بقطع صغيرة"""
    def __init__(self):
        self.upload_sessions = defaultdict(dict)
    
    def handle_chunk(self, temp_id, chunk_index, total_chunks, chunk_data, file_type, file_name, file_size):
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
            chunk_base64 = chunk_data
            
            if ';base64,' in chunk_data:
                header, chunk_base64 = chunk_data.split(';base64,', 1)
                if session.get('mime_type') is None and header.startswith('data:'):
                    session['mime_type'] = header[5:]
            
            chunk_base64 = chunk_base64.strip()
            padding_needed = (-len(chunk_base64)) % 4
            if padding_needed:
                chunk_base64 += '=' * padding_needed
            
            binary_chunk = base64.b64decode(chunk_base64)
            session['chunks'][chunk_index] = binary_chunk
            
            if len(session['chunks']) == total_chunks:
                return self.assemble_file(temp_id)
            return None
            
        except Exception as e:
            print(f"❌ Error in handle_chunk: {e}")
            self.cleanup_session(temp_id)
            raise

    def assemble_file(self, temp_id):
        try:
            session = self.upload_sessions[temp_id]
            chunks = session['chunks']
            file_type = session['file_type']
            mime_type = session.get('mime_type') or self.get_mime_type(file_type)
            
            sorted_chunks = sorted(chunks.items(), key=lambda x: x[0])
            assembled_bytes = b''.join(chunk_data for _, chunk_data in sorted_chunks)
            
            assembled_base64 = base64.b64encode(assembled_bytes).decode('ascii')
            final_data = f"data:{mime_type};base64,{assembled_base64}"
            
            self.cleanup_session(temp_id)
            return final_data
        except Exception as e:
            self.cleanup_session(temp_id)
            raise

    def get_mime_type(self, file_type):
        mime_types = {'image': 'image/jpeg', 'audio': 'audio/mpeg', 'video': 'video/mp4'}
        return mime_types.get(file_type, 'application/octet-stream')

    def cleanup_session(self, temp_id):
        if temp_id in self.upload_sessions:
            del self.upload_sessions[temp_id]


class ChatConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.chunk_manager = ChunkedUploadManager()

    async def connect(self):
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.chat_group_name = f'chat_api_{self.chat_id}'
        
        # الحصول على التوكن من query string
        query_string = self.scope['query_string'].decode()
        params = dict(x.split('=') for x in query_string.split('&') if '=' in x)
        token = params.get('token')
        
        if not token:
            await self.close()
            return
            
        user = await self.get_user(token)
        if not user or not await self.is_valid_session(user):
            await self.close()
            return
            
        self.user = user
        chat = await self.get_chat(self.chat_id)
        
        if not chat or not await self.is_participant(chat, user):
            await self.close()
            return
        
        await self.channel_layer.group_add(self.chat_group_name, self.channel_name)
        await self.accept()
        
        # إرسال تاريخ المحادثة عند الاتصال (اختياري)
        # await self.send_chat_history()

    async def disconnect(self, close_code):
        if hasattr(self, 'chat_group_name'):
            await self.channel_layer.group_discard(self.chat_group_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            msg_type = data.get('type')
            
            if msg_type == 'message':
                await self.handle_message(data)
            elif msg_type == 'file_chunk':
                await self.handle_file_chunk(data)
            elif msg_type == 'ping':
                await self.send(text_data=json.dumps({'type': 'pong'}))
        except Exception as e:
            print(f"❌ WebSocket error: {e}")
            await self.send(text_data=json.dumps({'type': 'error', 'message': str(e)}))

    async def handle_message(self, data):
        content = data.get('content', '').strip()
        if not content: return
        
        message = await self.save_message(content)
        await self.channel_layer.group_send(
            self.chat_group_name,
            {
                'type': 'chat_message_event',
                'message': {
                    'id': str(message.id),
                    'content': message.content,
                    'sender_number': self.user.number,
                    'sender_name': self.user.name,
                    'timestamp': message.timestamp.isoformat(),
                    'temp_id': data.get('temp_id')
                }
            }
        )

    async def handle_file_chunk(self, data):
        temp_id = data.get('temp_id')
        complete_file_data = await database_sync_to_async(self.chunk_manager.handle_chunk)(
            temp_id, data.get('chunk_index'), data.get('total_chunks'),
            data.get('chunk_data'), data.get('file_type'), data.get('file_name'), data.get('file_size')
        )
        
        if complete_file_data:
            file_type = data.get('file_type')
            message = await self.save_media_message(complete_file_data, file_type)
            
            media_url = getattr(message, file_type).url
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'chat_message_event',
                    'message': {
                        'id': str(message.id),
                        'sender_number': self.user.number,
                        'sender_name': self.user.name,
                        'timestamp': message.timestamp.isoformat(),
                        'temp_id': temp_id,
                        file_type: media_url
                    }
                }
            )
        else:
            # تأكيد استلام القطعة
            await self.send(text_data=json.dumps({
                'type': 'chunk_received',
                'temp_id': temp_id,
                'chunk_index': data.get('chunk_index')
            }))

    async def chat_message_event(self, event):
        await self.send(text_data=json.dumps({
            'type': 'chat_message',
            'message': event['message']
        }))

    @database_sync_to_async
    def get_user(self, token):
        return User.objects.filter(token=token).first()

    @database_sync_to_async
    def is_valid_session(self, user):
        return user.is_session_valid()

    @database_sync_to_async
    def get_chat(self, chat_id):
        return Chat.objects.filter(id=chat_id).first()

    @database_sync_to_async
    def is_participant(self, chat, user):
        return chat.users.filter(id=user.id).exists()

    @database_sync_to_async
    def save_message(self, content):
        chat = Chat.objects.get(id=self.chat_id)
        return Message.objects.create(chat=chat, sender=self.user, content=content)

    @database_sync_to_async
    def save_media_message(self, media_data, media_type):
        chat = Chat.objects.get(id=self.chat_id)
        header, encoded = media_data.split(';base64,', 1)
        ext = header.split('/')[-1].split(';')[0]
        decoded = base64.b64decode(encoded)
        
        # إصلاح الفيديو إذا لزم الأمر
        if media_type == 'video' and ffmpeg_available():
            decoded = self.fix_video(decoded)
            ext = 'mp4'

        file_obj = ContentFile(decoded, name=f"{uuid.uuid4()}.{ext}")
        params = {media_type: file_obj, 'chat': chat, 'sender': self.user}
        return Message.objects.create(**params)

    def fix_video(self, video_data):
        input_f = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        output_f = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        try:
            input_f.write(video_data)
            input_f.close()
            cmd = build_ffmpeg_cmd('-i', input_f.name, '-movflags', 'faststart', '-c', 'copy', '-y', output_f.name)
            subprocess.run(cmd, capture_output=True)
            with open(output_f.name, 'rb') as f: return f.read()
        finally:
            os.unlink(input_f.name); os.unlink(output_f.name)
