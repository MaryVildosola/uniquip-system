from django.contrib import admin
from reservations.models import Reservation, BorrowingRecord, Notification


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ['id', 'equipment', 'borrower', 'requested_start_date', 'requested_end_date', 'status', 'reviewed_by']
    list_filter = ['status', 'requested_start_date']
    search_fields = ['equipment__asset_code', 'equipment__name', 'borrower__username']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(BorrowingRecord)
class BorrowingRecordAdmin(admin.ModelAdmin):
    list_display = ['id', 'equipment', 'borrower', 'issued_by', 'issued_at', 'expected_return_date', 'returned_at', 'status']
    list_filter = ['status', 'issued_at', 'condition_on_release']
    search_fields = ['equipment__asset_code', 'equipment__name', 'borrower__username']
    readonly_fields = ['issued_at', 'created_at', 'updated_at']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['id', 'recipient', 'title', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['recipient__username', 'title', 'message']
