# -*- coding: utf-8 -*-
from pathlib import Path
import os
import sys

# =============================================================================
# 1. CONFIGURACIÓN DE RUTAS (DESARROLLO Y EJECUTABLE)
# =============================================================================
# Ajuste para que PyInstaller encuentre los recursos dentro del paquete .exe
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

# =============================================================================
# 2. CONFIGURACIÓN DE SEGURIDAD CORE
# =============================================================================
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-cambiar-esto-por-una-clave-segura-en-produccion')

DEBUG = os.environ.get('DJANGO_DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', '*').split(',')

# =============================================================================
# 3. DEFINICIÓN DE APLICACIONES
# =============================================================================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Aplicaciones del Proyecto
    'planning',
    # Extensiones de Terceros
    'admin_reorder',
]

# =============================================================================
# 4. MIDDLEWARE (ORDEN CRÍTICO)
# =============================================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware', 
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'admin_reorder.middleware.ModelAdminReorder',
]

# =============================================================================
# 5. RUTAS Y APLICACIÓN WSGI
# =============================================================================
ROOT_URLCONF = 'gestion_escolar.urls'

WSGI_APPLICATION = 'gestion_escolar.wsgi.application'

# =============================================================================
# 6. CONFIGURACIÓN DE PLANTILLAS (TEMPLATES)
# =============================================================================
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'planning' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# =============================================================================
# 7. BASE DE DATOS (HÍBRIDA: LOCAL / NUBE)
# =============================================================================
import dj_database_url

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

db_from_env = dj_database_url.config(conn_max_age=600)
if db_from_env:
    DATABASES['default'].update(db_from_env)

# =============================================================================
# 8. VALIDACIÓN DE CONTRASEÑAS
# =============================================================================
AUTH_PASSWORD_VALIDATORS = [
    { 'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator' },
]

# =============================================================================
# 9. INTERNACIONALIZACIÓN Y LOCALIZACIÓN
# =============================================================================
LANGUAGE_CODE = 'es' 

LANGUAGES = [
    ('es', 'Spanish'),
    ('en', 'English'),
    ('fr', 'French'),
]

TIME_ZONE = 'Europe/Paris'

USE_I18N = True
USE_L10N = True
USE_TZ = True

# =============================================================================
# 10. ARCHIVOS ESTÁTICOS Y REDIRECCIONES
# =============================================================================
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'
# =============================================================================
# 11. PERSONALIZACIÓN DEL MENÚ ADMINISTRATIVO (ADMIN REORDER)
# =============================================================================
ADMIN_REORDER = (
    {
        'app': 'auth', 
        'label': 'Autenticacion y Autorizacion', 
        'models': ('auth.Group', 'auth.User')
    },
    {
        'app': 'planning', 
        'label': 'Recursos', 
        'models': (
            'planning.Grupo',
            'planning.Materia',
            'planning.Profesor',
            'planning.Aula',
        )
    },
    {
        'app': 'planning',
        'label': 'Carga Academica',
        'models': ('planning.CargaAcademica',)
    },
    {
        'app': 'planning',
        'label': 'Planning',
        'models': (
            'planning.Proyecto',
            'planning.Clase',
            'planning.PeriodoNoLectivo',
        )
    },
)

# =============================================================================
# 12. CONFIGURACIÓN DE COMUNICACIONES (EMAIL)
# =============================================================================
# Técnica de consola para pruebas (los correos se ven en la terminal)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'Wass Planning <noreply@wassplanning.com>'