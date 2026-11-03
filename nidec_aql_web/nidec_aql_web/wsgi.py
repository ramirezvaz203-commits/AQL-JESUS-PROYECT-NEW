"""
=============================================================================
NIDEC MOTORES REYNOSA - SISTEMA DE CONTROL DE CALIDAD AQL
Configuración WSGI para Despliegue en Servidores Síncronos (Waitress/Gunicorn/IIS)
Expone el objeto invocable `application` a nivel de módulo.
=============================================================================
"""

import os

from django.core.wsgi import get_wsgi_application

# Establece el módulo de configuración predeterminado del proyecto Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nidec_aql_web.settings')

# Instancia principal de la aplicación WSGI para el servidor web
application = get_wsgi_application()
