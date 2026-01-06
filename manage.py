#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Utilidad de linea de comandos de Django para tareas administrativas.
Este archivo es el punto de entrada para ejecutar el servidor, realizar 
migraciones y gestionar la base de datos de Wass Planning.
"""
import os
import sys

def main():
    """Ejecuta las tareas administrativas del sistema."""
    
    # Establece el modulo de configuracion por defecto para el proyecto
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_escolar.settings')
    
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "No se pudo importar Django. Estas seguro de que esta instalado y "
            "disponible en tu variable de entorno PYTHONPATH? Olvidaste "
            "activar tu entorno virtual?"
        ) from exc
        
    # Ejecuta los comandos recibidos por consola (sys.argv)
    execute_from_command_line(sys.argv)

if __name__ == '__main__':
    main()