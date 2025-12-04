import os
from django.core.management import execute_from_command_line

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", os.getenv("DJANGO_SETTINGS_MODULE"))
    execute_from_command_line(["manage.py", "runserver", f"0.0.0.0:{os.getenv('PORT')}"])
