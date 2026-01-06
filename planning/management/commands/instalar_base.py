# -*- coding: utf-8 -*-
from django.core.management.base import BaseCommand
from planning.models import Aula, Grupo, Materia, TemaMateria

class Command(BaseCommand):
    help = 'Instala los datos base (Aulas, Grupos y Materias) en un sistema limpio'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('--- Iniciando Instalación de Datos Base ---'))

        # 1. INSTALAR AULAS
        aulas_datos = [
            {'nombre': 'Anfiteatro A', 'capacidad': 100, 'es_anfiteatro': True},
            {'nombre': 'Sala 201', 'capacidad': 30, 'es_anfiteatro': False},
            {'nombre': 'Laboratorio 1', 'capacidad': 20, 'es_anfiteatro': False},
        ]
        for data in aulas_datos:
            aula, created = Aula.objects.get_or_create(nombre=data['nombre'], defaults=data)
            if created:
                self.stdout.write(f"✅ Aula creada: {aula.nombre}")

        # 2. INSTALAR GRUPOS
        grupos_datos = [
            {'nombre': 'MED-2025-A', 'cantidad_alumnos': 45, 'email': 'grupo_a@univ.com'},
            {'nombre': 'MED-2025-B', 'cantidad_alumnos': 40, 'email': 'grupo_b@univ.com'},
        ]
        for data in grupos_datos:
            grupo, created = Grupo.objects.get_or_create(nombre=data['nombre'], defaults=data)
            if created:
                self.stdout.write(f"✅ Grupo creado: {grupo.nombre}")

        # 3. INSTALAR MATERIAS Y TEMAS
        # Ejemplo: Materia de Inmunología
        materia, created = Materia.objects.get_or_create(nombre="UE Systeme immunitaire")
        if created:
            self.stdout.write(f"✅ Materia creada: {materia.nombre}")
            
            # Crear sus temas automáticamente en orden
            temas = [
                {'orden': '01', 'nombre': 'Introducción a la Inmunidad', 'duracion_horas': 2},
                {'orden': '02', 'nombre': 'Células del Sistema Inmune', 'duracion_horas': 2},
                {'orden': '03', 'nombre': 'Antígenos y Anticuerpos', 'duracion_horas': 2},
            ]
            for t_data in temas:
                TemaMateria.objects.create(
                    materia=materia,
                    orden=t_data['orden'],
                    nombre=t_data['nombre'],
                    duracion_horas=t_data['duracion_horas']
                )
                self.stdout.write(f"   -> Tema añadido: {t_data['nombre']}")

        self.stdout.write(self.style.SUCCESS('--- Instalación Completada con Éxito ---'))