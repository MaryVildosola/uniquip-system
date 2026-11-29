from accounts.models import User
from inventory.models import Equipment
from reservations.forms import ReservationRequestForm
from reservations.models import Notification, BorrowingRecord


def user_roles(request):
    """
    Context processor adding user role booleans and unread notification count
    to every template context.
    """
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        recent_notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:15]

        # Equipment choices for the type-to-search reservation modal
        eq_qs = Equipment.objects.filter(is_active=True).select_related('category').order_by('name')
        if request.user.role == User.Role.STUDENT:
            eq_qs = eq_qs.filter(access_level=Equipment.AccessLevel.ALL)
        reservation_equipment_choices = [
            {
                'id': eq.pk,
                'code': eq.asset_code,
                'name': eq.name,
                'location': eq.location,
            }
            for eq in eq_qs
        ]

        # Unread physical issuance notification popup for borrowers
        unread_issuance_notif = None
        latest_issued_borrowing = None
        if request.user.is_borrower:
            unread_issuance_notif = Notification.objects.filter(
                recipient=request.user,
                notification_type=Notification.NotificationType.ISSUANCE,
                is_read=False,
            ).order_by('-created_at').first()
            if unread_issuance_notif:
                latest_issued_borrowing = BorrowingRecord.objects.filter(
                    borrower=request.user,
                    returned_at__isnull=True,
                ).select_related('equipment').order_by('-issued_at').first()

        return {
            'is_admin': request.user.is_administrator,
            'is_custodian': request.user.is_custodian,
            'is_custodian_or_admin': request.user.is_custodian_or_admin,
            'is_borrower': request.user.is_borrower,
            'user_role_label': request.user.get_role_display(),
            'unread_notifications_count': unread_count,
            'recent_notifications': recent_notifications,
            'reservation_modal_form': ReservationRequestForm(user=request.user),
            'reservation_equipment_choices': reservation_equipment_choices,
            'unread_issuance_notif': unread_issuance_notif,
            'latest_issued_borrowing': latest_issued_borrowing,
        }
    return {
        'is_admin': False,
        'is_custodian': False,
        'is_custodian_or_admin': False,
        'is_borrower': False,
        'user_role_label': '',
        'unread_notifications_count': 0,
        'recent_notifications': [],
        'reservation_equipment_choices': [],
        'unread_issuance_notif': None,
        'latest_issued_borrowing': None,
    }
