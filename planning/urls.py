# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    # =============================================================================
    # 1. BLOQUE DE ACCESO Y SESIÓN
    # =============================================================================
    path('acceso-rapido/', views.acceso_rapido, name='acceso_rapido'),
    path('entrar-como/<int:user_id>/', views.entrar_como, name='entrar_como'),
    path('logout/', views.logout_view, name='logout'),
    path('admin-login/', views.login_admin_seguro, name='login_admin_seguro'),

    # =============================================================================
    # 2. BLOQUE DE PANEL Y OPERACIONES DOCENTES
    # =============================================================================
    path('panel-profesor/', views.panel_profesor, name='panel_profesor'),
    path('clase/editar/<int:clase_id>/', views.editar_clase, name='editar_clase'),
    path('agenda-diaria/', views.agenda_diaria_profe, name='agenda_diaria_profe'), # <--- [PUNTO 3] NUEVA RUTA

    # =============================================================================
    # 3. BLOQUE DE VISUALIZACIÓN (CALENDARIO)
    # =============================================================================
    path('calendario-global/', views.calendario_global, name='calendario_global'),

    # =============================================================================
    # 4. BLOQUE DEL MOTOR DE INTELIGENCIA Y RADAR
    # =============================================================================
    path('procesar-generacion/', views.procesar_generacion_planning, name='procesar_generacion_planning'),
    path('api/horarios-disponibles/', views.api_horarios_disponibles, name='api_horarios_disponibles'),
    path('api/buscador-universal/', views.api_buscador_universal, name='api_buscador_universal'),
    path('tablero-conflictos/', views.tablero_conflictos, name='tablero_conflictos'), # <--- [PUNTO 2] NUEVA RUTA

    # =============================================================================
    # 5. SISTEMA DE GESTIÓN DE DATOS Y EXPORTACIONES
    # =============================================================================
    # Panel de control inteligente
    path('gestion-datos/', views.panel_gestion_datos, name='panel_gestion_datos'),
    path('gestion-datos/exportar/', views.exportar_datos_pro, name='exportar_datos_pro'),
    path('gestion-datos/importar/', views.importar_datos_pro, name='importar_datos_pro'),
    path('backup-total/', views.exportar_backup_total, name='exportar_backup_total'), # <--- [PUNTO 5] NUEVA RUTA

    # Rutas de exportación directa de Planning
    path('exportar-csv/', views.exportar_excel, name='exportar_excel'),
    path('exportar-excel-real/', views.exportar_excel_real, name='exportar_excel_real'),
    path('exportar-pdf/', views.exportar_pdf, name='exportar_pdf'),
]