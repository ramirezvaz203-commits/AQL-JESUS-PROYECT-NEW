"""
=============================================================================
NIDEC MOTORES REYNOSA - SISTEMA DE CONTROL DE CALIDAD AQL
Configuración Global del Proyecto Django (settings.py)
=============================================================================
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. RUTAS DEL SISTEMA (BASE_DIR)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 2. SEGURIDAD Y DEPURACIÓN (DEBUG, SECRET_KEY, HOSTS)
# ---------------------------------------------------------------------------
SECRET_KEY = os.getenv(
    'DJANGO_SECRET_KEY',
    'django-insecure-46sz1*s2*5fu-*afkjr4l90hggw8y&f)19&538%0ta%e!3)k!w'
)

DEBUG = os.getenv('DJANGO_DEBUG', 'True').lower() in ('true', '1', 't')

ALLOWED_HOSTS = [host.strip() for host in os.getenv('DJANGO_ALLOWED_HOSTS', '*').split(',') if host.strip()]


# ---------------------------------------------------------------------------
# 3. APLICACIONES INSTALADAS (INSTALLED_APPS)
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    # Aplicaciones Core de Django
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Aplicaciones Modulares Nidec AQL
    'main.apps.AppMainConfig',
    'recepcion.apps.RecepcionConfig',
    'listado_inspeccion.apps.ListadoInspeccionConfig',
    'adm_numeros.apps.AdmNumerosConfig',
    'reportes.apps.ReportesConfig',
    'herramientas.apps.HerramientasConfig',
]


# ---------------------------------------------------------------------------
# 4. MIDDLEWARE
# ---------------------------------------------------------------------------
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


# ---------------------------------------------------------------------------
# 5. ENRUTAMIENTO Y DESPLIEGUE (URLS, WSGI, ASGI)
# ---------------------------------------------------------------------------
ROOT_URLCONF = 'nidec_aql_web.urls'
WSGI_APPLICATION = 'nidec_aql_web.wsgi.application'
ASGI_APPLICATION = 'nidec_aql_web.asgi.application'


# ---------------------------------------------------------------------------
# 6. MOTOR DE PLANTILLAS (TEMPLATES)
# ---------------------------------------------------------------------------
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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


# ---------------------------------------------------------------------------
# 7. BASE DE DATOS (MySQL - programa_aql)
# ---------------------------------------------------------------------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DB_NAME', 'programa_aql'),
        'USER': os.getenv('DB_USER', 'root'),
        'PASSWORD': os.getenv('DB_PASSWORD', ''),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', '3306'),
        'OPTIONS': {
            'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
        }
    }
}

# Compatibilidad de características MySQL para versiones existentes
try:
    from django.db.backends.mysql.features import DatabaseFeatures
    DatabaseFeatures.minimum_database_version = (8, 0, 0)
    DatabaseFeatures.can_return_columns_from_insert = False
    DatabaseFeatures.can_return_rows_from_bulk_insert = False
except ImportError:
    pass


# ---------------------------------------------------------------------------
# 8. VALIDACIÓN DE CONTRASEÑAS
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ---------------------------------------------------------------------------
# 9. INTERNACIONALIZACIÓN Y HORARIOS
# ---------------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'
# Se mantiene TIME_ZONE='UTC' para compatibilidad con consultas SQL de MariaDB sin tablas tz cargadas;
# la hora operativa mostrada al usuario se convierte explícitamente a LOCAL_TIME_ZONE.
TIME_ZONE = 'UTC'
LOCAL_TIME_ZONE = 'America/Monterrey'
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# 10. ARCHIVOS ESTÁTICOS (CSS, JS, IMÁGENES)
# ---------------------------------------------------------------------------
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'


# ---------------------------------------------------------------------------
# 11. COMUNICACIÓN Y SERVICIOS EXTERNOS (EMAIL, IMPRESORA, PLANOS PDF)
# ---------------------------------------------------------------------------
import django

_email_host = os.getenv('EMAIL_HOST', 'smtp.office365.com')
_email_port = int(os.getenv('EMAIL_PORT', '587'))
_email_user = os.getenv('EMAIL_HOST_USER', '')
_email_password = os.getenv('EMAIL_HOST_PASSWORD', '')
_email_use_tls = os.getenv('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 't')
_email_use_ssl = os.getenv('EMAIL_USE_SSL', 'False').lower() in ('true', '1', 't')
_email_backend = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.smtp.EmailBackend'
    if _email_host else 'django.core.mail.backends.console.EmailBackend'
)

if django.VERSION >= (6, 0):
    if _email_host:
        MAILERS = {
            'default': {
                'BACKEND': _email_backend,
                'HOST': _email_host,
                'PORT': _email_port,
                'USER': _email_user,
                'PASSWORD': _email_password,
                'USE_TLS': _email_use_tls,
                'USE_SSL': _email_use_ssl,
            },
        }
    else:
        MAILERS = {
            'default': {
                'BACKEND': _email_backend,
            },
        }
else:
    EMAIL_BACKEND = _email_backend
    EMAIL_HOST = _email_host
    EMAIL_PORT = _email_port
    EMAIL_HOST_USER = _email_user
    EMAIL_HOST_PASSWORD = _email_password
    EMAIL_USE_TLS = _email_use_tls
    EMAIL_USE_SSL = _email_use_ssl

DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    _email_user or 'JesusAntonio.RamirezV@nidec-motor.com'
)

DOMINIOS_CORREO_PERMITIDOS = tuple(
    d.strip().lower()
    for d in os.getenv('EMAIL_ALLOWED_DOMAINS', 'nidec-motor.com,nidec-ga.com').split(',')
    if d.strip()
)

# Servidor o carpeta de dibujos de ingeniería (planos PDF)
RUTA_DIBUJOS = os.getenv(
    'RUTA_DIBUJOS',
    r'\\daluseqxvpfs01\Quality_Site\FRONTPAGE\CALIDAD\EspecificacionesGA\Dibujos'
)

# Impresora Industrial Zebra (ZPL por Socket TCP/IP)
IP_IMPRESORA_ZEBRA = os.getenv('IP_IMPRESORA_ZEBRA', '10.112.137.70')
PUERTO_IMPRESORA_ZEBRA = int(os.getenv('PUERTO_IMPRESORA_ZEBRA', '9100'))
# Tamaño estándar de etiqueta Zebra: '76x50' (76.14 x 50.15 mm, 900x592 dots @ 300 DPI), '80x54', '2.5x1.5', '2x1.25'
TAMANO_ETIQUETA_ZEBRA = os.getenv('TAMANO_ETIQUETA_ZEBRA', '76x50')


# ---------------------------------------------------------------------------
# 12. CONFIGURACIÓN PREDETERMINADA DE MODELOS
# ---------------------------------------------------------------------------
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ---------------------------------------------------------------------------
# 13. AUTENTICACIÓN Y SESIONES NATIVAS (django_session & auth)
# ---------------------------------------------------------------------------
LOGIN_URL = 'main:login'
LOGIN_REDIRECT_URL = 'main:index'
LOGOUT_REDIRECT_URL = 'main:login'

# Caducidad de sesión por turno industrial (8 horas)
SESSION_COOKIE_AGE = 28800
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = True
