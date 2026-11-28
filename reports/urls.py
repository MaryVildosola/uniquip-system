from django.urls import path
from reports import views

urlpatterns = [
    path('', views.landing_page_view, name='landing'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('audit-history/', views.audit_history_view, name='audit_history'),
    path('export/inventory/csv/', views.export_inventory_csv_view, name='export_inventory_csv'),
    path('export/borrowings/csv/', views.export_borrowings_csv_view, name='export_borrowings_csv'),
]
