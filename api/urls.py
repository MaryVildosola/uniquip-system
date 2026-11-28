from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from api import views

router = DefaultRouter()
router.register(r'equipment', views.EquipmentViewSet, basename='api-equipment')
router.register(r'categories', views.CategoryViewSet, basename='api-category')
router.register(r'reservations', views.ReservationViewSet, basename='api-reservation')
router.register(r'borrowings', views.BorrowingViewSet, basename='api-borrowing')
router.register(r'notifications', views.NotificationViewSet, basename='api-notification')

urlpatterns = [
    # Router endpoints
    path('', include(router.urls)),

    # Authentication & Tokens for Flutter and mobile apps
    path('auth/login/', views.LoginAPIView.as_view(), name='api-login'),
    path('auth/logout/', views.LogoutAPIView.as_view(), name='api-logout'),
    path('auth/profile/', views.UserProfileAPIView.as_view(), name='api-profile'),
    path('auth/jwt/', TokenObtainPairView.as_view(), name='jwt-token-obtain-pair'),
    path('auth/jwt/refresh/', TokenRefreshView.as_view(), name='jwt-token-refresh'),

    # Borrower History & Analytics
    path('borrower/history/', views.BorrowerHistoryAPIView.as_view(), name='api-borrower-history'),
    path('dashboard/stats/', views.DashboardStatsAPIView.as_view(), name='api-dashboard-stats'),

    # OpenAPI 3.0 Documentation & Swagger UI
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]
