# -*- coding: utf-8 -*-
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    # Ruta del administrador
    path('admin/', admin.site.urls),
    
    # Redirigimos todas las peticiones a las URLs de la aplicación planning
    path('', include('planning.urls')),
]