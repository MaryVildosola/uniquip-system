from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Case, When, IntegerField
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from accounts.models import User
from accounts.permissions import admin_required, custodian_or_admin_required
from inventory.forms import EquipmentForm, CategoryForm
from inventory.models import Equipment, Category
from reservations.models import Reservation, BorrowingRecord


@login_required
def equipment_list_view(request):
    """
    Responsive, clean Equipment Registry table with search, category/condition/status filtering,
    soft-deactivation toggle, and compact action icons.
    """
    queryset = Equipment.objects.select_related('category').all()

    if request.user.role == User.Role.STUDENT:
        queryset = queryset.filter(access_level=Equipment.AccessLevel.ALL, is_active=True)
    elif request.user.is_custodian and request.user.assigned_categories.exists():
        queryset = queryset.filter(category__in=request.user.assigned_categories.all())

    # Search filter
    q = request.GET.get('q')
    if q:
        queryset = queryset.filter(
            Q(asset_code__icontains=q) |
            Q(name__icontains=q) |
            Q(serial_number__icontains=q) |
            Q(location__icontains=q) |
            Q(item_type__icontains=q) |
            Q(category__name__icontains=q)
        )

    # Category filter
    category_id = request.GET.get('category')
    if category_id:
        queryset = queryset.filter(category_id=category_id)

    # Condition filter
    condition = request.GET.get('condition')
    if condition in [c[0] for c in Equipment.Condition.choices]:
        queryset = queryset.filter(condition=condition)

    # Status filter
    status = request.GET.get('status')
    if status in [s[0] for s in Equipment.Status.choices]:
        queryset = queryset.filter(status=status)

    # Active filter (default to all or active)
    active_filter = request.GET.get('active')
    if active_filter == 'active':
        queryset = queryset.filter(is_active=True)
    elif active_filter == 'inactive':
        queryset = queryset.filter(is_active=False)

    # Prioritize critical conditions needing urgent intervention at the top
    queryset = queryset.annotate(
        urgency_priority=Case(
            When(Q(condition=Equipment.Condition.DAMAGED), then=0),
            When(Q(condition=Equipment.Condition.MAINTENANCE), then=1),
            When(Q(condition=Equipment.Condition.FAIR), then=2),
            default=3,
            output_field=IntegerField(),
        )
    ).order_by('urgency_priority', '-created_at')

    paginator = Paginator(queryset, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    if request.user.is_custodian and request.user.assigned_categories.exists():
        categories = request.user.assigned_categories.all()
    else:
        categories = Category.objects.all()

    return render(request, 'inventory/equipment_list.html', {
        'page_obj': page_obj,
        'categories': categories,
        'q': q or '',
        'selected_category': category_id or '',
        'selected_condition': condition or '',
        'selected_status': status or '',
        'selected_active': active_filter or '',
        'conditions': Equipment.Condition.choices,
        'statuses': Equipment.Status.choices,
    })


@login_required
def equipment_detail_view(request, pk):
    equipment = get_object_or_404(Equipment.objects.select_related('category'), pk=pk)

    if request.user.role == User.Role.STUDENT and equipment.access_level == Equipment.AccessLevel.FACULTY_ONLY:
        return HttpResponseForbidden("Access denied: Faculty-only equipment.")
    if request.user.is_custodian and request.user.assigned_categories.exists():
        if not request.user.assigned_categories.filter(pk=equipment.category_id).exists():
            return HttpResponseForbidden("Access denied: Equipment is outside your assigned categories.")

    # Recent reservations & borrowings (borrowers only see their own)
    recent_reservations = Reservation.objects.filter(equipment=equipment).select_related('borrower')
    recent_borrowings = BorrowingRecord.objects.filter(equipment=equipment).select_related('borrower', 'issued_by')
    if request.user.is_borrower:
        recent_reservations = recent_reservations.filter(borrower=request.user)
        recent_borrowings = recent_borrowings.filter(borrower=request.user)

    recent_reservations = recent_reservations[:5]
    recent_borrowings = recent_borrowings[:5]

    return render(request, 'inventory/equipment_detail.html', {
        'equipment': equipment,
        'recent_reservations': recent_reservations,
        'recent_borrowings': recent_borrowings,
    })


@login_required
@custodian_or_admin_required
def equipment_create_view(request):
    if request.method == 'POST':
        form = EquipmentForm(request.POST)
        if form.is_valid():
            equipment = form.save()
            messages.success(request, f"Equipment '{equipment.name}' ({equipment.asset_code}) added successfully with auto-generated QR code.")
            return redirect('equipment_detail', pk=equipment.pk)
    else:
        form = EquipmentForm()

    return render(request, 'inventory/equipment_form.html', {
        'form': form,
        'title': 'Add New Equipment Item',
        'is_edit': False,
    })


@login_required
@custodian_or_admin_required
def equipment_update_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if request.user.is_custodian and request.user.assigned_categories.exists():
        if not request.user.assigned_categories.filter(pk=equipment.category_id).exists():
            return HttpResponseForbidden("Access denied: Equipment is outside your assigned categories.")
    if request.method == 'POST':
        form = EquipmentForm(request.POST, instance=equipment)
        if form.is_valid():
            equipment = form.save()
            messages.success(request, f"Equipment '{equipment.asset_code}' updated successfully.")
            return redirect('equipment_detail', pk=equipment.pk)
    else:
        form = EquipmentForm(instance=equipment)

    return render(request, 'inventory/equipment_form.html', {
        'form': form,
        'title': f"Edit Equipment: {equipment.asset_code}",
        'is_edit': True,
        'equipment': equipment,
    })


@login_required
@custodian_or_admin_required
def equipment_toggle_active_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if request.user.is_custodian and request.user.assigned_categories.exists():
        if not request.user.assigned_categories.filter(pk=equipment.category_id).exists():
            return HttpResponseForbidden("Access denied: Equipment is outside your assigned categories.")
    if equipment.is_active:
        equipment.soft_deactivate()
        messages.warning(request, f"Equipment '{equipment.asset_code}' has been soft-deactivated.")
    else:
        equipment.reactivate()
        messages.success(request, f"Equipment '{equipment.asset_code}' has been reactivated.")
    return redirect('equipment_detail', pk=equipment.pk)


@login_required
def equipment_qr_badge_view(request, pk):
    """
    Renders an HCI-optimized printable QR code asset tag badge formatted
    for standard label sheets or high-resolution badge printing.
    """
    equipment = get_object_or_404(Equipment.objects.select_related('category'), pk=pk)
    if request.user.role == User.Role.STUDENT and equipment.access_level == Equipment.AccessLevel.FACULTY_ONLY:
        return HttpResponseForbidden("Access denied: Faculty-only equipment.")
    return render(request, 'inventory/qr_badge.html', {
        'equipment': equipment,
    })


@login_required
@admin_required
def category_list_view(request):
    if request.user.is_custodian and request.user.assigned_categories.exists():
        categories = request.user.assigned_categories.all()
    else:
        categories = Category.objects.all()
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f"Category '{cat.name}' created.")
            return redirect('category_list')
    else:
        form = CategoryForm()

    return render(request, 'inventory/category_list.html', {
        'categories': categories,
        'form': form,
    })
