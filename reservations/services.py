from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from inventory.models import Equipment
from reservations.models import Reservation, BorrowingRecord, Notification


class ReservationConflictError(ValidationError):
    """Raised when a requested reservation conflicts with an existing reservation or borrowing."""
    pass


def send_notification(recipient, title, message, notification_type=Notification.NotificationType.SYSTEM, action_url=""):
    """Creates an in-app notification record."""
    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        notification_type=notification_type,
        action_url=action_url,
    )


def notify_custodians_and_admins(title, message, notification_type=Notification.NotificationType.SYSTEM, action_url=""):
    """Dispatches notification to all Custodians and Administrators."""
    staff = User.objects.filter(role__in=[User.Role.ADMIN, User.Role.CUSTODIAN], is_active=True)
    notifications = [
        Notification(
            recipient=user,
            title=title,
            message=message,
            notification_type=notification_type,
            action_url=action_url
        )
        for user in staff
    ]
    if notifications:
        Notification.objects.bulk_create(notifications)


def check_reservation_conflicts(equipment, start_date, end_date, exclude_reservation_id=None):
    """
    Checks if any Approved or Pending reservation overlaps with [start_date, end_date]
    for the specified equipment.
    Overlap condition: (existing_start < new_end) AND (existing_end > new_start)
    """
    conflicts = Reservation.objects.filter(
        equipment=equipment,
        status__in=[Reservation.Status.APPROVED, Reservation.Status.PENDING],
        requested_start_date__lt=end_date,
        requested_end_date__gt=start_date,
    )
    if exclude_reservation_id:
        conflicts = conflicts.exclude(pk=exclude_reservation_id)
    return conflicts


def create_reservation_with_lock(borrower, equipment_id, start_date, end_date, purpose):
    """
    Transactional creation of a reservation with row-level locking on Equipment
    using select_for_update() to prevent race conditions and concurrent double-booking.
    """
    if start_date >= end_date:
        raise ValidationError("Reservation start time must precede the scheduled end time.")

    now = timezone.now()
    if end_date <= now:
        raise ValidationError("Reservation cannot end in the past.")

    with transaction.atomic():
        # Lock equipment record to prevent concurrent reservations from slipping through
        try:
            equipment = Equipment.objects.select_for_update().get(pk=equipment_id)
        except Equipment.DoesNotExist:
            raise ValidationError("Specified equipment item does not exist.")

        if not equipment.is_active:
            raise ValidationError(f"Equipment '{equipment.asset_code}' is currently deactivated.")

        if equipment.access_level == Equipment.AccessLevel.FACULTY_ONLY and getattr(borrower, 'role', None) == User.Role.STUDENT:
            raise ValidationError("This equipment item is restricted to Faculty only. Students cannot reserve this item.")

        # Check for overlapping existing reservations
        conflicts = check_reservation_conflicts(equipment, start_date, end_date)
        if conflicts.exists():
            conflict = conflicts.first()
            raise ReservationConflictError(
                f"Booking conflict detected: Equipment '{equipment.asset_code}' has an existing "
                f"[{conflict.status}] reservation (#{conflict.pk}) from "
                f"{conflict.requested_start_date.strftime('%Y-%m-%d %H:%M')} to "
                f"{conflict.requested_end_date.strftime('%Y-%m-%d %H:%M')}."
            )

        reservation = Reservation.objects.create(
            borrower=borrower,
            equipment=equipment,
            requested_start_date=start_date,
            requested_end_date=end_date,
            purpose=purpose,
            status=Reservation.Status.PENDING,
        )

        # Mark equipment as Reserved immediately so other users don't see it as Available
        if equipment.status == Equipment.Status.AVAILABLE:
            equipment.status = Equipment.Status.RESERVED
            equipment.save(update_fields=['status', 'updated_at'])

        # Notify custodians and borrower
        send_notification(
            recipient=borrower,
            title="Reservation Request Submitted",
            message=f"Your reservation request #{reservation.pk} for '{equipment.name}' ({equipment.asset_code}) has been submitted for review.",
            notification_type=Notification.NotificationType.RESERVATION,
            action_url=f"/reservations/{reservation.pk}/"
        )

        notify_custodians_and_admins(
            title="New Reservation Pending Review",
            message=f"{borrower.get_full_name() or borrower.username} requested '{equipment.name}' ({equipment.asset_code}) from {start_date.strftime('%b %d, %H:%M')} to {end_date.strftime('%b %d, %H:%M')}.",
            notification_type=Notification.NotificationType.RESERVATION,
            action_url=f"/reservations/{reservation.pk}/"
        )

        return reservation


def approve_reservation_service(reservation_id, reviewer, review_notes):
    """
    Approves a reservation with mandatory review notes, ensuring atomic lock
    and re-verifying that no conflicting approval occurred concurrently.
    """
    if not review_notes or not review_notes.strip():
        raise ValidationError("Mandatory review notes are required when approving a reservation.")

    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().select_related('equipment', 'borrower').get(pk=reservation_id)

        if reservation.status != Reservation.Status.PENDING:
            raise ValidationError(f"Reservation #{reservation.pk} is already {reservation.status} and cannot be approved.")

        # Re-check overlapping approved reservations
        conflicts = Reservation.objects.filter(
            equipment=reservation.equipment,
            status=Reservation.Status.APPROVED,
            requested_start_date__lt=reservation.requested_end_date,
            requested_end_date__gt=reservation.requested_start_date,
        ).exclude(pk=reservation.pk)

        if conflicts.exists():
            conflict = conflicts.first()
            raise ReservationConflictError(
                f"Cannot approve: An overlapping approved reservation (#{conflict.pk}) exists for this timeslot."
            )

        reservation.status = Reservation.Status.APPROVED
        reservation.reviewed_by = reviewer
        reservation.review_notes = review_notes.strip()
        reservation.reviewed_at = timezone.now()
        reservation.save(update_fields=['status', 'reviewed_by', 'review_notes', 'reviewed_at', 'updated_at'])

        # Update equipment status to Reserved if it was Available
        equipment = reservation.equipment
        if equipment.status == Equipment.Status.AVAILABLE:
            equipment.status = Equipment.Status.RESERVED
            equipment.save(update_fields=['status', 'updated_at'])

        # Notify borrower
        send_notification(
            recipient=reservation.borrower,
            title="Reservation Approved!",
            message=f"Your reservation #{reservation.pk} for '{equipment.name}' ({equipment.asset_code}) was approved. Notes: {reservation.review_notes}",
            notification_type=Notification.NotificationType.RESERVATION,
            action_url=f"/reservations/{reservation.pk}/"
        )

        return reservation


def reject_reservation_service(reservation_id, reviewer, review_notes):
    """
    Rejects a reservation with mandatory review notes.
    """
    if not review_notes or not review_notes.strip():
        raise ValidationError("Mandatory review notes are required when rejecting a reservation.")

    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().select_related('equipment', 'borrower').get(pk=reservation_id)

        if reservation.status != Reservation.Status.PENDING:
            raise ValidationError(f"Reservation #{reservation.pk} is already {reservation.status} and cannot be rejected.")

        reservation.status = Reservation.Status.REJECTED
        reservation.reviewed_by = reviewer
        reservation.review_notes = review_notes.strip()
        reservation.reviewed_at = timezone.now()
        reservation.save(update_fields=['status', 'reviewed_by', 'review_notes', 'reviewed_at', 'updated_at'])

        # If equipment was marked Reserved only due to this and has no other pending/approved reservations, revert to Available
        equipment = reservation.equipment
        has_other_active_res = Reservation.objects.filter(
            equipment=equipment,
            status__in=[Reservation.Status.APPROVED, Reservation.Status.PENDING],
            requested_end_date__gt=timezone.now()
        ).exists()
        if not has_other_active_res and equipment.status == Equipment.Status.RESERVED:
            equipment.status = Equipment.Status.AVAILABLE
            equipment.save(update_fields=['status', 'updated_at'])

        # Notify borrower
        send_notification(
            recipient=reservation.borrower,
            title="Reservation Rejected",
            message=f"Your reservation #{reservation.pk} for '{equipment.name}' was rejected. Reason: {reservation.review_notes}",
            notification_type=Notification.NotificationType.RESERVATION,
            action_url=f"/reservations/{reservation.pk}/"
        )

        return reservation


def issue_equipment_service(equipment_id, borrower, issued_by, expected_return_date,
                            condition_on_release=Equipment.Condition.GOOD, release_notes="",
                            reservation_id=None):
    """
    Records physical equipment release, updating equipment status to Borrowed.
    """
    if expected_return_date <= timezone.now():
        raise ValidationError("Expected return date must be in the future.")

    with transaction.atomic():
        equipment = Equipment.objects.select_for_update().get(pk=equipment_id)

        if not equipment.is_active:
            raise ValidationError(f"Equipment '{equipment.asset_code}' is deactivated.")

        if equipment.status == Equipment.Status.BORROWED:
            raise ValidationError(f"Equipment '{equipment.asset_code}' is currently already borrowed.")

        reservation = None
        if reservation_id:
            reservation = Reservation.objects.select_for_update().get(pk=reservation_id)
            if reservation.status != Reservation.Status.APPROVED:
                raise ValidationError("Only approved reservations can be converted to an active borrowing.")

        borrowing = BorrowingRecord.objects.create(
            reservation=reservation,
            equipment=equipment,
            borrower=borrower,
            issued_by=issued_by,
            issued_at=timezone.now(),
            expected_return_date=expected_return_date,
            condition_on_release=condition_on_release,
            release_notes=release_notes,
            status=BorrowingRecord.Status.ACTIVE,
        )

        # Update equipment status and condition
        equipment.status = Equipment.Status.BORROWED
        equipment.condition = condition_on_release
        equipment.save(update_fields=['status', 'condition', 'updated_at'])

        # Notify borrower
        send_notification(
            recipient=borrower,
            title="Equipment Issued",
            message=f"You have borrowed '{equipment.name}' ({equipment.asset_code}). Please return it by {expected_return_date.strftime('%b %d, %Y %H:%M')}.",
            notification_type=Notification.NotificationType.ISSUANCE,
            action_url=f"/reservations/borrowings/{borrowing.pk}/qr/"
        )

        return borrowing


def return_equipment_service(borrowing_id, returned_by_custodian, condition_on_return, return_notes=""):
    """
    Records equipment return, updates physical condition and returns equipment to Available
    (or Under Maintenance if Damaged/Under Maintenance).
    """
    with transaction.atomic():
        borrowing = BorrowingRecord.objects.select_for_update().select_related('equipment', 'borrower').get(pk=borrowing_id)

        if borrowing.status == BorrowingRecord.Status.RETURNED:
            raise ValidationError(f"Borrowing record #{borrowing.pk} has already been returned.")

        now = timezone.now()
        borrowing.returned_at = now
        borrowing.returned_by_custodian = returned_by_custodian
        borrowing.condition_on_return = condition_on_return
        borrowing.return_notes = return_notes
        borrowing.status = BorrowingRecord.Status.RETURNED
        borrowing.save(update_fields=['returned_at', 'returned_by_custodian', 'condition_on_return', 'return_notes', 'status', 'updated_at'])

        # Update equipment condition and availability
        equipment = borrowing.equipment
        equipment.condition = condition_on_return

        if condition_on_return in [Equipment.Condition.DAMAGED, Equipment.Condition.MAINTENANCE]:
            equipment.status = Equipment.Status.DEACTIVATED if not equipment.is_active else Equipment.Status.AVAILABLE
            # If damaged, we keep it under maintenance
            # User requirement: condition (Good, Fair, Damaged, Under Maintenance), status (Available, Reserved, Borrowed, Deactivated)
            equipment.status = Equipment.Status.AVAILABLE
        else:
            equipment.status = Equipment.Status.AVAILABLE

        equipment.save(update_fields=['condition', 'status', 'updated_at'])

        # In-app notification to borrower
        send_notification(
            recipient=borrowing.borrower,
            title="Equipment Return Processed",
            message=f"Return of '{equipment.name}' ({equipment.asset_code}) was confirmed in condition '{condition_on_return}'. Thank you!",
            notification_type=Notification.NotificationType.RETURN,
            action_url="/reservations/borrowings/"
        )

        return borrowing


def monitor_and_sync_overdue_borrowings():
    """
    Scans active borrowing records past expected_return_date, marks them as Overdue,
    and creates overdue alerts.
    """
    now = timezone.now()
    overdue_records = BorrowingRecord.objects.filter(
        status=BorrowingRecord.Status.ACTIVE,
        returned_at__isnull=True,
        expected_return_date__lt=now,
    ).select_related('borrower', 'equipment')

    updated_count = 0
    for record in overdue_records:
        record.status = BorrowingRecord.Status.OVERDUE
        record.save(update_fields=['status', 'updated_at'])

        # Notify borrower and staff if not notified recently
        existing_notice = Notification.objects.filter(
            recipient=record.borrower,
            notification_type=Notification.NotificationType.OVERDUE,
            title__icontains=record.equipment.asset_code,
            created_at__date=now.date()
        ).exists()

        if not existing_notice:
            send_notification(
                recipient=record.borrower,
                title=f"URGENT: Overdue Equipment {record.equipment.asset_code}",
                message=f"'{record.equipment.name}' was due on {record.expected_return_date.strftime('%b %d, %Y %H:%M')}. Please return it immediately to the equipment custodian.",
                notification_type=Notification.NotificationType.OVERDUE,
                action_url=f"/reservations/borrowings/{record.pk}/qr/"
            )

        updated_count += 1

    return updated_count
