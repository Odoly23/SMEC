"""
Django settings for SMEC (Smart Energy Monitoring and Control System).

Secrets and environment-specific values come from environment variables.
A local `.env` file is loaded if present and must never be committed.
See `.env.example` for the variable list.
"""

import os
from pathlib import Path

import django.conf.locale
from django.utils.translation import gettext_lazy as _
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Core security -----------------------------------------------------------

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

if not SECRET_KEY:
    if DEBUG:
        # Development only. Production must set DJANGO_SECRET_KEY.
        SECRET_KEY = "dev-only-insecure-key-do-not-use-in-production"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.")

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# --- Applications ------------------------------------------------------------

INSTALLED_APPS = [
    # daphne first, so `runserver` serves WebSocket as well as HTTP.
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "users",
    "main",
    "locations",
    "machines",
    "iot",
    "monitoring",
    "simulator",
    "notifications",
    "ai",
    "maintenance",
    "control",
    "reports",
    # Forms: layout with Row/Column and Bootstrap 4 markup (see main/forms.py).
    "crispy_forms",
    "crispy_bootstrap4",
    "rest_framework",
    "channels",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # Must come after SessionMiddleware and AuthenticationMiddleware, because it
    # reads the logged-in user's language preference.
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "main.middleware.SMECLocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "smec.urls"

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
                "main.context_processors.languages",
                "main.context_processors.organization",
            ],
        },
    },
]

WSGI_APPLICATION = "smec.wsgi.application"
ASGI_APPLICATION = "smec.asgi.application"

# --- Database (MySQL) --------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get("DB_NAME", "smec"),
        "USER": os.environ.get("DB_USER", "smec"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4"},
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Crispy forms render every form with Bootstrap 4 markup.
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap4"
CRISPY_TEMPLATE_PACK = "bootstrap4"

# --- Internationalization ----------------------------------------------------

# Tetun (ISO 639-3 "tet") is not in Django's built-in list. Documented approach:
# extend django.conf.locale.LANG_INFO in settings.
django.conf.locale.LANG_INFO.update(
    {
        "tet": {
            "bidi": False,
            "code": "tet",
            "name": "Tetun",
            "name_local": "Tetun",
        },
    }
)

LANGUAGE_CODE = "tet"  # Default: Tetun (INL orthography)

LANGUAGES = [
    ("tet", _("Tetun")),
    ("id", _("Bahasa Indonesia")),
    ("en", _("English")),
    ("pt", _("Português")),
]

LOCALE_PATHS = [BASE_DIR / "locale"]

USE_I18N = True
TIME_ZONE = "Asia/Dili"
USE_TZ = True

LANGUAGE_COOKIE_NAME = "django_language"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
LANGUAGE_COOKIE_SAMESITE = "Lax"

# --- Static and media --------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # collectstatic output; not committed

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"  # uploaded files; not committed

# --- Authentication ----------------------------------------------------------

LOGIN_URL = "users:login"
LOGIN_REDIRECT_URL = "main:home"
LOGOUT_REDIRECT_URL = "main:home"

# --- Production hardening ----------------------------------------------------

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    # Start at 0; raise (for example to 31536000) only after HTTPS works everywhere.
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "0"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", default=False)
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", default=True)
    CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"


# REST API: JSON only in production (the browsable API is for development).
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# MQTT broker used by `manage.py mqtt_ingest`. Leave MQTT_CA_CERTS empty for plain TCP.
MQTT_HOST = os.environ.get("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USERNAME = os.environ.get("MQTT_USERNAME", "")
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD", "")
MQTT_CA_CERTS = os.environ.get("MQTT_CA_CERTS", "")

# Live updates (Channels). Processes that store readings (mqtt_ingest, modbus_poll) are separate
# from the web server, so production needs Redis: REDIS_URL=redis://127.0.0.1:6379/0.
# Without it, the in-memory layer works only inside one process (fine for local development).
REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [REDIS_URL]}}}
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

# The cache holds the sign-in failure counter (users/throttle.py). Redis shares it between worker processes.
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "smec"}}

# Energy and retention (Phase 15).
# Raw readings older than this are deleted by `manage.py purge_readings`. Hourly energy totals are kept.
READING_RETENTION_DAYS = int(os.environ.get("READING_RETENTION_DAYS", "365"))
# Electricity price in USD per kWh, used for cost. Empty means no cost is calculated.
# Open question: a price per location instead of one global price.
ENERGY_TARIFF_USD_PER_KWH = os.environ.get("ENERGY_TARIFF_USD_PER_KWH", "")

# Notifications by email and Telegram (Phase 17). In-app notifications work without any of this.
# Email: in development the console backend prints messages; set EMAIL_BACKEND for SMTP in production.
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "SMEC <no-reply@localhost>")
# Base address used in links inside emails and Telegram messages, for example https://smec.example.org
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/")
# Telegram bot token from BotFather. Empty means Telegram messages are not offered to users.
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
# A message is tried this many times, then marked failed.
NOTIFICATION_MAX_ATTEMPTS = int(os.environ.get("NOTIFICATION_MAX_ATTEMPTS", "3"))

# Organization contact, shown in the footer of every page (Phase 18).
# Social links come from .env and are shown only when filled in.
ORGANIZATION = {
    "name": "Funan Santalum UNIP.LDA",
    "office": "Delta I, Dom Aleixo, Dili, Timor-Leste",
    "phones": ["(+670) 78065311", "(+670) 73173135", "(+670) 77406577"],
    "emails": [
        "funansantalumtl@yahoo.com",
        "godinho_72@yahoo.com",
        "m.godinho@funansantalum.tl",
    ],
    "social": {
        "website": os.environ.get("SOCIAL_WEBSITE", ""),
        "facebook": os.environ.get("SOCIAL_FACEBOOK", ""),
        "instagram": os.environ.get("SOCIAL_INSTAGRAM", ""),
        "linkedin": os.environ.get("SOCIAL_LINKEDIN", ""),
        "youtube": os.environ.get("SOCIAL_YOUTUBE", ""),
    },
}

# Reports (Phase 19). Generated files go here, NOT under MEDIA_ROOT: media is served without login
# in production, reports are not. Downloads go through a view that checks the user.
REPORTS_ROOT = BASE_DIR / "private_reports"
REPORT_RETENTION_DAYS = int(os.environ.get("REPORT_RETENTION_DAYS", "30"))
REPORT_MAX_DAYS = 366
