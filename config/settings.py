import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Для конкурса/локального запуска. На реальном сервере задайте свой ключ через переменную окружения.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me-ogoh-prototype")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
# .ngrok-free.app / .onrender.com / .pythonanywhere.com — для HTTPS (датчик движения на телефоне работает только по HTTPS)
ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS",
    "127.0.0.1,localhost,.ngrok-free.app,.ngrok-free.dev,.ngrok.app,.ngrok.dev,.ngrok.io,.onrender.com,.pythonanywhere.com",
).split(",")
CSRF_TRUSTED_ORIGINS = os.environ.get(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "https://*.ngrok-free.app,https://*.ngrok-free.dev,https://*.ngrok.app,https://*.ngrok.dev,https://*.ngrok.io,https://*.onrender.com,https://*.pythonanywhere.com",
).split(",")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Сеть телефонов-сейсмодатчиков: тревога, если толчок поймали MIN_SENSORS телефонов за WINDOW секунд в радиусе RADIUS_KM
OGOH_QUAKE_MIN_SENSORS = int(os.environ.get("OGOH_QUAKE_MIN_SENSORS", 3))
OGOH_QUAKE_WINDOW = int(os.environ.get("OGOH_QUAKE_WINDOW", 3))
OGOH_QUAKE_RADIUS_KM = float(os.environ.get("OGOH_QUAKE_RADIUS_KM", 30))
OGOH_QUAKE_COOLDOWN = int(os.environ.get("OGOH_QUAKE_COOLDOWN", 60))

# Telegram-бот: токен от @BotFather и адрес сайта для ссылок в сообщениях (например, https://xxxx.ngrok-free.app)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
OGOH_SITE_URL = os.environ.get("OGOH_SITE_URL", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "alerts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # раздаёт статику на Render (DEBUG=0)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
# На Render можно подключить базу Postgres: переменная окружения DATABASE_URL (необязательно)
if os.environ.get("DATABASE_URL"):
    import dj_database_url  # noqa: E402

    DATABASES = {"default": dj_database_url.config(conn_max_age=600)}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru"
TIME_ZONE = "Asia/Dushanbe"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Render сам сообщает адрес сервиса
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")
    OGOH_SITE_URL = OGOH_SITE_URL or f"https://{RENDER_HOST}"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
