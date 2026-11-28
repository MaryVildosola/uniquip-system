from django.urls import path
from inventory import views

urlpatterns = [
    path('', views.equipment_list_view, name='equipment_list'),
    path('create/', views.equipment_create_view, name='equipment_create'),
    path('<int:pk>/', views.equipment_detail_view, name='equipment_detail'),
    path('<int:pk>/edit/', views.equipment_update_view, name='equipment_edit'),
    path('<int:pk>/toggle-active/', views.equipment_toggle_active_view, name='equipment_toggle_active'),
    path('<int:pk>/qr-badge/', views.equipment_qr_badge_view, name='equipment_qr_badge'),
    path('categories/', views.category_list_view, name='category_list'),
]
