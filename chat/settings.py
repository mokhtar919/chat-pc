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
    ".railway.app",
    "localhost",
    "127.0.0.1",
    "[::1]",
]
if os.environ.get("RAILWAY_STATIC_URL"):
    ALLOWED_HOSTS.append(os.environ["RAILWAY_STATIC_URL"])

# Application definition
INSTALLED_APPS = [
    "ch",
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

MIDDLEWARE = [
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "ch.middleware.AuthMiddleware",
]

STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

ASGI_APPLICATION = "chat.asgi.application"
WSGI_APPLICATION = "chat.wsgi.application"


# WebSocket Redis setup - تم إصلاح التكوين

redis_url = os.environ.get("REDIS_PUBLIC_URL")
print(f"Redis URL: {redis_url}")

try:
    parsed_url = urllib.parse.urlparse(redis_url)
    
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                "hosts": [redis_url],
                "capacity": 1500,
                "expiry": 10,
            },
        },
    }
except Exception as e:
    print(f"Redis URL Error: {e}")
    # fallback layer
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
CORS_ALLOW_ALL_ORIGINS = True

ROOT_URLCONF = 'chat.urls'

CSRF_TRUSTED_ORIGINS = [
    'https://web-production-21477.up.railway.app',
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "https://web-production-d47f.up.railway.app",
]

CORS_ALLOWED_ORIGINS = [
    'https://web-production-21477.up.railway.app',
    "http://127.0.0.1:8000",
    "http://localhost:8000", 
    "https://web-production-b1cab.up.railway.app",
]

# Templates
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "templates")],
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
STATICFILES_DIRS = [os.path.join(BASE_DIR, "static")]
MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# إضافة timeout settings للـ WebSocket
WEBSOCKET_TIMEOUT = 30
WEBSOCKET_PING_INTERVAL = 20
WEBSOCKET_PING_TIMEOUT = 10