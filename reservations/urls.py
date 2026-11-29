from django.urls import path
from reservations import views

urlpatterns = [
    # Reservations
    path('', views.reservation_list_view, name='reservation_list'),
    path('request/', views.reservation_create_view, name='reservation_create'),
    path('<int:pk>/', views.reservation_detail_view, name='reservation_detail'),
    path('<int:pk>/review/', views.reservation_review_view, name='reservation_review'),
    path('<int:pk>/cancel/', views.reservation_cancel_view, name='reservation_cancel'),

    # Issuance and Returns (Borrowings)
    path('borrowings/', views.issuance_list_view, name='issuance_list'),
    path('borrowings/issue/', views.issue_equipment_view, name='issue_equipment'),
    path('borrowings/<int:pk>/return/', views.return_equipment_view, name='return_equipment'),
    path('borrowings/<int:pk>/qr/', views.borrowing_return_qr_view, name='borrowing_return_qr'),

    # In-App Notifications
    path('notifications/', views.notification_list_view, name='notification_list'),
    path('notifications/read-all/', views.notification_mark_read_view, name='notification_mark_all_read'),
    path('notifications/<int:pk>/read/', views.notification_mark_read_view, name='notification_mark_read'),
]
