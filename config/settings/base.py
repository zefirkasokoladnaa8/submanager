import os
from pathlib import Path
from dotenv import load_dotenv

# ==============================================================================
# 1. CORE PATHS CONFIGURATION
# ==============================================================================
# BASE_DIR вказує на кореневу папку проєкту. Оскільки файл знаходиться у 
# config/settings/, ми піднімаємось на три рівні вгору.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ==============================================================================
# 2. SECRET INFORMATION & ENVIRONMENT VARIABLES
# ==============================================================================
# Завантаження чутливих даних із файлу .env. Це забезпечує безпеку секретних 
# ключів та паролів, запобігаючи їх потраплянню у Git.
load_dotenv(BASE_DIR / '.env')

# SECURITY WARNING: тримайте цей ключ у суворій таємниці!
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')

# Режим налагодження керується виключно через змінні оточення.
# У продакшн-середовищі завжди має бути False.
DEBUG = os.environ.get('DJANGO_DEBUG', 'False') == 'True'

# ==============================================================================
# 3. APPLICATION DEFINITION
# ==============================================================================
# Розподіл на системні та локальні додатки для кращої читабельності структури.
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

LOCAL_APPS = [
    'subscriptions', # Основний модуль управління підписками
]

INSTALLED_APPS = DJANGO_APPS + LOCAL_APPS

# ==============================================================================
# 4. MIDDLEWARE & SECURITY
# ==============================================================================
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

# ==============================================================================
# 5. TEMPLATES CONFIGURATION
# ==============================================================================
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # Шлях до глобальної папки шаблонів у корені проєкту
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# ==============================================================================
# 6. PASSWORD VALIDATION & AUTHENTICATION
# ==============================================================================
# Стандартні валідатори для забезпечення безпеки паролів користувачів.
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Налаштування перенаправлень після входу/виходу
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'home'

# ==============================================================================
# 7. INTERNATIONALIZATION & LOCALIZATION
# ==============================================================================
# Налаштування мови та часового поясу для України
LANGUAGE_CODE = 'uk'
TIME_ZONE = 'Europe/Kyiv'
USE_I18N = True
USE_TZ = True

# ==============================================================================
# 8. STATIC & MEDIA FILES CONFIGURATION
# ==============================================================================
# Налаштування для обслуговування статичних файлів (CSS, JS, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / "static"]

# ==============================================================================
# 9. DATABASE DEFAULTS
# ==============================================================================
# Тип первинного ключа для моделей за замовчуванням
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'