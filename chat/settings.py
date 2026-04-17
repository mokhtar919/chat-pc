from pathlib import Path
import os
import dj_database_url
import urllib.parse

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get("SECRET_KEY", "django-insecure-dev-key")

# DEBUG من الـ environment (لو مش موجود يبقى True)
DEBUG = os.environ.get("DEBUG", "True") == "True"

# Hosts المسموح بيها
ALLOWED_HOSTS = [
    '*',
    ".railway.app",
    ".wasmer.app",
    "localhost",
    "127.0.0.1",
    "[::1]",
    "qv50gn0h-5173.uks1.devtunnels.ms",
    "qv50gn0h-8000.uks1.devtunnels.ms",
    "*.devtunnels.ms",
    "http://192.168.1.108:5173",
]
if os.environ.get("RAILWAY_STATIC_URL"):
    ALLOWED_HOSTS.append(os.environ["RAILWAY_STATIC_URL"])

# Application definition
INSTALLED_APPS = [
    "ch.apps.ChConfig",  # استخدام AppConfig لتحميل signals
    "channels",
    "daphne",
    "corsheaders",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
]
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [],
    'DEFAULT_PERMISSION_CLASSES': [],
}
MIDDLEWARE = [
    "ch.middleware.CorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "ch.middleware.DisableCSRFForAPI",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

ASGI_APPLICATION = "chat.asgi.application"
WSGI_APPLICATION = "chat.wsgi.application"


# WebSocket Redis setup - تم إصلاح التكوين

redis_url = os.environ.get("REDIS_URL") or os.environ.get("REDIS_PUBLIC_URL")

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer"
    }
}


ASGI_APPLICATION = 'chat.asgi.application'  



# Database setup
if os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=600)
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Security / CORS / CSRF
ROOT_URLCONF = 'chat.urls'

CSRF_TRUSTED_ORIGINS = [
    'https://web-production-f9d4.up.railway.app',
    "http://127.0.0.1",
    "http://localhost",
    "http://localhost:5173",
    "http://localhost:5174",
    "https://qv50gn0h-5173.uks1.devtunnels.ms",
    "https://qv50gn0h-8000.uks1.devtunnels.ms",
]

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]
CORS_ALLOW_METHODS = [
    'DELETE',
    'GET',
    'OPTIONS',
    'PATCH',
    'POST',
    'PUT',
]

# إعدادات CSRF للـ API - السماح للـ API endpoints بدون CSRF token
CSRF_COOKIE_SECURE = False  # في production استخدم True مع HTTPS
CSRF_COOKIE_HTTPONLY = False
CSRF_USE_SESSIONS = False

# إعفاء الـ API endpoints من CSRF (يتم التعامل معها في الـ views بـ @csrf_exempt)
CSRF_FAILURE_VIEW = 'django.views.csrf.csrf_failure'

# Templates
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static / Media
STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_DIRS = [os.path.join(BASE_DIR, "static")]
MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# API Base URL for media files
API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# إضافة timeout settings للـ WebSocket
WEBSOCKET_TIMEOUT = 30
WEBSOCKET_PING_INTERVAL = 20
WEBSOCKET_PING_TIMEOUT = 10