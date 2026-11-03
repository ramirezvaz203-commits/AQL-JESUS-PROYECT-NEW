"""
=============================================================================
NIDEC MOTORES REYNOSA - SISTEMA DE CONTROL DE CALIDAD AQL
Configuración ASGI para Despliegue en Servidores Asíncronos (Uvicorn/Daphne)
Expone el objeto invocable `application` a nivel de módulo.
=============================================================================
"""

import os

from django.core.asgi import get_asgi_application

# Establece el módulo de configuración predeterminado del proyecto Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nidec_aql_web.settings')

# Instancia principal de la aplicación ASGI para el servidor asíncrono
application = get_asgi_application()
