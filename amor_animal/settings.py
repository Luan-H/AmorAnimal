"""
Django settings for amor_animal project.

Configurado para rodar 100% sem SQLite (Firebase Firestore + Sessões em Cookies Assinados),
pronto para deploy na Vercel e desenvolvimento local.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from django.contrib.messages import constants as message_constants

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Carregar variáveis do arquivo .env se existir
load_dotenv(BASE_DIR / '.env')

# Detecta se está rodando na Vercel
IS_VERCEL = bool(os.getenv('VERCEL'))

# SECURITY WARNING: defina SECRET_KEY nas variáveis de ambiente na Vercel em produção!
SECRET_KEY = (
    os.getenv('SECRET_KEY')
    or os.getenv('DJANGO_SECRET_KEY')
    or 'django-insecure-vsq(fg0anp0i-)_1_wa=x_xmebl1#mkv(94kex_6uy!=$v_2_y'
)

# Em produção (Vercel), DEBUG fica False por padrão; localmente, True.
DEBUG = os.getenv('DEBUG', 'False' if IS_VERCEL else 'True').lower() in ('true', '1', 'yes')

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '.vercel.app']
_extra_hosts = os.getenv('ALLOWED_HOSTS', '')
if _extra_hosts:
    ALLOWED_HOSTS.extend([h.strip() for h in _extra_hosts.split(',') if h.strip()])

CSRF_TRUSTED_ORIGINS = ['https://*.vercel.app']
_extra_origins = os.getenv('CSRF_TRUSTED_ORIGINS', '')
if _extra_origins:
    CSRF_TRUSTED_ORIGINS.extend([o.strip() for o in _extra_origins.split(',') if o.strip()])


# Application definition (sem dependências de banco SQL local)
INSTALLED_APPS = [
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'amor_animal.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.media',
                'core.context_processors.painel_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'amor_animal.wsgi.application'


# Banco de Dados: 100% Firebase Firestore (sem SQLite, 100% compatível com Vercel read-only)
DATABASES = {}

# Cache em memória para rate limiting leve (anti brute-force/spam)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'amor-animal-cache',
    }
}


# Internationalization
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Cuiaba'
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images) - servidos com WhiteNoise na Vercel
STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = DEBUG

# Media files (fallback local de desenvolvimento; em produção usa Cloudinary)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Cloudinary Configuration
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': os.getenv('CLOUDINARY_CLOUD_NAME', ''),
    'API_KEY': os.getenv('CLOUDINARY_API_KEY', ''),
    'API_SECRET': os.getenv('CLOUDINARY_API_SECRET', ''),
}


# Configurações de Sessão (Cookies Assinados Criptograficamente - sem escrita em disco!)
SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
SESSION_COOKIE_AGE = 7200  # A sessão expira após 2 horas (7200 segundos)
SESSION_SAVE_EVERY_REQUEST = True  # Renova o tempo de 2 horas a cada requisição ativa
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG

CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = not DEBUG

# Flash messages em cookies (sem fallback em DB) + compatibilidade de cor com Bootstrap 5
MESSAGE_STORAGE = 'django.contrib.messages.storage.cookie.CookieStorage'
MESSAGE_TAGS = {
    message_constants.ERROR: 'danger',
}

# Cabeçalhos extras de segurança HTTP
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'same-origin'
