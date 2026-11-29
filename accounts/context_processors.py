from accounts.models import User
from reservations.forms import ReservationRequestForm
from reservations.models import Notification


def user_roles(request):
    """
    Context processor adding user role booleans and unread notification count
    to every template context.
    """
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        recent_notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:15]
        return {
            'is_admin': request.user.is_administrator,
            'is_custodian': request.user.is_custodian,
            'is_custodian_or_admin': request.user.is_custodian_or_admin,
            'is_borrower': request.user.is_borrower,
            'user_role_label': request.user.get_role_display(),
            'unread_notifications_count': unread_count,
            'recent_notifications': recent_notifications,
            'reservation_modal_form': ReservationRequestForm(user=request.user),
        }
    return {
        'is_admin': False,
        'is_custodian': False,
        'is_custodian_or_admin': False,
        'is_borrower': False,
        'user_role_label': '',
        'unread_notifications_count': 0,
        'recent_notifications': [],
    }
