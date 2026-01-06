from django import forms
from .models import Clase, Profesor, TemaMateria
from datetime import datetime

class EdicionClaseForm(forms.ModelForm):
    """
    Formulario para que el profesor valide/edite su sesión.
    Se fuerza el formato ISO (AAAA-MM-DD) para que los navegadores muestren la fecha correctamente.
    """
    class Meta:
        model = Clase
        fields = [
            'tema_materia', 'fecha', 'hora_inicio', 
            'encargado', 'telefono_encargado', 'email_encargado', 
            'comentarios'
        ]
        widgets = {
            # REGLA DE ORO: format='%Y-%m-%d' es vital para que el navegador 'suba' la fecha
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-input'}),
            'hora_inicio': forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-input'}),
            'comentarios': forms.Textarea(attrs={
                'class': 'form-input', 
                'rows': 3, 
                'placeholder': 'Escribe aquí cualquier observación sobre la clase...'
            }),
            'tema_materia': forms.Select(attrs={'class': 'form-select'}),
            'encargado': forms.TextInput(attrs={'class': 'form-input'}), 
            'telefono_encargado': forms.TextInput(attrs={'class': 'form-input'}),
            'email_encargado': forms.EmailInput(attrs={'class': 'form-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # 1. LIMPIAR VALORES INICIALES (Aparecerán VACÍOS en el formulario)
        self.initial['encargado'] = ""
        self.initial['telefono_encargado'] = ""
        self.initial['email_encargado'] = ""

        # 2. FORZAR QUE SEAN OBLIGATORIOS
        self.fields['encargado'].required = True
        self.fields['telefono_encargado'].required = True
        self.fields['email_encargado'].required = True

        # 3. Filtro de temas (mantenemos tu lógica original)
        if self.instance and self.instance.pk:
            if self.instance.tema_materia:
                materia_actual = self.instance.tema_materia.materia
            else:
                materia_actual = self.instance.carga.materias.first()
                
            if materia_actual:
                self.fields['tema_materia'].queryset = TemaMateria.objects.filter(
                    materia=materia_actual, 
                    activo=True
                ).order_by('orden')

class ValidacionClaseForm(EdicionClaseForm):
    """Alias para mantener compatibilidad"""
    pass


class GenerarPlanningForm(forms.Form):
    """
    Formulario maestro para el Motor de Generación.
    """
    nombre_proyecto = forms.CharField(
        max_length=100, 
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Semestre 2024-1'})
    )
    
    MODOS = (
        ('UNIFICADO', '🔵 Unificado (Clase Magistral - Todos los grupos juntos)'),
        ('SEPARADO', '🟠 Separado (Clase Tutorial - Una sesión por grupo)'),
    )
    modo_distribucion = forms.ChoiceField(
        choices=MODOS,
        widget=forms.Select(attrs={'class': 'form-select', 'style': 'font-weight:bold; color:#1a2a6c;'})
    )

    fecha_inicio = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    fecha_fin = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    
    lunes = forms.BooleanField(required=False, initial=True)
    martes = forms.BooleanField(required=False, initial=True)
    miercoles = forms.BooleanField(required=False, initial=True)
    jueves = forms.BooleanField(required=False, initial=True)
    viernes = forms.BooleanField(required=False, initial=True)
    
    manana_activo = forms.BooleanField(required=False, initial=True, label="Activar Mañana")
    manana_inicio = forms.TimeField(initial='08:30', widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))
    manana_fin = forms.TimeField(initial='12:30', widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))
    
    tarde_activo = forms.BooleanField(required=False, initial=True, label="Activar Tarde")
    tarde_inicio = forms.TimeField(initial='13:30', widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))
    tarde_fin = forms.TimeField(initial='16:30', widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))