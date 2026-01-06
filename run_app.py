# -*- coding: utf-8 -*-
import os
import sys
import webbrowser
import threading
import time

# Asegurar que Django use nuestro archivo de settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_escolar.settings')

import django
django.setup()

from django.core.management import execute_from_command_line

def start_django():
    """Ejecuta el servidor de Django."""
    try:
        # Aplicar migraciones automaticamente por si la DB no existe
        execute_from_command_line([sys.argv[0], 'migrate', '--noinput'])
        # Iniciar servidor en el puerto 8000
        execute_from_command_line([sys.argv[0], 'runserver', '127.0.0.1:8000', '--noreload'])
    except Exception as e:
        print(f"Error al iniciar el servidor: {e}")

def open_browser():
    """Espera a que el servidor este listo y abre el navegador."""
    time.sleep(3)
    webbrowser.open("http://127.0.0.1:8000/")

if __name__ == "__main__":
    # 1. Hilo para el servidor
    server_thread = threading.Thread(target=start_django)
    server_thread.daemon = True
    server_thread.start()

    # 2. Abrir el navegador
    open_browser()

    # Mantener el programa vivo
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        sys.exit(0)