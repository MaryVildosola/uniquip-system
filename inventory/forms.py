from django import forms
from inventory.models import Equipment, Category


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = [
            'asset_code', 'name', 'category', 'item_type', 'serial_number',
            'location', 'condition', 'status', 'access_level', 'is_active', 'description'
        ]
        widgets = {
            'asset_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. UNIV-EQ-2026-001'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Digital Storage Oscilloscope 100MHz'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'item_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Oscilloscope'}),
            'serial_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. SN-88492041'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Lab 304 - Electronics'}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'access_level': forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Technical details, accessories included, storage notes...'}),
        }


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'code', 'icon', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Laboratory Equipment'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. LAB'}),
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. bi-cpu, bi-camera-video, bi-laptop'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Category scope and description...'}),
        }
