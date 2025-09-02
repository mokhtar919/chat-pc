import os
import sys
import socket

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # بنستخدم اتصال وهمي عشان نعرف IP الجهاز
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    finally:
        s.close()
    return ip

def run_django_server(port="8000"):
    ip = get_local_ip()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("تأكد إن Django متسطب.") from exc
    sys.argv = ["manage.py", "runserver", f"{ip}:{port}"]
    print(f"✅ Server running at http://{ip}:{port}")
    execute_from_command_line(sys.argv)

if __name__ == "__main__":
    try:
        run_django_server()  # هنا يتم استدعاء الدالة بشكل صحيح
    except Exception as e:
        print(f"❌ Error: {str(e)}")
