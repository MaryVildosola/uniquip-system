from datetime import timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from accounts.models import User
from inventory.models import Category, Equipment
from reservations.models import Reservation, BorrowingRecord, Notification
from reservations.services import (
    create_reservation_with_lock, approve_reservation_service,
    reject_reservation_service, issue_equipment_service,
    return_equipment_service, ReservationConflictError,
    monitor_and_sync_overdue_borrowings
)


class ReservationWorkflowAndConflictTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Test Category', code='TEST')
        self.equipment = Equipment.objects.create(
            asset_code='EQ-CONF-101',
            name='Precision Oscilloscope',
            category=self.category,
            location='Room 101',
            condition=Equipment.Condition.GOOD,
            status=Equipment.Status.AVAILABLE,
        )
        self.borrower1 = User.objects.create_user(
            username='borrower1', password='password123', role=User.Role.BORROWER
        )
        self.borrower2 = User.objects.create_user(
            username='borrower2', password='password123', role=User.Role.BORROWER
        )
        self.custodian = User.objects.create_user(
            username='custodian1', password='password123', role=User.Role.CUSTODIAN
        )

    def test_valid_reservation_creation(self):
        now = timezone.now()
        start = now + timedelta(days=2)
        end = now + timedelta(days=4)

        res = create_reservation_with_lock(
            borrower=self.borrower1,
            equipment_id=self.equipment.pk,
            start_date=start,
            end_date=end,
            purpose='Capstone experiment'
        )
        self.assertEqual(res.status, Reservation.Status.PENDING)
        self.assertEqual(res.borrower, self.borrower1)

        # Check in-app notification created
        self.assertTrue(Notification.objects.filter(recipient=self.borrower1).exists())

    def test_invalid_dates_rejected(self):
        now = timezone.now()
        # Start after end
        with self.assertRaises(ValidationError):
            create_reservation_with_lock(
                borrower=self.borrower1,
                equipment_id=self.equipment.pk,
                start_date=now + timedelta(days=5),
                end_date=now + timedelta(days=2),
                purpose='Invalid time'
            )

        # End in the past
        with self.assertRaises(ValidationError):
            create_reservation_with_lock(
                borrower=self.borrower1,
                equipment_id=self.equipment.pk,
                start_date=now - timedelta(days=5),
                end_date=now - timedelta(days=2),
                purpose='Past time'
            )

    def test_concurrent_conflict_prevention(self):
        """
        Verify that overlapping bookings are immediately rejected by conflict detection.
        """
        now = timezone.now()
        start1 = now + timedelta(days=3)
        end1 = now + timedelta(days=6)

        # 1. First booking succeeds
        res1 = create_reservation_with_lock(
            borrower=self.borrower1,
            equipment_id=self.equipment.pk,
            start_date=start1,
            end_date=end1,
            purpose='First booking'
        )

        # 2. Overlapping booking 1: starts inside first booking window
        with self.assertRaises(ReservationConflictError):
            create_reservation_with_lock(
                borrower=self.borrower2,
                equipment_id=self.equipment.pk,
                start_date=now + timedelta(days=4),
                end_date=now + timedelta(days=7),
                purpose='Conflicting booking overlapping end'
            )

        # 3. Overlapping booking 2: completely encompasses first booking window
        with self.assertRaises(ReservationConflictError):
            create_reservation_with_lock(
                borrower=self.borrower2,
                equipment_id=self.equipment.pk,
                start_date=now + timedelta(days=2),
                end_date=now + timedelta(days=7),
                purpose='Conflicting booking encompassing'
            )

        # 4. Non-overlapping booking succeeds (after end of first booking)
        res2 = create_reservation_with_lock(
            borrower=self.borrower2,
            equipment_id=self.equipment.pk,
            start_date=now + timedelta(days=7),
            end_date=now + timedelta(days=9),
            purpose='Non-conflicting booking'
        )
        self.assertEqual(res2.status, Reservation.Status.PENDING)

    def test_approval_and_rejection_workflow(self):
        now = timezone.now()
        res = create_reservation_with_lock(
            borrower=self.borrower1,
            equipment_id=self.equipment.pk,
            start_date=now + timedelta(days=1),
            end_date=now + timedelta(days=2),
            purpose='Seminar demonstration'
        )

        # Mandatory review notes validation
        with self.assertRaises(ValidationError):
            approve_reservation_service(res.pk, self.custodian, review_notes="")

        # Successful approval
        approved_res = approve_reservation_service(
            res.pk, self.custodian, review_notes="Approved for Lab Hall Room 101."
        )
        self.assertEqual(approved_res.status, Reservation.Status.APPROVED)
        self.assertEqual(approved_res.reviewed_by, self.custodian)

        # Equipment marked as Reserved
        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, Equipment.Status.RESERVED)

    def test_issuance_and_return_cycle(self):
        now = timezone.now()
        expected_return = now + timedelta(days=2)

        # 1. Issue equipment
        borrowing = issue_equipment_service(
            equipment_id=self.equipment.pk,
            borrower=self.borrower1,
            issued_by=self.custodian,
            expected_return_date=expected_return,
            condition_on_release=Equipment.Condition.GOOD,
            release_notes='Issued with complete accessory kit.'
        )
        self.assertEqual(borrowing.status, BorrowingRecord.Status.ACTIVE)

        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, Equipment.Status.BORROWED)

        # 2. Return equipment in Fair condition
        returned_borrowing = return_equipment_service(
            borrowing_id=borrowing.pk,
            returned_by_custodian=self.custodian,
            condition_on_return=Equipment.Condition.FAIR,
            return_notes='Returned with minor cosmetic scratch.'
        )
        self.assertEqual(returned_borrowing.status, BorrowingRecord.Status.RETURNED)
        self.assertIsNotNone(returned_borrowing.returned_at)

        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, Equipment.Status.AVAILABLE)
        self.assertEqual(self.equipment.condition, Equipment.Condition.FAIR)

    def test_overdue_monitoring(self):
        now = timezone.now()
        past_due = now - timedelta(hours=5)

        # Manually create borrowing record in past
        b = BorrowingRecord.objects.create(
            equipment=self.equipment,
            borrower=self.borrower1,
            issued_by=self.custodian,
            issued_at=now - timedelta(days=2),
            expected_return_date=past_due,
            status=BorrowingRecord.Status.ACTIVE
        )

        self.assertTrue(b.is_overdue)

        # Trigger monitoring sync
        count = monitor_and_sync_overdue_borrowings()
        self.assertGreaterEqual(count, 1)

        b.refresh_from_db()
        self.assertEqual(b.status, BorrowingRecord.Status.OVERDUE)

        # Overdue alert notification generated
        self.assertTrue(Notification.objects.filter(
            recipient=self.borrower1,
            notification_type=Notification.NotificationType.OVERDUE
        ).exists())
