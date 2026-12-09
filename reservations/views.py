import base64
import io
import qrcode
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q, Case, When, IntegerField
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from accounts.permissions import custodian_or_admin_required
from inventory.models import Equipment
from reservations.forms import (
    ReservationRequestForm, ReservationReviewForm,
    IssuanceForm, ReturnProcessingForm
)
from reservations.models import Reservation, BorrowingRecord, Notification
from reservations.services import (
    create_reservation_with_lock, approve_reservation_service,
    reject_reservation_service, issue_equipment_service,
    return_equipment_service, ReservationConflictError,
    monitor_and_sync_overdue_borrowings
)


@login_required
def reservation_list_view(request):
    """
    Lists reservations with role-scoped data and clean status filter tabs.
    """
    queryset = Reservation.objects.select_related('borrower', 'equipment', 'reviewed_by').all()

    # Role scoping: borrowers only see their own; custodians see assigned categories
    if request.user.is_borrower:
        queryset = queryset.filter(borrower=request.user)
    elif request.user.is_custodian and request.user.assigned_categories.exists():
        queryset = queryset.filter(equipment__category__in=request.user.assigned_categories.all())

    # Status filter
    status = request.GET.get('status')
    if status in [s[0] for s in Reservation.Status.choices]:
        queryset = queryset.filter(status=status)

    # Search filter
    q = request.GET.get('q')
    if q:
        queryset = queryset.filter(
            Q(equipment__asset_code__icontains=q) |
            Q(equipment__name__icontains=q) |
            Q(borrower__username__icontains=q) |
            Q(borrower__first_name__icontains=q) |
            Q(borrower__last_name__icontains=q) |
            Q(purpose__icontains=q)
        )

    # Prioritize pending reservations awaiting custodian review at the top
    queryset = queryset.annotate(
        urgency_priority=Case(
            When(status=Reservation.Status.PENDING, then=0),
            When(status=Reservation.Status.APPROVED, then=1),
            default=2,
            output_field=IntegerField(),
        )
    ).order_by('urgency_priority', '-created_at')

    paginator = Paginator(queryset, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'reservations/reservation_list.html', {
        'page_obj': page_obj,
        'selected_status': status or '',
        'q': q or '',
        'statuses': Reservation.Status.choices,
    })


@login_required
def reservation_create_view(request):
    """
    Handles reservation submission from the popup modal and redirects back to the current page.
    """
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or 'reservation_list'

    if request.method == 'POST':
        form = ReservationRequestForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                reservation = create_reservation_with_lock(
                    borrower=request.user,
                    equipment_id=form.cleaned_data['equipment'].pk,
                    start_date=form.cleaned_data['requested_start_date'],
                    end_date=form.cleaned_data['requested_end_date'],
                    purpose=form.cleaned_data['purpose'],
                )
                messages.success(
                    request,
                    f"Reservation #{reservation.pk} submitted! Awaiting Custodian review."
                )
            except (ReservationConflictError, ValidationError) as e:
                messages.error(request, str(e))
        else:
            for field, errors in form.errors.items():
                for err in errors:
                    messages.error(request, err)
        return redirect(next_url)

    return redirect('reservation_list')


@login_required
def reservation_detail_view(request, pk):
    reservation = get_object_or_404(
        Reservation.objects.select_related('borrower', 'equipment', 'reviewed_by'),
        pk=pk
    )

    # Permission check: borrowers can only see their own
    if request.user.is_borrower and reservation.borrower != request.user:
        messages.error(request, "Access denied.")
        return redirect('reservation_list')

    review_form = ReservationReviewForm() if request.user.is_custodian_or_admin and reservation.is_pending else None

    return render(request, 'reservations/reservation_detail.html', {
        'reservation': reservation,
        'review_form': review_form,
    })


@login_required
@custodian_or_admin_required
def reservation_review_view(request, pk):
    """
    Custodian/Administrator approval or rejection endpoint with mandatory review notes.
    """
    reservation = get_object_or_404(Reservation, pk=pk)

    if request.method == 'POST':
        form = ReservationReviewForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data['action']
            notes = form.cleaned_data['review_notes']

            try:
                if action == 'approve':
                    approve_reservation_service(reservation.pk, request.user, notes)
                    messages.success(request, f"Reservation #{reservation.pk} has been APPROVED.")
                elif action == 'reject':
                    reject_reservation_service(reservation.pk, request.user, notes)
                    messages.warning(request, f"Reservation #{reservation.pk} has been REJECTED.")
            except (ReservationConflictError, ValidationError) as e:
                messages.error(request, str(e))
        else:
            messages.error(request, "Review notes are mandatory to approve or reject a reservation.")

    return redirect('reservation_detail', pk=reservation.pk)


@login_required
def reservation_cancel_view(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk)

    # Only borrower owner or staff can cancel
    if reservation.borrower != request.user and not request.user.is_custodian_or_admin:
        messages.error(request, "Access denied.")
        return redirect('reservation_list')

    if reservation.status != Reservation.Status.PENDING:
        messages.error(request, f"Cannot cancel reservation in '{reservation.status}' state.")
        return redirect('reservation_detail', pk=reservation.pk)

    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=['status', 'updated_at'])
    messages.info(request, f"Reservation #{reservation.pk} has been cancelled.")
    return redirect('reservation_detail', pk=reservation.pk)


# ==========================================
# Issuance & Return Management
# ==========================================

@login_required
def issuance_list_view(request):
    """
    Lists equipment borrowings (active, returned, overdue) with automatic overdue synchronization.
    """
    # Background sync overdue items when loading the list
    monitor_and_sync_overdue_borrowings()

    queryset = BorrowingRecord.objects.select_related(
        'equipment', 'borrower', 'issued_by', 'returned_by_custodian'
    ).all()

    if request.user.is_borrower:
        queryset = queryset.filter(borrower=request.user)
    elif request.user.is_custodian and request.user.assigned_categories.exists():
        queryset = queryset.filter(equipment__category__in=request.user.assigned_categories.all())

    status = request.GET.get('status')
    if status in [s[0] for s in BorrowingRecord.Status.choices]:
        queryset = queryset.filter(status=status)

    q = request.GET.get('q')
    if q:
        queryset = queryset.filter(
            Q(equipment__asset_code__icontains=q) |
            Q(equipment__name__icontains=q) |
            Q(borrower__username__icontains=q) |
            Q(borrower__first_name__icontains=q) |
            Q(borrower__last_name__icontains=q)
        )

    # Prioritize overdue borrowings needing urgent intervention at the top
    queryset = queryset.annotate(
        urgency_priority=Case(
            When(status=BorrowingRecord.Status.OVERDUE, then=0),
            When(status=BorrowingRecord.Status.ACTIVE, then=1),
            default=2,
            output_field=IntegerField(),
        )
    ).order_by('urgency_priority', 'expected_return_date', '-issued_at')

    paginator = Paginator(queryset, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'reservations/issuance_list.html', {
        'page_obj': page_obj,
        'selected_status': status or '',
        'q': q or '',
        'statuses': BorrowingRecord.Status.choices,
    })


@login_required
@custodian_or_admin_required
def issue_equipment_view(request):
    """
    Release equipment to borrower (supports direct release or fulfilling an approved reservation).
    """
    reservation_id = request.GET.get('reservation')
    equipment_id = request.GET.get('equipment')
    reservation = None

    initial = {
        'condition_on_release': Equipment.Condition.GOOD,
        'expected_return_date': timezone.now() + timezone.timedelta(days=1),
    }

    if reservation_id:
        reservation = get_object_or_404(Reservation, pk=reservation_id)
        equipment_id = reservation.equipment_id
        initial['borrower'] = reservation.borrower
        initial['expected_return_date'] = reservation.requested_end_date

    selected_equipment = None
    if equipment_id:
        selected_equipment = get_object_or_404(Equipment, pk=equipment_id)
        initial['condition_on_release'] = selected_equipment.condition

    if request.method == 'POST':
        form = IssuanceForm(request.POST)
        if form.is_valid():
            try:
                borrowing = issue_equipment_service(
                    equipment_id=selected_equipment.pk if selected_equipment else int(request.POST.get('equipment_id')),
                    borrower=form.cleaned_data['borrower'],
                    issued_by=request.user,
                    expected_return_date=form.cleaned_data['expected_return_date'],
                    condition_on_release=form.cleaned_data['condition_on_release'],
                    release_notes=form.cleaned_data['release_notes'],
                    reservation_id=reservation.pk if reservation else None,
                )
                messages.success(
                    request,
                    f"Equipment '{borrowing.equipment.asset_code}' released to {borrowing.borrower.get_full_name() or borrowing.borrower.username}. Print or share the Return QR Pass below."
                )
                return redirect('borrowing_return_qr', pk=borrowing.pk)
            except ValidationError as e:
                messages.error(request, str(e))
                form.add_error(None, str(e))
    else:
        form = IssuanceForm(initial=initial)

    available_equipment = Equipment.objects.filter(is_active=True).exclude(status=Equipment.Status.BORROWED)

    return render(request, 'reservations/issuance_form.html', {
        'form': form,
        'reservation': reservation,
        'selected_equipment': selected_equipment,
        'available_equipment': available_equipment,
    })


@login_required
@custodian_or_admin_required
def return_equipment_view(request, pk):
    """
    Processes physical return, records condition, and updates inventory status.
    """
    borrowing = get_object_or_404(
        BorrowingRecord.objects.select_related('equipment', 'borrower'),
        pk=pk
    )

    if borrowing.status == BorrowingRecord.Status.RETURNED:
        messages.info(request, f"Borrowing record #{borrowing.pk} was already marked as returned.")
        return redirect('issuance_list')

    if request.method == 'POST':
        form = ReturnProcessingForm(request.POST)
        if form.is_valid():
            try:
                return_equipment_service(
                    borrowing_id=borrowing.pk,
                    returned_by_custodian=request.user,
                    condition_on_return=form.cleaned_data['condition_on_return'],
                    return_notes=form.cleaned_data['return_notes'],
                )
                messages.success(
                    request,
                    f"Equipment '{borrowing.equipment.asset_code}' marked as RETURNED. Inventory availability restored."
                )
                return redirect('issuance_list')
            except ValidationError as e:
                messages.error(request, str(e))
    else:
        form = ReturnProcessingForm(initial={'condition_on_return': borrowing.equipment.condition})

    return render(request, 'reservations/return_form.html', {
        'borrowing': borrowing,
        'form': form,
    })


@login_required
def borrowing_return_qr_view(request, pk):
    """
    Displays a printable/scannable Return QR Pass for a specific borrowing record.
    Accessible to the borrower and staff (custodian/admin).
    """
    borrowing = get_object_or_404(
        BorrowingRecord.objects.select_related('equipment', 'borrower', 'issued_by'),
        pk=pk,
    )
    if borrowing.borrower != request.user and not request.user.is_custodian_or_admin:
        return HttpResponseForbidden("Access denied.")

    return_url = request.build_absolute_uri(reverse('return_equipment', args=[borrowing.pk]))
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(return_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1E1B4B", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode("ascii")

    if request.GET.get('format') == 'json':
        return JsonResponse({
            'id': borrowing.pk,
            'asset_code': borrowing.equipment.asset_code,
            'equipment_name': borrowing.equipment.name,
            'borrower_name': borrowing.borrower.get_full_name() or borrowing.borrower.username,
            'expected_return_date': borrowing.expected_return_date.strftime('%b %d, %Y %H:%M'),
            'location': borrowing.equipment.location,
            'status': borrowing.status,
            'is_overdue': borrowing.is_overdue,
            'qr_base64': qr_base64,
            'return_url': reverse('return_equipment', args=[borrowing.pk]) if request.user.is_custodian_or_admin and not borrowing.returned_at else '',
        })

    return render(request, 'reservations/borrowing_qr.html', {
        'borrowing': borrowing,
        'qr_base64': qr_base64,
        'return_url': return_url,
    })


@login_required
def borrowing_redirect_view(request, pk):
    """
    Backwards-compatible redirect for legacy /borrowings/<pk>/ notification links.
    """
    borrowing = get_object_or_404(BorrowingRecord, pk=pk)
    if not borrowing.returned_at:
        return redirect('borrowing_return_qr', pk=borrowing.pk)
    return redirect('issuance_list')


# ==========================================
# In-App Notifications
# ==========================================

@login_required
def notification_list_view(request):
    return redirect('dashboard')


@login_required
def notification_mark_read_view(request, pk=None):
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or 'dashboard'
    if pk:
        notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
        notification.is_read = True
        notification.save(update_fields=['is_read'])
        if notification.action_url:
            return redirect(notification.action_url)
    else:
        # Mark all read
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")

    return redirect(next_url)
