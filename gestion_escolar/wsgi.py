# -*- coding: utf-8 -*-
"""
Configuracion WSGI para el proyecto Wass Planning.
Este archivo expone la interfaz para que los servidores web se comuniquen
con la aplicacion Django.
"""

import os
from django.core.wsgi import get_wsgi_application

# Establece el modulo de configuracion por defecto
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_escolar.settings')

# Crea la aplicacion WSGI que sera utilizada por el servidor
application = get_wsgi_application()