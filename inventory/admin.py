from django.contrib import admin
from inventory.models import Equipment, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'icon', 'created_at']
    search_fields = ['name', 'code']


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ['asset_code', 'name', 'category', 'access_level', 'location', 'condition', 'status', 'is_active', 'created_at']
    list_filter = ['category', 'access_level', 'condition', 'status', 'is_active']
    search_fields = ['asset_code', 'name', 'serial_number', 'location', 'item_type']
    readonly_fields = ['qr_code_image', 'created_at', 'updated_at']
