from django.conf import settings
from django.db import models
from django.utils import timezone
from inventory.models import Equipment


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        APPROVED = 'Approved', 'Approved'
        REJECTED = 'Rejected', 'Rejected'
        CANCELLED = 'Cancelled', 'Cancelled'

    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reservations',
        help_text='User requesting the reservation'
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='reservations',
        help_text='Equipment item to reserve'
    )
    requested_start_date = models.DateTimeField(help_text='Scheduled start of borrowing period')
    requested_end_date = models.DateTimeField(help_text='Scheduled return deadline')
    purpose = models.TextField(help_text='Academic purpose, course subject, research or event details')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )
    review_notes = models.TextField(
        blank=True,
        null=True,
        help_text='Mandatory notes from Custodian or Administrator upon approval/rejection'
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_reservations'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['equipment', 'status']),
            models.Index(fields=['requested_start_date', 'requested_end_date']),
        ]

    def __str__(self):
        return f"Reservation #{self.pk} - {self.equipment.asset_code} ({self.borrower.username}) [{self.status}]"

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED


class BorrowingRecord(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'Active', 'Active'
        RETURNED = 'Returned', 'Returned'
        OVERDUE = 'Overdue', 'Overdue'

    reservation = models.OneToOneField(
        Reservation,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='issuance_record',
        help_text='Originating reservation request (if applicable)'
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='borrowing_records'
    )
    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='borrowings'
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='issued_borrowings'
    )
    issued_at = models.DateTimeField(default=timezone.now)
    expected_return_date = models.DateTimeField(help_text='Agreed scheduled return date and time')
    condition_on_release = models.CharField(
        max_length=30,
        choices=Equipment.Condition.choices,
        default=Equipment.Condition.GOOD
    )
    release_notes = models.TextField(blank=True, help_text='Special remarks, included cables or parts at release')

    returned_at = models.DateTimeField(null=True, blank=True)
    returned_by_custodian = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='received_returns'
    )
    condition_on_return = models.CharField(
        max_length=30,
        choices=Equipment.Condition.choices,
        null=True,
        blank=True
    )
    return_notes = models.TextField(blank=True, help_text='Custodian inspection notes upon physical return')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-issued_at']
        indexes = [
            models.Index(fields=['equipment', 'status']),
            models.Index(fields=['borrower', 'status']),
            models.Index(fields=['expected_return_date']),
        ]

    def __str__(self):
        return f"Borrowing #{self.pk} - {self.equipment.asset_code} by {self.borrower.username} [{self.status}]"

    @property
    def is_overdue(self):
        if not self.returned_at and timezone.now() > self.expected_return_date:
            return True
        return self.status == self.Status.OVERDUE

    @property
    def time_remaining_or_overdue(self):
        now = timezone.now()
        if self.returned_at:
            return "Returned"
        if now > self.expected_return_date:
            diff = now - self.expected_return_date
            hours = int(diff.total_seconds() // 3600)
            days = hours // 24
            if days > 0:
                return f"{days}d {hours % 24}h overdue"
            return f"{hours}h overdue"
        diff = self.expected_return_date - now
        hours = int(diff.total_seconds() // 3600)
        days = hours // 24
        if days > 0:
            return f"{days}d {hours % 24}h left"
        return f"{hours}h left"


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        RESERVATION = 'Reservation', 'Reservation Update'
        ISSUANCE = 'Issuance', 'Equipment Issued'
        RETURN = 'Return', 'Equipment Returned'
        RETURN_REMINDER = 'Reminder', 'Return Due Reminder'
        OVERDUE = 'Overdue', 'Overdue Alert'
        SYSTEM = 'System', 'System Notification'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM
    )
    is_read = models.BooleanField(default=False, db_index=True)
    action_url = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification to {self.recipient.username}: {self.title}"
