import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = 'sekrghewighlrtgkhrtlhhjtrhlkejetrlkoighwrldufhgskerghsileublaijhlajrhekjGFDHDKFLIUGjwerhgfewruhfgeriljghgrkjlerkj'
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
if not DEBUG and (len(SECRET_KEY)<50 or any(marker in SECRET_KEY.casefold() for marker in ('dev-only','replace-with','change-me','example'))):
    raise ImproperlyConfigured('Production muhitida kamida 50 belgili, tasodifiy DJANGO_SECRET_KEY berilishi shart.')
ALLOWED_HOSTS = [h.strip() for h in os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,web').split(',') if h.strip()]

INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'rest_framework', 'rest_framework_simplejwt.token_blacklist', 'django_filters', 'drf_spectacular', 'core.apps.CoreConfig',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'smartenglish.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request', 'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]
WSGI_APPLICATION = 'smartenglish.wsgi.application'
ASGI_APPLICATION = 'smartenglish.asgi.application'

if os.getenv('DB_HOST'):
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME', 'smartenglish'), 'USER': os.getenv('DB_USER', 'smartenglish'),
        'PASSWORD': os.getenv('DB_PASSWORD', ''), 'HOST': os.getenv('DB_HOST', 'db'),
        'PORT': os.getenv('DB_PORT', '5432'), 'CONN_MAX_AGE': 60,
        'OPTIONS': {'connect_timeout': 5},
    }}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'dev.sqlite3'}}

AUTH_USER_MODEL = 'core.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 12}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
]
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]
LANGUAGE_CODE = 'uz-latn'
LANGUAGES = [('uz-latn', 'O‘zbekcha'), ('ru', 'Русский'), ('en', 'English')]
TIME_ZONE = 'Asia/Tashkent'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
STATIC_ROOT = Path(os.getenv('STATIC_ROOT', BASE_DIR / 'staticfiles'))
MEDIA_URL = 'media/'
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT', BASE_DIR / 'media'))
# Bound parsed non-file request data; Caddy separately caps the complete HTTP body.
DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv('DATA_UPLOAD_MAX_MEMORY_SIZE', str(110 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv('FILE_UPLOAD_MAX_MEMORY_SIZE', str(10_485_760)))
CSRF_TRUSTED_ORIGINS = [x.strip() for x in os.getenv('CSRF_TRUSTED_ORIGINS','').split(',') if x.strip()]
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
if os.getenv('REDIS_URL'):
    CACHES={'default':{'BACKEND':'django_redis.cache.RedisCache','LOCATION':os.environ['REDIS_URL'],'OPTIONS':{'CLIENT_CLASS':'django_redis.client.DefaultClient'}}}
else:
    CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache','LOCATION':'smart-english-dev'}}
STORAGES={'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'whitenoise.storage.CompressedManifestStaticFilesStorage'}}
if os.getenv('S3_ENDPOINT_URL'):
    INSTALLED_APPS.append('storages')
    STORAGES={'default':{'BACKEND':'storages.backends.s3.S3Storage','OPTIONS':{
        'endpoint_url':os.environ['S3_ENDPOINT_URL'],'bucket_name':os.getenv('S3_BUCKET','smart-english-private'),
        'access_key':os.getenv('S3_ACCESS_KEY',''),'secret_key':os.getenv('S3_SECRET_KEY',''),
        'region_name':os.getenv('S3_REGION','us-east-1'),'addressing_style':'path',
        'querystring_auth':True,'querystring_expire':900,'file_overwrite':False,
        'default_acl':None,'signature_version':'s3v4','custom_domain':None,
    }}}
STORAGES.setdefault('staticfiles',{'BACKEND':'whitenoise.storage.CompressedManifestStaticFilesStorage'})


REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['core.authentication.DeviceBoundJWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend', 'rest_framework.filters.SearchFilter', 'rest_framework.filters.OrderingFilter'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.AnonRateThrottle', 'rest_framework.throttling.UserRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {'anon': '40/min', 'user': '180/min', 'login': '8/min'},
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 30,
}
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': __import__('datetime').timedelta(minutes=10),
    'REFRESH_TOKEN_LIFETIME': __import__('datetime').timedelta(days=2),
    'ROTATE_REFRESH_TOKENS': True, 'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True, 'AUTH_HEADER_TYPES': ('Bearer',),
}
SPECTACULAR_SETTINGS = {
    'TITLE': 'Smart English API', 'DESCRIPTION': 'IELTS, CEFR va ICAO ta’lim platformasi API.',
    'VERSION': '1.0.0', 'SERVE_INCLUDE_SCHEMA': False,
}
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://redis:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://redis:6379/1')
CELERY_TASK_ALWAYS_EAGER = os.getenv('CELERY_TASK_ALWAYS_EAGER', '0') == '1'
CELERY_TIMEZONE = TIME_ZONE
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT','0') == '1'
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SECURE_REFERRER_POLICY = 'same-origin'
if not DEBUG and os.getenv('HTTPS_TERMINATED', '0') == '1':
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31_536_000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
