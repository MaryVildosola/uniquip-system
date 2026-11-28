from django.core.management.base import BaseCommand
from reservations.services import monitor_and_sync_overdue_borrowings


class Command(BaseCommand):
    help = 'Scans active borrowing records and updates overdue status past scheduled expected return date'

    def handle(self, *args, **options):
        count = monitor_and_sync_overdue_borrowings()
        self.stdout.write(self.style.SUCCESS(f'Successfully checked overdue equipment. Flagged/synced {count} overdue records.'))
