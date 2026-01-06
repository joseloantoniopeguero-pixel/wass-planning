# -*- coding: utf-8 -*-
from django.db import models
from django.contrib.auth.models import User

# =============================================================================
# MODELO PROYECTO (ADN DEL PLANNING)
# =============================================================================
class Proyecto(models.Model):
    nombre = models.CharField(max_length=200, unique=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    descripcion = models.TextField(blank=True, null=True)

    # --- Configuracion de Limites (ADN para el Radar) ---
    fecha_inicio = models.DateField(null=True, blank=True, verbose_name="Fecha de Inicio del Proyecto")
    fecha_fin = models.DateField(null=True, blank=True, verbose_name="Fecha de Fin del Proyecto")
    
    # Dias permitidos en este proyecto (Leyes de tiempo)
    lunes = models.BooleanField(default=True)
    martes = models.BooleanField(default=True)
    miercoles = models.BooleanField(default=True)
    jueves = models.BooleanField(default=True)
    viernes = models.BooleanField(default=True)
    
    # Configuracion de Franja Manana
    manana_activo = models.BooleanField(default=True, verbose_name="Activar bloque manana")
    manana_inicio = models.TimeField(null=True, blank=True)
    manana_fin = models.TimeField(null=True, blank=True)
    
    # Configuracion de Franja Tarde
    tarde_activo = models.BooleanField(default=True, verbose_name="Activar bloque tarde")
    tarde_inicio = models.TimeField(null=True, blank=True)
    tarde_fin = models.TimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.nombre}"

    class Meta:
        verbose_name = "Proyecto"
        verbose_name_plural = "Proyectos"

# =============================================================================
# RESTO DE MODELOS DEL SISTEMA
# =============================================================================

class PeriodoNoLectivo(models.Model):
    nombre = models.CharField(max_length=100)
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    
    def __str__(self): 
        return f"{self.nombre} ({self.fecha_inicio})"

class Aula(models.Model):
    nombre = models.CharField(max_length=100, verbose_name="Nombre/Codigo del Aula")
    capacidad = models.PositiveIntegerField(default=30)
    # CAMBIO: Agregamos este campo para mantenimiento
    activa = models.BooleanField(default=True, verbose_name="Operativa?", help_text="Desmarcar si el aula esta en mantenimiento o no disponible.")

    def __str__(self):
        estado = "" if self.activa else " (MANTENIMIENTO)"
        return f"{self.nombre} - Cap: {self.capacidad}{estado}"

class Grupo(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    cantidad_alumnos = models.IntegerField(default=0)
    email = models.EmailField(max_length=255, blank=True, null=True) 
    
    def __str__(self): 
        return self.nombre

class Materia(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    
    def __str__(self): 
        return self.nombre

class TemaMateria(models.Model):
    materia = models.ForeignKey(Materia, on_delete=models.CASCADE, related_name='temas')
    nombre = models.CharField(max_length=255)
    orden = models.PositiveIntegerField(default=0, verbose_name="Codigo de Orden")
    duracion_horas = models.PositiveIntegerField(default=2)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['orden', 'nombre']

    def __str__(self):
        return f"{self.nombre} ({self.duracion_horas}h) - {self.materia.nombre}"

class Profesor(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    usuario = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    materias = models.ManyToManyField(Materia, related_name='profesores', blank=True)
    
    def __str__(self): 
        return self.nombre

class CargaAcademica(models.Model):
    materias = models.ManyToManyField(Materia)
    grupos = models.ManyToManyField(Grupo, related_name='cargas') 
    
    def __str__(self):
        nombres = ", ".join([g.nombre for g in self.grupos.all()])
        return f"{nombres if nombres else 'Sin Grupos'}"

class Clase(models.Model):
    ESTADOS = [('PENDIENTE', 'Pendiente'), ('CONFIRMADA', 'Confirmada')]
    proyecto = models.ForeignKey(Proyecto, on_delete=models.CASCADE, related_name='clases', null=True, blank=True)
    carga = models.ForeignKey(CargaAcademica, on_delete=models.CASCADE)
    
    # --- NUEVO: Identificador de Modo Tutorial ---
    # Si tiene valor: La clase es exclusiva para este grupo.
    # Si es Null: La clase es para TODOS los grupos de la carga (Magistral).
    grupo_especifico = models.ForeignKey(Grupo, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Grupo Especifico (Si aplica)")
    
    aula = models.ForeignKey(Aula, on_delete=models.SET_NULL, null=True, blank=True)
    tema_materia = models.ForeignKey(TemaMateria, on_delete=models.SET_NULL, null=True, blank=True)
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    encargado = models.CharField(max_length=100, blank=True, null=True)
    email_encargado = models.EmailField(max_length=100, blank=True, null=True)
    telefono_encargado = models.CharField(max_length=25, blank=True, null=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PENDIENTE')
    comentarios = models.TextField(blank=True, null=True, verbose_name="Comentarios del Profesor")

    def __str__(self):
        if self.grupo_especifico:
            # Visualización clara para clases separadas
            return f"{self.fecha} - {self.grupo_especifico.nombre} (Separado)"
        else:
            # Lógica original para clases magistrales
            try:
                nombres_grupos = ", ".join([g.nombre for g in self.carga.grupos.all()])
            except:
                nombres_grupos = "Sin asignar"
            return f"{self.fecha} - {nombres_grupos}"