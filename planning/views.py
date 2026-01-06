# -*- coding: utf-8 -*-
import datetime
import calendar
import csv
import json
import random
import io
from datetime import timedelta, time

from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse  # <--- IMPORTANTE: Asegura que esta línea esté aquí
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.db.models import Sum, Min, Max, Q, Count
from django.conf import settings
from django.apps import apps

# Librerías para Exportación Profesional
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

from .models import (Clase, Profesor, Materia, TemaMateria, CargaAcademica, 
                     PeriodoNoLectivo, Aula, Proyecto, Grupo)
from .forms import EdicionClaseForm, GenerarPlanningForm

# =============================================================================
# 1. BLOQUE DE ACCESO Y SESIÓN (PORTAL DE ENTRADA)
# =============================================================================

def acceso_rapido(request):
    """
    Portal de entrada donde se listan las materias que tienen profesores 
    asignados con un usuario activo.
    """
    materias = Materia.objects.filter(
        profesores__usuario__isnull=False
    ).distinct().prefetch_related('profesores')
    
    return render(request, 'acceso_rapido.html', {
        'materias': materias
    })


def entrar_como(request, user_id):
    """
    Permite el acceso rápido simulando el login de un profesor.
    """
    usuario = get_object_or_404(User, id=user_id)
    login(request, usuario, backend='django.contrib.auth.backends.ModelBackend')
    
    return redirect('panel_profesor')


def logout_view(request):
    """
    Cierra la sesión del usuario actual y vuelve al portal de inicio.
    """
    logout(request)
    return redirect('acceso_rapido')


def login_admin_seguro(request):
    """
    Redirección directa y segura al panel de administración de Django.
    """
    return redirect('/admin/')


# =============================================================================
# 2. BLOQUE DE OPERACIONES DOCENTES (PANEL Y EDICIÓN DE CLASES)
# =============================================================================

@login_required
@login_required
def panel_profesor(request):
    """
    PANEL PROFESOR V2.6:
    - Validación de perfil: Si no existe el perfil, redirige o cierra sesión.
    - Evita errores 404 para administradores.
    """
    # Condición: Intentamos encontrar el perfil docente vinculado
    try:
        profesor = Profesor.objects.get(usuario=request.user)
    except Profesor.DoesNotExist:
        # Si no es profesor pero es Admin, lo regresamos a Gestión
        if request.user.is_superuser:
            messages.warning(request, "⚠️ No tienes un perfil de Profesor. Como Admin, has sido redirigido aquí.")
            return redirect('panel_gestion_datos')
        else:
            # Si es un usuario normal sin perfil, cerramos sesión por seguridad
            logout(request)
            messages.error(request, "❌ Acceso denegado: Tu usuario no está registrado como Profesor.")
            return redirect('acceso_rapido')

    # Si la condición se cumple (es profesor), cargamos sus datos
    materias_profe = profesor.materias.all()
    clases = Clase.objects.filter(
        tema_materia__materia__in=materias_profe
    ).distinct().select_related(
        'carga', 'aula', 'tema_materia', 'proyecto'
    ).prefetch_related(
        'carga__grupos'
    ).order_by('fecha', 'hora_inicio')
    
    return render(request, 'panel_profesor.html', {
        'profesor': profesor, 
        'clases': clases
    })
@login_required
def agenda_diaria_profe(request):
    """
    AGENDA MÓVIL V1.1:
    - Validación de perfil integrada para evitar errores 404.
    """
    try:
        profesor = Profesor.objects.get(usuario=request.user)
    except Profesor.DoesNotExist:
        if request.user.is_superuser:
            return redirect('panel_gestion_datos')
        logout(request)
        return redirect('acceso_rapido')

    hoy = datetime.date.today()
    clases_hoy = Clase.objects.filter(
        Q(encargado=profesor.nombre) | Q(tema_materia__materia__profesores=profesor),
        fecha=hoy
    ).select_related('aula', 'tema_materia__materia').order_by('hora_inicio')
    
    return render(request, 'agenda_diaria_profe.html', {
        'clases': clases_hoy,
        'hoy': hoy,
        'profesor': profesor
    })

@login_required
def editar_clase(request, clase_id):
    """
    EDICIÓN DE CLASE v2.3:
    - Corrige la carga de fecha en el formulario.
    - [Avisos Claros]: Informa detalladamente sobre el motivo del choque.
    """
    clase = get_object_or_404(Clase, id=clase_id)
    
    if clase.grupo_especifico:
        total_alumnos = clase.grupo_especifico.cantidad_alumnos
        ids_grupos = [clase.grupo_especifico.id]
    else:
        total_alumnos = clase.carga.grupos.aggregate(Sum('cantidad_alumnos'))['cantidad_alumnos__sum'] or 0
        ids_grupos = list(clase.carga.grupos.values_list('id', flat=True))
    
    if request.method == 'POST':
        form = EdicionClaseForm(request.POST, instance=clase)
        
        if form.is_valid():
            clase_temp = form.save(commit=False)
            f = clase_temp.fecha
            h_ini = clase_temp.hora_inicio
            tema = clase_temp.tema_materia
            
            duracion = tema.duracion_horas if tema else 1
            dt_ini = datetime.datetime.combine(f, h_ini)
            dt_fin = dt_ini + timedelta(hours=duracion)
            h_fin = dt_fin.time()
            
            # --- DETECCIÓN DETALLADA DE CONFLICTOS ---
            
            # 1. Choque de Grupos
            conflicto_grupo = Clase.objects.filter(
                fecha=f, hora_inicio__lt=h_fin, hora_fin__gt=h_ini
            ).filter(
                Q(carga__grupos__id__in=ids_grupos) | Q(grupo_especifico_id__in=ids_grupos)
            ).exclude(id=clase.id).first()
            
            if conflicto_grupo:
                messages.error(request, f"❌ Choque de Grupo: El grupo ya tiene clase de '{conflicto_grupo.tema_materia}' a las {conflicto_grupo.hora_inicio.strftime('%H:%M')}.")
                return redirect('editar_clase', clase_id=clase.id)

            # 2. Choque de Profesor
            conflicto_profe = Clase.objects.filter(
                fecha=f, hora_inicio__lt=h_fin, hora_fin__gt=h_ini, encargado=clase_temp.encargado
            ).exclude(id=clase.id).first()
            
            if conflicto_profe:
                messages.error(request, f"❌ Choque de Profesor: {clase_temp.encargado} ya tiene una clase asignada en ese horario.")
                return redirect('editar_clase', clase_id=clase.id)

            # 3. Disponibilidad de Aula
            aulas_ocupadas = Clase.objects.filter(
                fecha=f, hora_inicio__lt=h_fin, hora_fin__gt=h_ini
            ).exclude(id=clase.id).values_list('aula_id', flat=True)
            
            aula_final = Aula.objects.filter(
                capacidad__gte=total_alumnos, activa=True
            ).exclude(id__in=aulas_ocupadas).order_by('capacidad').first()
            
            if aula_final:
                clase_temp.aula = aula_final
                clase_temp.hora_fin = h_fin
                clase_temp.estado = 'CONFIRMADA'
                clase_temp.save()
                messages.success(request, f"✅ Clase validada con éxito en el aula: {aula_final.nombre}")
                return redirect('panel_profesor')
            else:
                messages.error(request, f"❌ Sin espacio: No hay ninguna aula libre con capacidad para {total_alumnos} personas.")
    else:
        # Se asegura de pasar el formato correcto al inicializar el GET
        form = EdicionClaseForm(instance=clase)
        
    return render(request, 'editar_clase.html', {'form': form, 'clase': clase, 'total_alumnos': total_alumnos})


# =============================================================================
# 3. BLOQUE DE INTELIGENCIA (MOTOR DE GENERACIÓN Y RADAR DE HUECOS)
# =============================================================================

@login_required
def procesar_generacion_planning(request):
    import datetime as dt_mod
    ids = request.session.get('cargas_ids', [])
    
    if request.method == 'POST':
        form = GenerarPlanningForm(request.POST)
        
        if form.is_valid():
            nombre_proy = form.cleaned_data.get('nombre_proyecto')
            f_ini = form.cleaned_data['fecha_inicio']
            f_fin = form.cleaned_data['fecha_fin']
            modo_dist = form.cleaned_data.get('modo_distribucion', 'UNIFICADO')
            
            proyecto_obj, _ = Proyecto.objects.update_or_create(
                nombre=nombre_proy,
                defaults={
                    'fecha_inicio': f_ini, 'fecha_fin': f_fin,
                    'lunes': form.cleaned_data['lunes'], 'martes': form.cleaned_data['martes'],
                    'miercoles': form.cleaned_data['miercoles'], 'jueves': form.cleaned_data['jueves'],
                    'viernes': form.cleaned_data['viernes'],
                    'manana_activo': form.cleaned_data['manana_activo'],
                    'manana_inicio': form.cleaned_data['manana_inicio'],
                    'manana_fin': form.cleaned_data['manana_fin'],
                    'tarde_activo': form.cleaned_data['tarde_activo'],
                    'tarde_inicio': form.cleaned_data['tarde_inicio'],
                    'tarde_fin': form.cleaned_data['tarde_fin'],
                }
            )

            Clase.objects.filter(proyecto=proyecto_obj).delete()
            
            vacaciones_objs = PeriodoNoLectivo.objects.filter(
                Q(fecha_inicio__range=[f_ini, f_fin]) | Q(fecha_fin__range=[f_ini, f_fin])
            )
            fechas_prohibidas = set()
            for v in vacaciones_objs:
                curr_v = v.fecha_inicio
                while curr_v <= v.fecha_fin:
                    fechas_prohibidas.add(curr_v)
                    curr_v += timedelta(days=1)
            
            dias_permitidos = [i for i, d in enumerate(['lunes','martes','miercoles','jueves','viernes']) if form.cleaned_data[d]]
            
            slots_maestros = []
            curr_f = f_ini
            while curr_f <= f_fin:
                if curr_f.weekday() in dias_permitidos and curr_f not in fechas_prohibidas:
                    if proyecto_obj.manana_activo:
                        c = dt_mod.datetime.combine(curr_f, proyecto_obj.manana_inicio)
                        fin_m = dt_mod.datetime.combine(curr_f, proyecto_obj.manana_fin)
                        while c < fin_m:
                            slots_maestros.append({'dt': c, 'limite': fin_m})
                            c += timedelta(minutes=60)
                    if proyecto_obj.tarde_activo:
                        c = dt_mod.datetime.combine(curr_f, proyecto_obj.tarde_inicio)
                        fin_t = dt_mod.datetime.combine(curr_f, proyecto_obj.tarde_fin)
                        while c < fin_t:
                            slots_maestros.append({'dt': c, 'limite': fin_t})
                            c += timedelta(minutes=60)
                curr_f += timedelta(days=1)
            
            if not slots_maestros:
                messages.error(request, "Error crítico: No hay espacios de tiempo definidos en el rango seleccionado.")
                return redirect('panel_gestion_datos')

            cargas_a_procesar = CargaAcademica.objects.filter(id__in=ids)
            clases_creadas = 0
            total_slots = len(slots_maestros)
            detalles_errores = []

            for carga in cargas_a_procesar:
                unidades = []
                if modo_dist == 'UNIFICADO':
                    alumns = carga.grupos.aggregate(Sum('cantidad_alumnos'))['cantidad_alumnos__sum'] or 0
                    ids_g = list(carga.grupos.values_list('id', flat=True))
                    unidades.append({'nombre': str(carga), 'alumnos': alumns, 'ids_grupos': ids_g, 'grupo_ref': None})
                else:
                    for g in carga.grupos.all():
                        unidades.append({'nombre': g.nombre, 'alumnos': g.cantidad_alumnos, 'ids_grupos': [g.id], 'grupo_ref': g})

                for unidad in unidades:
                    temas_plan = list(TemaMateria.objects.filter(
                        materia__in=carga.materias.all(), activo=True
                    ).order_by('orden', 'materia__nombre'))
                    
                    total_temas = len(temas_plan)
                    paso_ideal = max(1, int(total_slots / total_temas)) if total_temas > 0 else 1
                    cursor_slot = 0 
                    
                    for tema in temas_plan:
                        asignado = False
                        razon_fallo = "No hay tiempo suficiente en el calendario"
                        
                        for idx in range(cursor_slot, total_slots):
                            slot = slots_maestros[idx]
                            dt_ini = slot['dt']
                            dt_fin = dt_ini + timedelta(hours=tema.duracion_horas or 1)
                            
                            if dt_fin > slot['limite']: continue

                            grupo_ocupado = Clase.objects.filter(
                                fecha=dt_ini.date(), hora_inicio__lt=dt_fin.time(), hora_fin__gt=dt_ini.time()
                            ).filter(
                                Q(carga__grupos__id__in=unidad['ids_grupos']) | Q(grupo_especifico_id__in=unidad['ids_grupos'])
                            ).exists()
                            
                            if not grupo_ocupado:
                                p_disponibles = tema.materia.profesores.all()
                                p_libre = None
                                for p in p_disponibles:
                                    if not Clase.objects.filter(fecha=dt_ini.date(), hora_inicio__lt=dt_fin.time(), hora_fin__gt=dt_ini.time(), encargado=p.nombre).exists():
                                        p_libre = p
                                        break
                                
                                if not p_libre:
                                    razon_fallo = f"Profesores de {tema.materia.nombre} ocupados"
                                    continue

                                aulas_busy = Clase.objects.filter(
                                    fecha=dt_ini.date(), hora_inicio__lt=dt_fin.time(), hora_fin__gt=dt_ini.time()
                                ).values_list('aula_id', flat=True)

                                aula = Aula.objects.filter(
                                    capacidad__gte=unidad['alumnos'], activa=True
                                ).exclude(id__in=aulas_busy).order_by('capacidad').first()
                                
                                if not aula:
                                    razon_fallo = f"No hay aula libre para {unidad['alumnos']} personas"
                                    continue

                                Clase.objects.create(
                                    proyecto=proyecto_obj, carga=carga, grupo_especifico=unidad['grupo_ref'],
                                    tema_materia=tema, aula=aula, fecha=dt_ini.date(),
                                    hora_inicio=dt_ini.time(), hora_fin=dt_fin.time(),
                                    encargado=p_libre.nombre, estado='PENDIENTE'
                                )
                                clases_creadas += 1
                                cursor_slot = min(idx + paso_ideal, total_slots - 1)
                                asignado = True
                                break
                        
                        if not asignado:
                            detalles_errores.append(f"❌ {unidad['nombre']} | {tema.materia.nombre}: {tema.nombre} -> {razon_fallo}")

            if detalles_errores:
                for err in detalles_errores[:10]:
                    messages.warning(request, err)
                if len(detalles_errores) > 10:
                    messages.error(request, f"...y otros {len(detalles_errores)-10} problemas detectados.")
            
            messages.success(request, f"Motor finalizado. Se han creado {clases_creadas} clases exitosamente.")
            return redirect('calendario_global')
            
    return render(request, 'generar_planning.html', {'form': GenerarPlanningForm(), 'cargas_count': len(ids)})

@login_required
@user_passes_test(lambda u: u.is_superuser)
def tablero_conflictos(request):
    """
    [PUNTO 2] AUDITORÍA V1.0: Detecta colisiones horarias en el planning actual.
    Analiza solapamientos de Profesor, Aula y Grupo.
    """
    clases = Clase.objects.select_related('aula', 'tema_materia__materia', 'carga').all().order_by('fecha', 'hora_inicio')
    conflictos = []
    
    for i, c1 in enumerate(clases):
        for c2 in clases[i+1:]:
            if c1.fecha != c2.fecha: break 
            
            if c1.hora_inicio < c2.hora_fin and c2.hora_inicio < c1.hora_fin:
                motivo = None
                if c1.encargado == c2.encargado and c1.encargado:
                    motivo = f"👨‍🏫 Profesor ocupado: {c1.encargado}"
                elif c1.aula == c2.aula and c1.aula:
                    motivo = f"📍 Aula ocupada: {c1.aula.nombre}"
                else:
                    g1 = set(c1.carga.grupos.all())
                    g2 = set(c2.carga.grupos.all())
                    comunes = g1.intersection(g2)
                    if comunes:
                        motivo = f"👥 Grupo(s) ocupado(s): {', '.join([g.nombre for g in comunes])}"
                
                if motivo:
                    conflictos.append({'c1': c1, 'c2': c2, 'motivo': motivo})
                    
    return render(request, 'tablero_conflictos.html', {'conflictos': conflictos})
@login_required
def api_horarios_disponibles(request):
    """
    RADAR v2.2 (Soporte Aulas Activas + Colaborativo):
    - Filtra estrictamente aulas con 'activo=True'.
    - Prioridad 1: Busca huecos donde el Encargado original está libre.
    - Prioridad 2: Sugiere reemplazos si el encargado está ocupado pero hay colegas libres.
    """
    import datetime as dt_mod
    clase_id = request.GET.get('clase_id')
    if not clase_id:
        return JsonResponse({'opciones': []})
    
    clase_act = get_object_or_404(Clase, id=clase_id)
    proyecto = clase_act.proyecto
    
    # --- 1. CONFIGURACIÓN DE LÍMITES Y TIEMPOS ---
    epicentro = clase_act.fecha
    hoy = dt_mod.date.today()
    ahora = dt_mod.datetime.now()
    
    p_inicio = proyecto.fecha_inicio if proyecto and proyecto.fecha_inicio else (hoy - timedelta(days=30))
    p_fin = proyecto.fecha_fin if proyecto and proyecto.fecha_fin else (epicentro + timedelta(days=60))
    limite_inferior = max(hoy, p_inicio)
    limite_superior = p_fin

    # Días permitidos según el proyecto
    dias_ok = [0, 1, 2, 3, 4] 
    if proyecto:
        dias_ok = [i for i, d in enumerate(['lunes','martes','miercoles','jueves','viernes']) if getattr(proyecto, d)]

    duracion = clase_act.tema_materia.duracion_horas if (clase_act.tema_materia and clase_act.tema_materia.duracion_horas) else 1
    
    # Identificar grupos involucrados y volumen de alumnos
    if clase_act.grupo_especifico:
        ids_grupos_conflicto = [clase_act.grupo_especifico.id]
        total_alumnos = clase_act.grupo_especifico.cantidad_alumnos
    else:
        ids_grupos_conflicto = list(clase_act.carga.grupos.values_list('id', flat=True))
        total_alumnos = clase_act.carga.grupos.aggregate(Sum('cantidad_alumnos'))['cantidad_alumnos__sum'] or 0

    nombre_encargado = clase_act.encargado 
    pool_profesores = []
    if clase_act.tema_materia and clase_act.tema_materia.materia:
        pool_profesores = list(clase_act.tema_materia.materia.profesores.all())

    # Cargar periodos no lectivos (Festivos)
    vacaciones = PeriodoNoLectivo.objects.filter(
        Q(fecha_inicio__range=[limite_inferior, limite_superior]) | 
        Q(fecha_fin__range=[limite_inferior, limite_superior])
    )

    # --- 2. ESCANEO DE HUECOS (RADAR) ---
    offsets_objetivo = range(-14, 15, 1) # Buscar 2 semanas atrás y 2 adelante
    opciones = []

    for off in offsets_objetivo:
        if off == 0: continue 
        f_cand = epicentro + timedelta(days=off)
        
        # Validaciones básicas de fecha
        if not (limite_inferior <= f_cand <= limite_superior): continue
        if f_cand.weekday() not in dias_ok: continue
        
        # Validar si es festivo
        es_vacacion = any(v.fecha_inicio <= f_cand <= v.fecha_fin for v in vacaciones)
        if es_vacacion: continue

        # Definir bloques horarios del proyecto
        bloques = []
        if proyecto and proyecto.manana_activo:
            bloques.append((proyecto.manana_inicio or time(8,30), proyecto.manana_fin or time(12,30)))
        if proyecto and proyecto.tarde_activo:
            bloques.append((proyecto.tarde_inicio or time(13,30), proyecto.tarde_fin or time(17,30)))
        
        if not bloques: 
            bloques = [(time(8,30), time(12,30)), (time(13,30), time(18,0))]

        dia_resuelto = False
        for b_ini, b_fin in bloques:
            if dia_resuelto: break
            
            dt_cursor = dt_mod.datetime.combine(f_cand, b_ini)
            dt_limite = dt_mod.datetime.combine(f_cand, b_fin)
            
            # Ajuste para tiempo real (si es hoy)
            if f_cand == hoy and ahora > dt_cursor:
                dt_cursor = ahora.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=60)

            while dt_cursor + timedelta(hours=duracion) <= dt_limite:
                h_i = dt_cursor.time()
                dt_f = dt_cursor + timedelta(hours=duracion)
                h_f = dt_f.time()
                
                # --- VALIDACIÓN A: GRUPOS ---
                grupo_ocupado = Clase.objects.filter(
                    fecha=f_cand, hora_inicio__lt=h_f, hora_fin__gt=h_i
                ).filter(
                    Q(carga__grupos__id__in=ids_grupos_conflicto) | 
                    Q(grupo_especifico_id__in=ids_grupos_conflicto)
                ).exclude(id=clase_id).exists()
                
                if not grupo_ocupado:
                    # --- VALIDACIÓN B: AULA (FILTRO ACTIVO=TRUE) ---
                    aulas_ocupadas = Clase.objects.filter(
                        fecha=f_cand, hora_inicio__lt=h_f, hora_fin__gt=h_i
                    ).exclude(id=clase_id).values_list('aula_id', flat=True)
                    
                    aula_disp = Aula.objects.filter(
                        capacidad__gte=total_alumnos, 
                        activa=True  # <--- REGLA DE ORO: Solo aulas operativas
                    ).exclude(id__in=aulas_ocupadas).order_by('capacidad').first()
                    
                    if aula_disp:
                        # --- VALIDACIÓN C: PROFESOR (SOPORTE COLABORATIVO) ---
                        encargado_busy = False
                        if nombre_encargado:
                            encargado_busy = Clase.objects.filter(
                                fecha=f_cand, hora_inicio__lt=h_f, hora_fin__gt=h_i,
                                encargado=nombre_encargado
                            ).exclude(id=clase_id).exists()
                        
                        etiqueta_extra = ""
                        es_viable = False

                        if not encargado_busy:
                            es_viable = True
                        else:
                            # Buscar colegas de la misma materia libres
                            reemplazos = []
                            for colega in pool_profesores:
                                if colega.nombre == nombre_encargado: continue
                                busy = Clase.objects.filter(
                                    fecha=f_cand, hora_inicio__lt=h_f, hora_fin__gt=h_i,
                                    encargado=colega.nombre
                                ).exists()
                                if not busy: reemplazos.append(colega.nombre)
                            
                            if reemplazos:
                                es_viable = True
                                etiqueta_extra = f" (⚠️ {nombre_encargado} ocupado. Disp: {', '.join(reemplazos[:1])})"

                        if es_viable:
                            opciones.append({
                                'fecha_raw': f_cand.strftime('%Y-%m-%d'),
                                'hora_raw': h_i.strftime('%H:%M'),
                                'label': f"{f_cand.strftime('%d/%m')} {h_i.strftime('%H:%M')} - {aula_disp.nombre}{etiqueta_extra}"
                            })
                            dia_resuelto = True
                            break
                
                dt_cursor += timedelta(minutes=60)
        
        if len(opciones) >= 12: break 

    opciones = sorted(opciones, key=lambda x: (x['fecha_raw'], x['hora_raw']))
    return JsonResponse({'opciones': opciones})


# =============================================================================
# 4. BLOQUE DE VISUALIZACIÓN (CALENDARIO GLOBAL CON BUSCADOR)
# =============================================================================

@login_required
def calendario_global(request):
    """
    VISUALIZACIÓN GLOBAL V3.1 (Persistencia de Fecha corregida)
    - Mantiene la fecha de referencia al cambiar entre Semana/Mes/Año.
    - Sincroniza el cursor de 30min con la fecha seleccionada.
    """
    vista = request.GET.get('vista', 'semana')
    fecha_str = request.GET.get('fecha')
    q = request.GET.get('q', '')
    
    # Determinamos la fecha de referencia (Si no hay, usamos hoy)
    fecha_ref = datetime.datetime.strptime(fecha_str, '%Y-%m-%d').date() if fecha_str else datetime.date.today()
    profesor = getattr(request.user, 'profesor', None) if not request.user.is_superuser else None
    
    # 1. Direccionamiento de paneles
    if request.user.is_superuser:
        url_panel = '/admin/'
    elif profesor:
        url_panel = reverse('panel_profesor')
    else:
        url_panel = '/'
    
    # 2. Queryset Base con optimización
    base_qs = Clase.objects.select_related(
        'carga', 'aula', 'tema_materia', 'proyecto', 'grupo_especifico'
    ).prefetch_related(
        'carga__grupos', 'carga__materias'
    )
    
    # 3. Filtro de búsqueda
    if q:
        base_qs = base_qs.filter(
            Q(carga__materias__nombre__icontains=q) |
            Q(carga__grupos__nombre__icontains=q) |
            Q(grupo_especifico__nombre__icontains=q) |
            Q(tema_materia__nombre__icontains=q) |
            Q(aula__nombre__icontains=q) |
            Q(encargado__icontains=q)
        ).distinct()
        
    if profesor:
        base_qs = base_qs.filter(tema_materia__materia__in=profesor.materias.all())

    contexto = {
        'vista': vista, 
        'fecha_ref': fecha_ref, 
        'q': q,
        'url_panel': url_panel,
        'texto_panel': "Ir al panel"
    }

    # Rango visual (8:00 a 18:00)
    h_inicio_grid = time(8, 0)
    h_fin_grid = time(18, 0)

    if vista == 'semana':
        lunes = fecha_ref - timedelta(days=fecha_ref.weekday())
        dias_semana = [lunes + timedelta(days=i) for i in range(5)]
        
        occupied = set()
        tabla = []
        
        # [CORRECCIÓN] El cursor ahora se ancla a fecha_ref para no perder el mes al cambiar de vista
        cursor = datetime.datetime.combine(fecha_ref, h_inicio_grid)
        fin_dt = datetime.datetime.combine(fecha_ref, h_fin_grid)
        
        while cursor < fin_dt:
            hora_actual = cursor.time()
            hora_str = hora_actual.strftime('%H:%M')
            fila = {'hora': hora_str, 'celdas': []}
            
            for i, dia_fecha in enumerate(dias_semana):
                if (i, hora_str) in occupied:
                    fila['celdas'].append({'tipo': 'ocupado'}) 
                    continue

                if hora_actual == time(12, 30):
                    clase_lunch = base_qs.filter(fecha=dia_fecha, hora_inicio=hora_actual).first()
                    if not clase_lunch:
                        fila['celdas'].append({'tipo': 'almuerzo', 'rowspan': 2, 'texto': '☕ ALMUERZO'})
                        occupied.add((i, (cursor + timedelta(minutes=30)).time().strftime('%H:%M')))
                        continue

                clase = base_qs.filter(fecha=dia_fecha, hora_inicio=hora_actual).first()
                if clase:
                    dur_horas = clase.tema_materia.duracion_horas if clase.tema_materia else 2
                    bloques = int(dur_horas * 2)
                    if bloques < 1: bloques = 1
                    
                    fila['celdas'].append({'tipo': 'clase', 'objeto': clase, 'rowspan': bloques})
                    temp_cursor = cursor
                    for b in range(1, bloques): 
                        temp_cursor += timedelta(minutes=30)
                        if temp_cursor < fin_dt:
                            occupied.add((i, temp_cursor.strftime('%H:%M')))
                else:
                    fila['celdas'].append({'tipo': 'vacio'})
            
            tabla.append(fila)
            cursor += timedelta(minutes=30)

        contexto.update({
            'tabla': tabla, 
            'dias_nombres': [{'nombre': d.strftime('%A'), 'fecha': d} for d in dias_semana],
            'lunes_actual': lunes, 
            'lunes_previo': lunes - timedelta(7), 
            'lunes_sig': lunes + timedelta(7)
        })

    elif vista == 'mes':
        cal = calendar.Calendar(firstweekday=0)
        semanas = cal.monthdatescalendar(fecha_ref.year, fecha_ref.month)
        mes_grid = []
        for semana in semanas:
            fila = []
            for dia in semana:
                fila.append({
                    'fecha': dia, 
                    'clases': base_qs.filter(fecha=dia).order_by('hora_inicio'), 
                    'es_mes_actual': dia.month == fecha_ref.month
                })
            mes_grid.append(fila)
        contexto.update({
            'mes_grid': mes_grid, 
            'nombre_mes': calendar.month_name[fecha_ref.month].capitalize(), 
            'prev_mes': (fecha_ref.replace(day=1) - timedelta(1)).replace(day=1), 
            'next_mes': (fecha_ref.replace(day=28) + timedelta(5)).replace(day=1)
        })

    elif vista == 'anio':
        meses_anio = []
        for m in range(1, 13):
            total = base_qs.filter(fecha__year=fecha_ref.year, fecha__month=m).count()
            meses_anio.append({'nombre': calendar.month_name[m].capitalize(), 'numero': m, 'total': total})
        contexto.update({
            'meses_anio': meses_anio, 
            'anio_actual': fecha_ref.year, 
            'prev_anio': fecha_ref.year - 1, 
            'next_anio': fecha_ref.year + 1
        })

    return render(request, 'calendario_global.html', contexto)

@login_required
def api_buscador_universal(request):
    """
    API SPOTLIGHT V3.0 (Búsqueda Profunda):
    - Incrementa el límite de resultados.
    - Busca en campos relacionados (emails, descripciones, temas).
    - Filtra aulas inactivas.
    """
    q = request.GET.get('term', '')
    if len(q) < 2:
        return JsonResponse([], safe=False)
    
    resultados = []
    
    # 1. Profesores (Busca por nombre y por email del usuario vinculado)
    profes = Profesor.objects.filter(
        Q(nombre__icontains=q) | Q(usuario__email__icontains=q)
    ).select_related('usuario')[:5]
    
    for p in profes:
        resultados.append({
            'label': f"👤 {p.nombre} ({p.usuario.email if p.usuario else 'Sin email'})",
            'value': p.nombre,
            'category': 'Profesores',
            'url': reverse('admin:planning_profesor_change', args=[p.id]) if request.user.is_superuser else '#'
        })

    # 2. Materias (Busca en la materia y en sus temas internos)
    materias = Materia.objects.filter(
        Q(nombre__icontains=q) | Q(temas__nombre__icontains=q)
    ).distinct()[:5]
    
    for m in materias:
        resultados.append({
            'label': f"📚 {m.nombre} (Materia)",
            'value': m.nombre,
            'category': 'Materias',
            'url': f"{reverse('calendario_global')}?q={m.nombre}"
        })

    # 3. Grupos (Busca por nombre y por email de contacto)
    grupos = Grupo.objects.filter(
        Q(nombre__icontains=q) | Q(email__icontains=q)
    )[:5]
    
    for g in grupos:
        resultados.append({
            'label': f"👥 {g.nombre} (Alumnos: {g.cantidad_alumnos})",
            'value': g.nombre,
            'category': 'Grupos',
            'url': f"{reverse('calendario_global')}?q={g.nombre}"
        })

    # 4. Aulas (Solo operativas y con búsqueda por nombre)
    aulas = Aula.objects.filter(
        nombre__icontains=q, 
        activa=True # Mantenemos tu regla de oro
    )[:5]
    
    for a in aulas:
        resultados.append({
            'label': f"📍 {a.nombre} (Capacidad: {a.capacidad})",
            'value': a.nombre,
            'category': 'Aulas',
            'url': f"{reverse('calendario_global')}?q={a.nombre}"
        })
        
    return JsonResponse(resultados, safe=False)
# =============================================================================
# 5. BLOQUE DE GESTIÓN DE DATOS (IMPORTACIÓN Y EXPORTACIÓN)
# =============================================================================

@login_required
@user_passes_test(lambda u: u.is_superuser)
def panel_gestion_datos(request):
    """
    Panel central de control.
    ACCIÓN: Agregado 'PeriodoNoLectivo' a la lista de modelos disponibles.
    """
    modelos = [
        {'id': 'Proyecto', 'nombre': '1. Proyectos (ADN)'},
        {'id': 'PeriodoNoLectivo', 'nombre': '2. Días No Lectivos / Festivos'}, # <--- ¡NUEVO!
        {'id': 'Aula', 'nombre': '3. Aulas'}, 
        {'id': 'Grupo', 'nombre': '4. Grupos'},
        {'id': 'Materia', 'nombre': '5. Materias'}, 
        {'id': 'TemaMateria', 'nombre': '6. Temas de Materia'},
        {'id': 'Profesor', 'nombre': '7. Profesores'}, 
        {'id': 'Clase', 'nombre': '8. Planning (Clases)'},
    ]
    return render(request, 'panel_gestion_datos.html', {
        'proyectos': Proyecto.objects.all(), 
        'modelos': modelos
    })

@login_required
@user_passes_test(lambda u: u.is_superuser)
def importar_datos_pro(request):
    """
    IMPORTADOR UNIVERSAL V3.0 (Sincronizado con Exportación Técnica)
    - Capacidad de Actualización: Usa el ID para hacer update_or_create.
    - Manejo de Alianzas: Vincula Temas a Materias mediante IDs.
    """
    if request.method == 'POST' and request.FILES.get('archivo'):
        archivo = request.FILES['archivo']
        m_destino = request.POST.get('modelo_destino')
        model = apps.get_model('planning', m_destino)
        
        # Mapeo exacto de las columnas generadas por la exportación V3.0
        mapeo = {
            # Materias y Temas
            'id_materia': 'materia_id', 'id_tema': 'id', 'nombre_tema': 'nombre', 
            'duracion_horas': 'duracion_horas', 'tema_activo': 'activo',
            # Aulas
            'id_aula': 'id', 'nombre': 'nombre', 'capacidad': 'capacidad', 'activa': 'activa',
            # Profesores
            'id_profesor': 'id', 'nombre': 'nombre',
            # Grupos
            'id_grupo': 'id', 'cantidad_alumnos': 'cantidad_alumnos', 'email_contacto': 'email',
            # Proyectos
            'id_proyecto': 'id', 'fecha_inicio': 'fecha_inicio', 'fecha_fin': 'fecha_fin',
            # Festivos
            'id': 'id', 'nombre festivo/vacacion': 'nombre', 'fecha inicio': 'fecha_inicio', 'fecha fin': 'fecha_fin'
        }
        
        try:
            wb = openpyxl.load_workbook(archivo)
            ws = wb.active
            headers = [str(c.value).strip().lower().replace(" ", "_") for c in ws[1]]
            valid_fields = [f.name for f in model._meta.fields]
            
            count_creados, count_actualizados = 0, 0
            
            for row in ws.iter_rows(min_row=2, values_only=True):
                raw_data = dict(zip(headers, row))
                clean_data = {}
                
                for k, v in raw_data.items():
                    campo_destino = mapeo.get(k, k)
                    if v is None: continue
                    
                    # Procesamiento de booleanos (1/0 o Sí/No)
                    if campo_destino in ['activa', 'activo', 'tema_activo', 'lunes', 'martes', 'miercoles', 'jueves', 'viernes']:
                        clean_data[campo_destino] = True if str(v).upper() in ['1', 'SÍ', 'SI', 'TRUE'] else False
                    # Procesamiento de fechas
                    elif 'fecha' in campo_destino:
                        if isinstance(v, datetime.date): clean_data[campo_destino] = v
                        else: clean_data[campo_destino] = datetime.datetime.strptime(str(v), '%Y-%m-%d').date()
                    # [MEJORA]: Permite campos directos e IDs de relación (materia_id)
                    elif campo_destino in valid_fields or campo_destino.endswith('_id') or campo_destino == 'id':
                        clean_data[campo_destino] = v
                
                if clean_data:
                    obj_id = clean_data.pop('id', None)
                    if obj_id:
                        obj, created = model.objects.update_or_create(id=obj_id, defaults=clean_data)
                        if created: count_creados += 1
                        else: count_actualizados += 1
                    else:
                        model.objects.create(**clean_data)
                        count_creados += 1
            
            messages.success(request, f"✅ Proceso completado: {count_creados} creados y {count_actualizados} actualizados.")
        except Exception as e:
            messages.error(request, f"❌ Error en importación: {str(e)}")
            
    return redirect('panel_gestion_datos')

@login_required
@user_passes_test(lambda u: u.is_superuser)
def exportar_backup_total(request):
    """
    [PUNTO 5] BACKUP MAESTRO: Genera un Excel con múltiples pestañas de toda la base de datos.
    Estructurado para ser compatible con la re-importación.
    """
    wb = openpyxl.Workbook()
    
    # Pestaña 1: Aulas
    ws1 = wb.active
    ws1.title = "Aulas"
    ws1.append(['ID_AULA', 'Nombre', 'Capacidad', 'Activa'])
    for a in Aula.objects.all(): 
        ws1.append([a.id, a.nombre, a.capacidad, 1 if a.activa else 0])
    
    # Pestaña 2: Materias y Temas
    ws2 = wb.create_sheet("Materias_Temas")
    ws2.append(['ID_Materia', 'Materia', 'ID_Tema', 'Tema', 'Horas', 'Activo'])
    for t in TemaMateria.objects.select_related('materia').all():
        ws2.append([t.materia.id, t.materia.nombre, t.id, t.nombre, t.duracion_horas, 1 if t.activo else 0])
    
    # Pestaña 3: Profesores
    ws3 = wb.create_sheet("Profesores")
    ws3.append(['ID_Profesor', 'Nombre', 'Email'])
    for p in Profesor.objects.all(): 
        ws3.append([p.id, p.nombre, p.usuario.email if p.usuario else ""])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    filename = f"BACKUP_WASS_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response

@login_required
def exportar_datos_pro(request):
    import datetime as dt_mod
    if request.method == 'POST':
        modelo = request.POST.get('modelo_exportar')
        proyecto_id = request.POST.get('proyecto_id')
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"Data_{modelo.capitalize()}"
        
        header_style = PatternFill(start_color="1A2A6C", end_color="1A2A6C", fill_type="solid")
        font_style = Font(bold=True, color="FFFFFF")
        
        if modelo == 'proyectos':
            headers = ['ID_CLASE', 'PROYECTO', 'FECHA', 'HORA', 'MATERIA', 'TEMA', 'AULA', 'ENCARGADO']
            ws.append(headers)
            clases = Clase.objects.filter(proyecto_id=proyecto_id).select_related('proyecto', 'tema_materia__materia', 'aula')
            for c in clases:
                ws.append([
                    c.id, str(c.proyecto), c.fecha.strftime('%Y-%m-%d'),
                    c.hora_inicio.strftime('%H:%M'),
                    c.tema_materia.materia.nombre if c.tema_materia else "",
                    c.tema_materia.nombre if c.tema_materia else "",
                    c.aula.nombre if c.aula else "", c.encargado
                ])
        
        # ... (Mantener aquí cualquier otra lógica de modelos que tengas en esta función) ...

        for cell in ws[1]:
            cell.fill = header_style
            cell.font = font_style
            cell.alignment = Alignment(horizontal="center")

        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        
        # CORRECCIÓN DE ALTA PRECISIÓN: Uso correcto de la clase datetime dentro del módulo
        fecha_str = dt_mod.datetime.now().strftime('%Y%m%d')
        filename = f"Wass_Export_{modelo}_{fecha_str}.xlsx"
        
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        wb.save(response)
        return response
        
    return redirect('panel_gestion_datos')


# =============================================================================
# 6. BLOQUE DE REPORTES (EXCEL Y PDF PARA IMPRESIÓN)
# =============================================================================

@login_required
def exportar_excel_real(request):
    """
    Genera un Excel detallado del planning completo para uso administrativo.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Planning Academico"
    
    headers = ['Proyecto', 'Fecha', 'Hora', 'Grupos', 'Materia', 'Tema', 'Aula', 'Estado']
    ws.append(headers)
    
    clases = Clase.objects.select_related('tema_materia', 'aula', 'proyecto').prefetch_related('carga__grupos')
    
    for c in clases:
        ws.append([
            str(c.proyecto), 
            c.fecha.strftime('%d/%m/%Y'), 
            c.hora_inicio.strftime('%H:%M'), 
            ", ".join([g.nombre for g in c.carga.grupos.all()]), 
            str(c.tema_materia.materia), 
            str(c.tema_materia), 
            str(c.aula), 
            c.estado
        ])
        
    res = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    res['Content-Disposition'] = 'attachment; filename="planning_completo.xlsx"'
    wb.save(res)
    return res


@login_required
def exportar_pdf(request):
    """
    Genera un documento PDF profesional.
    """
    res = HttpResponse(content_type='application/pdf')
    res['Content-Disposition'] = 'attachment; filename="planning_academico.pdf"'
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
    styles = getSampleStyleSheet()
    
    elementos = [Paragraph("Planning Academico - Wass Planning", styles['Title'])]
    
    data = [['Fecha', 'Hora', 'Grupos', 'Materia', 'Tema', 'Aula']]
    
    clases = Clase.objects.select_related('tema_materia', 'aula').order_by('fecha', 'hora_inicio')
    
    for c in clases:
        data.append([
            c.fecha.strftime('%d/%m'), 
            c.hora_inicio.strftime('%H:%M'), 
            ", ".join([g.nombre for g in c.carga.grupos.all()])[:15], 
            str(c.tema_materia.materia)[:20], 
            str(c.tema_materia)[:20], 
            str(c.aula)
        ])
    
    tabla = Table(data, colWidths=[55, 50, 100, 150, 150, 80])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.6, colors.grey),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BOTTOMPADDING', (0,0), (-1,0), 12),
    ]))
    
    elementos.append(tabla)
    doc.build(elementos)
    
    res.write(buffer.getvalue())
    return res


def exportar_excel(request):
    """Atajo para la función principal de exportación a Excel."""
    return exportar_excel_real(request)