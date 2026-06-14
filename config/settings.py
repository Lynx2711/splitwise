"""
Django settings for config project.

Uses django-environ to load SECRET_KEY, DEBUG, and DATABASE_URL
from a .env file so nothing sensitive is committed to version control.
"""

import os
from datetime import timedelta
from pathlib import Path

import environ

# ---------- paths ----------
BASE_DIR = Path(__file__).resolve().parent.parent

# ---------- environment ----------
env = environ.Env(
    DEBUG=(bool, False),  # default to False if not set (safe for prod)
)
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = ["*"]  # tighten in production

# ---------- installed apps ----------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    # Local apps
    "accounts",
    "groups",
    "expenses",
    "imports",
]

# ---------- middleware ----------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # must be before CommonMiddleware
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

# ---------- database ----------
# django-environ parses DATABASE_URL into the dict Django expects.
# For Neon Postgres this gives us: ENGINE=postgresql, NAME, USER, PASSWORD,
# HOST (the pooler endpoint), PORT, and sslmode from the query string.
DATABASES = {
    "default": env.db(),
}

# ---------- auth ----------
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------- i18n ----------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# ---------- static files ----------
STATIC_URL = "static/"

# ---------- primary key type ----------
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------- CORS ----------
# Wide open for local development; lock down to the Vercel domain in prod.
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = [
    # Add your Vercel production URL here when deployed, e.g.:
    # "https://splitwise-frontend.vercel.app",
]

# ---------- Django REST Framework ----------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
}

# ---------- Simple JWT ----------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,       # issue new refresh on each use
    "BLACKLIST_AFTER_ROTATION": True,     # old refresh token can't be reused
    "AUTH_HEADER_TYPES": ("Bearer",),
}
