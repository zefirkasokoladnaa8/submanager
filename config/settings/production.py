from .base import *

# ==============================================================================
# ENVIRONMENT: PRODUCTION
# ==============================================================================
# Цей модуль містить критичні налаштування безпеки та продуктивності для 
# використання на «живому» сервері. Усі локальні інструменти налагодження тут вимкнені.
#

# 1. APPLICATION MODE
# ------------------------------------------------------------------------------
# SECURITY CRITICAL: Режим налагодження суворо вимкнений. Це запобігає витоку 
# системної інформації при виникненні помилок.
DEBUG = False

# 2. NETWORK CONTEXT
# ------------------------------------------------------------------------------
# Список довірених доменів, яким дозволено обслуговувати цей додаток.
# Обов'язково включає домен хостингу та основний домен проєкту.
ALLOWED_HOSTS = [
    'zefirkasokoladnaa8.pythonanywhere.com',
    'www.submanager.com',
]

# 3. DATA PERSISTENCE (PRODUCTION DATABASE)
# ------------------------------------------------------------------------------
# Для стабільної роботи в багатокористувацькому режимі використовується PostgreSQL.
# Паролі та чутливі дані завантажуються виключно через змінні оточення.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'submanager_db',
        'USER': 'zefirka_admin',
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': 'zefirkasokoladnaa8.postgresql.pythonanywhere-services.com',
        'PORT': '5432',
    }
}

# 4. SSL/TLS & SECURITY HEADERS
# ------------------------------------------------------------------------------
# Налаштування протоколів безпеки для захисту даних користувачів.
SECURE_SSL_REDIRECT = True           # Примусове перенаправлення з HTTP на HTTPS
SESSION_COOKIE_SECURE = True         # Передача сесійних кук тільки через HTTPS
CSRF_COOKIE_SECURE = True            # Захист CSRF-токенів шифрованим з'єднанням
SECURE_BROWSER_XSS_FILTER = True     # Активація вбудованих фільтрів XSS у браузерах
SECURE_CONTENT_TYPE_NOSNIFF = True   # Заборона браузерам вгадувати MIME-типи файлів

# 5. ASSET MANAGEMENT (STATIC & MEDIA)
# ------------------------------------------------------------------------------
# Шляхи до папок, де веб-сервер (Nginx/Apache) буде збирати та обслуговувати контент.
# Перед деплоєм обов'язково виконайте: python manage.py collectstatic
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_ROOT = BASE_DIR / 'media'

# 6. EMAIL INFRASTRUCTURE
# ------------------------------------------------------------------------------
# Налаштування реальної поштової служби через SMTP для взаємодії з користувачами.
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# 7. LOGGING SYSTEM
# ------------------------------------------------------------------------------
# Журналювання помилок у файл на сервері для подальшого аудиту.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'ERROR',
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'production_errors.log'),
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'ERROR',
            'propagate': True,
        },
    },
}