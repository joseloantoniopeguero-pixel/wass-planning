# -*- coding: utf-8 -*-
import csv
import io
import openpyxl
import datetime
from datetime import datetime as dt_mod

from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html
from django.http import HttpResponse
from django.db.models import Q, Sum, Count

# Librerías para Exportación (Excel y PDF)
from openpyxl.styles import Font, Alignment, PatternFill
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

from .models import (Aula, Grupo, Materia, TemaMateria, Profesor, 
                     CargaAcademica, Clase, PeriodoNoLectivo, Proyecto)

# =============================================================================
# 1. CONFIGURACIÓN DE INTERFAZ Y CABECERA
# =============================================================================

admin.site.site_header = format_html(
    '{} <a href="{}" style="background:#264b5d; color:white; padding:5px 12px; border-radius:5px; font-size:13px; margin-left:20px; text-decoration:none; font-weight:bold;">{}</a>'
    ' <a href="{}" style="background:#b21f1f; color:white; padding:5px 12px; border-radius:5px; font-size:13px; margin-left:10px; text-decoration:none; font-weight:bold;">{}</a>',
    'Wass Planning Admin',
    '/calendario-global/',
    '📅 VER CALENDARIO GENERAL',
    '/gestion-datos/',
    '📊 GESTIÓN DE DATOS'
)
admin.site.site_title = "Panel Wass Planning"
admin.site.index_title = "Gestión Académica"

# =============================================================================
# 2. BLOQUE DE ACCIONES MASIVAS (LÓGICA TÉCNICA)
# =============================================================================

def confirmar_clases_masivo(modeladmin, request, queryset):
    """✔️ Cambia el estado de las clases seleccionadas a CONFIRMADA"""
    queryset.update(estado='CONFIRMADA')
    modeladmin.message_user(request, "✅ Sesiones confirmadas correctamente.")
confirmar_clases_masivo.short_description = "✔️ CONFIRMAR seleccionados"

def duplicar_clases_accion(modeladmin, request, queryset):
    """👯 Duplica los registros seleccionados devolviéndolos a estado PENDIENTE"""
    for objeto in queryset:
        objeto.pk = None  
        objeto.estado = 'PENDIENTE'
        objeto.save()
    modeladmin.message_user(request, f"👯 Se han duplicado {queryset.count()} registros.")
duplicar_clases_accion.short_description = "👯 DUPLICAR seleccionados"

def accion_generar_planning(modeladmin, request, queryset):
    """🚀 Envía las Cargas seleccionadas al Motor de Generación."""
    request.session['cargas_ids'] = list(queryset.values_list('id', flat=True))
    return redirect('procesar_generacion_planning')
accion_generar_planning.short_description = "🚀 GENERAR Planning para seleccionados"

def exportar_a_excel(modeladmin, request, queryset):
    """
    EXPORTACIÓN TÉCNICA V5.1:
    - Corregida indentación para evitar SyntaxError.
    - Exporta el PLANNING completo (clases) si se selecciona un PROYECTO.
    """
    import datetime as dt_mod_local
    wb = openpyxl.Workbook()
    ws = wb.active
    model_name = modeladmin.model._meta.model_name
    
    header_style = PatternFill(start_color="1A2A6C", end_color="1A2A6C", fill_type="solid")
    font_style = Font(bold=True, color="FFFFFF")

    # --- CASO ESPECIAL: EXPORTAR PLANNING DESDE PROYECTO ---
    if model_name == 'proyecto':
        ws.title = "Planning_Completo"
        headers = ['PROYECTO', 'FECHA', 'HORA_INICIO', 'HORA_FIN', 'MATERIA', 'TEMA', 'AULA', 'ENCARGADO', 'ESTADO']
        ws.append(headers)
        
        # Filtramos clases que pertenecen a los proyectos marcados
        clases = Clase.objects.filter(proyecto__in=queryset).select_related(
            'proyecto', 'tema_materia__materia', 'aula'
        ).order_by('proyecto__nombre', 'fecha', 'hora_inicio')
        
        for c in clases:
            ws.append([
                str(c.proyecto.nombre),
                c.fecha.strftime('%Y-%m-%d'),
                c.hora_inicio.strftime('%H:%M'),
                c.hora_fin.strftime('%H:%M'),
                c.tema_materia.materia.nombre if c.tema_materia else "N/A",
                c.tema_materia.nombre if c.tema_materia else "N/A",
                c.aula.nombre if c.aula else "Sin Aula",
                c.encargado or "Sin Asignar",
                c.estado
            ])

    # --- CASO: TEMAS DE MATERIA ---
    elif model_name == 'temamateria':
        ws.title = "Temas"
        headers = ['ID_MATERIA', 'MATERIA', 'ID_TEMA', 'ORDEN', 'TEMA', 'HORAS', 'ACTIVO']
        ws.append(headers)
        for obj in queryset.select_related('materia'):
            ws.append([obj.materia.id, obj.materia.nombre, obj.id, obj.orden, obj.nombre, obj.duracion_horas, "1" if obj.activo else "0"])

    # --- CASO: CLASES ---
    elif model_name == 'clase':
        ws.title = "Clases"
        headers = ['ID_CLASE', 'PROYECTO', 'FECHA', 'HORA', 'MATERIA', 'TEMA', 'AULA', 'ENCARGADO']
        ws.append(headers)
        for obj in queryset.select_related('proyecto', 'tema_materia__materia', 'aula'):
            ws.append([
                obj.id, 
                str(obj.proyecto), 
                obj.fecha.strftime('%Y-%m-%d'),
                obj.hora_inicio.strftime('%H:%M'), 
                obj.tema_materia.materia.nombre if obj.tema_materia else "",
                obj.tema_materia.nombre if obj.tema_materia else "",
                obj.aula.nombre if obj.aula else "", 
                obj.encargado
            ])
            
    # --- CASO GENÉRICO (Fallback) ---
    else:
        ws.title = f"Data_{model_name}"
        fields = [f.name for f in modeladmin.model._meta.fields]
        ws.append([f.upper() for f in fields])
        for obj in queryset:
            row = []
            for f in fields:
                val = getattr(obj, f)
                if hasattr(val, 'id'): 
                    val = val.id
                elif isinstance(val, bool): 
                    val = "1" if val else "0"
                row.append(str(val) if val is not None else "")
            ws.append(row)

    # Estilo de cabecera
    for cell in ws[1]:
        cell.fill = header_style
        cell.font = font_style
        cell.alignment = Alignment(horizontal="center")

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    fecha_hoy = dt_mod_local.datetime.now().strftime('%Y%m%d_%H%M')
    filename = f"Wass_Export_{model_name}_{fecha_hoy}.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response
ACCIONES_BASE = [exportar_a_excel]

# =============================================================================
# 3. REGISTRO DE MODELOS Y COMPONENTES VISUALES
# =============================================================================

class TemaMateriaInline(admin.TabularInline):
    model = TemaMateria
    extra = 1
    fields = ('orden', 'nombre', 'duracion_horas', 'activo')

@admin.register(Materia)
class MateriaAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'resumen_temas', 'conteo_profesores', 'total_horas')
    ordering = ('nombre',)
    search_fields = ('nombre', 'temas__nombre')
    inlines = [TemaMateriaInline]
    actions = ACCIONES_BASE

    def resumen_temas(self, obj):
        count = obj.temas.count()
        url = reverse('admin:planning_temamateria_changelist') + f'?materia__id__exact={obj.id}'
        return format_html('<a href="{}" style="font-weight:bold;">📚 {} Temas</a>', url, count)
    resumen_temas.short_description = "Contenido"
    resumen_temas.admin_order_field = 'temas'

    def total_horas(self, obj):
        total = obj.temas.aggregate(Sum('duracion_horas'))['duracion_horas__sum'] or 0
        return f"{total} hrs"
    total_horas.short_description = "Carga Total"
    total_horas.admin_order_field = 'temas__duracion_horas'

    def conteo_profesores(self, obj):
        return obj.profesores.count()
    conteo_profesores.short_description = "Nº Profes"

@admin.register(Proyecto)
class ProyectoAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre_enlace', 'fecha_inicio', 'fecha_fin', 'estado_configuracion')
    ordering = ('nombre',)
    search_fields = ('nombre', 'descripcion')
    list_filter = ('manana_activo', 'tarde_activo')
    actions = ACCIONES_BASE

    def nombre_enlace(self, obj):
        url = reverse('admin:planning_clase_changelist') + f'?proyecto__id__exact={obj.id}'
        return format_html('<a href="{}" style="font-weight:bold; color:#264b5d;">{}</a>', url, obj.nombre)
    nombre_enlace.short_description = "Nombre (Ver Clases)"
    nombre_enlace.admin_order_field = 'nombre'

    def estado_configuracion(self, obj):
        dias = [d for d, val in [('L', obj.lunes), ('M', obj.martes), ('X', obj.miercoles), ('J', obj.jueves), ('V', obj.viernes)] if val]
        return f"📅 {', '.join(dias)}"
    estado_configuracion.short_description = "Días Hábiles"

@admin.register(Aula)
class AulaAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'capacidad', 'activa')
    list_editable = ('nombre', 'capacidad', 'activa')
    list_filter = ('activa', 'capacidad')
    search_fields = ('nombre',)
    actions = ACCIONES_BASE

@admin.register(Grupo)
class GrupoAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'cantidad_alumnos', 'email')
    list_editable = ('nombre', 'cantidad_alumnos', 'email')
    search_fields = ('nombre', 'email')
    actions = ACCIONES_BASE

@admin.register(TemaMateria)
class TemaMateriaAdmin(admin.ModelAdmin):
    list_display = ('id', 'orden', 'nombre', 'materia', 'duracion_horas', 'activo')
    list_editable = ('orden', 'nombre', 'duracion_horas', 'activo')
    list_filter = ('materia', 'activo')
    search_fields = ('nombre', 'materia__nombre')
    actions = ACCIONES_BASE

@admin.register(Profesor)
class ProfesorAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'usuario', 'materias_asignadas')
    filter_horizontal = ('materias',)
    search_fields = ('nombre', 'usuario__email', 'materias__nombre')
    actions = ACCIONES_BASE

    def materias_asignadas(self, obj):
        return ", ".join([m.nombre for m in obj.materias.all()])

@admin.register(CargaAcademica)
class CargaAcademicaAdmin(admin.ModelAdmin):
    list_display = ('id', 'mostrar_grupos', 'mostrar_materias')
    filter_horizontal = ('grupos', 'materias')
    actions = ACCIONES_BASE + [accion_generar_planning]

    def mostrar_grupos(self, obj):
        return ", ".join([g.nombre for g in obj.grupos.all()])
    
    def mostrar_materias(self, obj):
        return ", ".join([m.nombre for m in obj.materias.all()])

@admin.register(Clase)
class ClaseAdmin(admin.ModelAdmin):
    list_display = ('id', 'horario_compacto', 'actividad_compacta', 'aula', 'grupos_compactos', 'info_compacta')
    list_editable = ('aula',)
    list_filter = ('proyecto', 'estado', 'fecha', 'tema_materia__materia', 'aula', 'encargado') 
    list_select_related = ('proyecto', 'aula', 'tema_materia__materia', 'carga', 'grupo_especifico')
    search_fields = ('proyecto__nombre', 'carga__grupos__nombre', 'tema_materia__nombre', 'tema_materia__materia__nombre', 'aula__nombre', 'encargado')
    actions = ACCIONES_BASE + [confirmar_clases_masivo, duplicar_clases_accion]

    def horario_compacto(self, obj):
        return format_html('<b>{}</b><br><small>{}</small>', obj.fecha.strftime('%d/%m'), obj.hora_inicio.strftime('%H:%M'))
    horario_compacto.short_description = 'Fecha/Hora'
    horario_compacto.admin_order_field = 'fecha'

    def actividad_compacta(self, obj):
        materia = obj.tema_materia.materia.nombre if obj.tema_materia and obj.tema_materia.materia else "N/A"
        tema = obj.tema_materia.nombre if obj.tema_materia else "-"
        return format_html('<b>{}</b><br><small>{}</small>', materia, tema)
    actividad_compacta.short_description = 'Materia/Tema'
    actividad_compacta.admin_order_field = 'tema_materia__materia__nombre'

    def grupos_compactos(self, obj):
        if obj.grupo_especifico:
            return format_html('<span style="color:#d35400; font-weight:bold;">👤 {} (T)</span>', obj.grupo_especifico.nombre)
        return ", ".join([g.nombre for g in obj.carga.grupos.all()])
    grupos_compactos.short_description = 'Grupos'
    grupos_compactos.admin_order_field = 'grupo_especifico'

    def info_compacta(self, obj):
        color = '#27ae60' if obj.estado == 'CONFIRMADA' else '#f39c12'
        return format_html('<span style="background:{}; color:white; padding:2px 6px; border-radius:10px; font-size:10px;">{}</span><br><small>👨‍🏫 {}</small>', color, obj.estado, obj.encargado or "S/A")
    info_compacta.short_description = 'Estado/Profe'
    info_compacta.admin_order_field = 'estado'

@admin.register(PeriodoNoLectivo)
class PeriodoNoLectivoAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'fecha_inicio', 'fecha_fin')
    list_editable = ('nombre', 'fecha_inicio', 'fecha_fin')
    actions = ACCIONES_BASE