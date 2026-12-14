import csv
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from accounts.models import User
from accounts.permissions import custodian_or_admin_required
from inventory.models import Equipment, Category
from reservations.models import Reservation, BorrowingRecord
from reservations.services import monitor_and_sync_overdue_borrowings


def landing_page_view(request):
    """
    Public Showcase Landing Page:
    Showcases system capabilities, separated portals for Borrowers and Custodians/Admins,
    live available equipment catalog preview, interactive statistics, and direct sign-in entrypoints.
    """
    total_equipment = Equipment.objects.filter(is_active=True).count()
    available_equipment = Equipment.objects.filter(is_active=True, status=Equipment.Status.AVAILABLE).count()
    borrowed_equipment = Equipment.objects.filter(status=Equipment.Status.BORROWED).count()
    categories_count = Category.objects.count()

    # Featured equipment for the interactive catalog showcase
    featured_equipment = Equipment.objects.filter(
        is_active=True,
        status=Equipment.Status.AVAILABLE
    ).select_related('category')[:6]
    if not featured_equipment.exists():
        featured_equipment = Equipment.objects.filter(is_active=True).select_related('category')[:6]

    categories = Category.objects.annotate(equipment_count=Count('equipment_items')).all()

    return render(request, 'landing.html', {
        'total_equipment': total_equipment,
        'available_equipment': available_equipment,
        'borrowed_equipment': borrowed_equipment,
        'categories_count': categories_count,
        'featured_equipment': featured_equipment,
        'categories': categories,
        'mobile_app_download_url': settings.MOBILE_APP_DOWNLOAD_URL,
    })


@login_required
def dashboard_view(request):
    """
    Main Executive Dashboard for University Equipment System:
    Inventory balances, active borrowings, utilization rate, overdue monitoring,
    and recent activity stream.
    """
    now = timezone.now()
    # Trigger background overdue check
    monitor_and_sync_overdue_borrowings()

    # Scope equipment, categories, borrowings, and reservations by user role
    equipment_qs = Equipment.objects.all()
    category_qs = Category.objects.all()
    borrowing_qs = BorrowingRecord.objects.all()
    reservation_qs = Reservation.objects.all()

    if request.user.role == User.Role.STUDENT:
        equipment_qs = equipment_qs.filter(access_level=Equipment.AccessLevel.ALL)
    elif request.user.is_custodian and request.user.assigned_categories.exists():
        assigned = request.user.assigned_categories.all()
        equipment_qs = equipment_qs.filter(category__in=assigned)
        category_qs = category_qs.filter(pk__in=assigned)
        borrowing_qs = borrowing_qs.filter(equipment__category__in=assigned)
        reservation_qs = reservation_qs.filter(equipment__category__in=assigned)

    if request.user.is_borrower:
        borrowing_qs = borrowing_qs.filter(borrower=request.user)
        reservation_qs = reservation_qs.filter(borrower=request.user)

    total_equipment = equipment_qs.count()
    active_equipment = equipment_qs.filter(is_active=True).count()
    available_equipment = equipment_qs.filter(is_active=True, status=Equipment.Status.AVAILABLE).count()
    borrowed_equipment = equipment_qs.filter(status=Equipment.Status.BORROWED).count()
    reserved_equipment = equipment_qs.filter(status=Equipment.Status.RESERVED).count()
    deactivated_equipment = equipment_qs.filter(is_active=False).count()

    # Utilization rate calculation
    utilization_rate = 0.0
    if active_equipment > 0:
        utilization_rate = round(((borrowed_equipment + reserved_equipment) / active_equipment) * 100, 1)

    # Condition distribution
    condition_counts = equipment_qs.values('condition').annotate(count=Count('id')).order_by('-count')

    # Category distribution
    category_counts = category_qs.annotate(equipment_count=Count('equipment_items')).order_by('-equipment_count')

    # Active and Overdue borrowings (role-scoped)
    active_borrowings = borrowing_qs.filter(
        status__in=[BorrowingRecord.Status.ACTIVE, BorrowingRecord.Status.OVERDUE]
    ).select_related('equipment', 'borrower').order_by('expected_return_date')

    overdue_borrowings = active_borrowings.filter(
        expected_return_date__lt=now
    )

    pending_reservations_qs = reservation_qs.filter(status=Reservation.Status.PENDING).select_related('borrower', 'equipment').order_by('-created_at')
    pending_reservations_count = pending_reservations_qs.count()

    # User specific data if borrower (pending & approved reservations first)
    user_reservations = None
    user_active_borrowings = None
    if request.user.is_borrower:
        from django.db.models import Case, When, IntegerField
        user_reservations = reservation_qs.select_related('equipment').annotate(
            urgency_priority=Case(
                When(status=Reservation.Status.PENDING, then=0),
                When(status=Reservation.Status.APPROVED, then=1),
                default=2,
                output_field=IntegerField(),
            )
        ).order_by('urgency_priority', '-created_at')[:8]
        user_active_borrowings = active_borrowings[:8]

    # Recent Audit Activity (role-scoped)
    recent_reservations = reservation_qs.select_related('borrower', 'equipment').order_by('-created_at')[:5]
    recent_issuances = borrowing_qs.select_related('borrower', 'equipment', 'issued_by').order_by('-issued_at')[:5]
    recent_returns = borrowing_qs.filter(returned_at__isnull=False).select_related('borrower', 'equipment', 'returned_by_custodian').order_by('-returned_at')[:5]

    return render(request, 'reports/dashboard.html', {
        'total_equipment': total_equipment,
        'active_equipment': active_equipment,
        'available_equipment': available_equipment,
        'borrowed_equipment': borrowed_equipment,
        'reserved_equipment': reserved_equipment,
        'deactivated_equipment': deactivated_equipment,
        'utilization_rate': utilization_rate,
        'condition_counts': condition_counts,
        'category_counts': category_counts,
        'active_borrowings': active_borrowings[:8],
        'overdue_count': overdue_borrowings.count(),
        'overdue_borrowings': overdue_borrowings[:5],
        'pending_reservations_count': pending_reservations_count,
        'pending_reservations': pending_reservations_qs[:8],
        'user_reservations': user_reservations,
        'user_active_borrowings': user_active_borrowings,
        'recent_reservations': recent_reservations,
        'recent_issuances': recent_issuances,
        'recent_returns': recent_returns,
        'today_date': timezone.localdate(),
    })


@login_required
@custodian_or_admin_required
def audit_history_view(request):
    """
    Comprehensive full-transaction audit history view combining reservations and borrowings.
    """
    filter_type = request.GET.get('type', 'all')
    q = request.GET.get('q')

    reservations_qs = Reservation.objects.select_related('borrower', 'equipment', 'reviewed_by').all()
    borrowings_qs = BorrowingRecord.objects.select_related('borrower', 'equipment', 'issued_by', 'returned_by_custodian').all()

    if request.user.is_custodian and request.user.assigned_categories.exists():
        assigned = request.user.assigned_categories.all()
        reservations_qs = reservations_qs.filter(equipment__category__in=assigned)
        borrowings_qs = borrowings_qs.filter(equipment__category__in=assigned)

    if q:
        reservations_qs = reservations_qs.filter(
            Q(equipment__asset_code__icontains=q) |
            Q(borrower__username__icontains=q) |
            Q(purpose__icontains=q)
        )
        borrowings_qs = borrowings_qs.filter(
            Q(equipment__asset_code__icontains=q) |
            Q(borrower__username__icontains=q)
        )

    paginator_reservations = Paginator(reservations_qs, 15)
    page_res = request.GET.get('page_res')
    reservations_page = paginator_reservations.get_page(page_res)

    paginator_borrowings = Paginator(borrowings_qs, 15)
    page_bor = request.GET.get('page_bor')
    borrowings_page = paginator_borrowings.get_page(page_bor)

    return render(request, 'reports/audit_history.html', {
        'filter_type': filter_type,
        'q': q or '',
        'reservations_page': reservations_page,
        'borrowings_page': borrowings_page,
    })


@login_required
@custodian_or_admin_required
def export_inventory_csv_view(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="equipment_inventory_{timezone.now().strftime("%Y%m%d_%H%M")}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Asset Code', 'Equipment Name', 'Category', 'Item Type', 'Serial Number',
        'Location', 'Condition', 'Status', 'Is Active', 'Created Date'
    ])

    items = Equipment.objects.select_related('category').all().order_by('asset_code')
    for item in items:
        writer.writerow([
            item.asset_code,
            item.name,
            item.category.name if item.category else '',
            item.item_type,
            item.serial_number or '',
            item.location,
            item.condition,
            item.status,
            'Yes' if item.is_active else 'No',
            item.created_at.strftime('%Y-%m-%d %H:%M')
        ])

    return response


@login_required
@custodian_or_admin_required
def export_borrowings_csv_view(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="borrowings_log_{timezone.now().strftime("%Y%m%d_%H%M")}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Borrowing ID', 'Asset Code', 'Equipment Name', 'Borrower Username', 'Borrower Name',
        'Issued By', 'Issued At', 'Expected Return', 'Returned At', 'Condition Released',
        'Condition Returned', 'Status'
    ])

    records = BorrowingRecord.objects.select_related('equipment', 'borrower', 'issued_by').all().order_by('-issued_at')
    for rec in records:
        writer.writerow([
            rec.pk,
            rec.equipment.asset_code,
            rec.equipment.name,
            rec.borrower.username,
            rec.borrower.get_full_name(),
            rec.issued_by.username if rec.issued_by else '',
            rec.issued_at.strftime('%Y-%m-%d %H:%M') if rec.issued_at else '',
            rec.expected_return_date.strftime('%Y-%m-%d %H:%M') if rec.expected_return_date else '',
            rec.returned_at.strftime('%Y-%m-%d %H:%M') if rec.returned_at else 'Not returned',
            rec.condition_on_release,
            rec.condition_on_return or '',
            rec.status
        ])

    return response
