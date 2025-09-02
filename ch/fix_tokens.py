import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

from ch.models import User
import uuid

def fix_user_tokens():
    users_without_token = User.objects.filter(token__isnull=True) | User.objects.filter(token='None')
    
    for user in users_without_token:
        user.token = str(uuid.uuid4())
        user.save()
        print(f"أصلح token للمستخدم: {user.number} -> {user.token}")
    
    print(f"تم إصلاح {users_without_token.count()} مستخدم")

if __name__ == "__main__":
    fix_user_tokens()