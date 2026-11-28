from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from accounts.models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'department', 'student_or_employee_id', 'is_active']
    list_filter = ['role', 'is_active', 'is_staff']
    search_fields = ['username', 'first_name', 'last_name', 'email', 'student_or_employee_id', 'department']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('University Role & Identification', {
            'fields': ('role', 'student_or_employee_id', 'department', 'contact_number', 'assigned_categories')
        }),
    )
    filter_horizontal = ('assigned_categories',)
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('University Role & Identification', {
            'fields': ('role', 'student_or_employee_id', 'department', 'contact_number')
        }),
    )
