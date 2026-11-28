from datetime import timedelta
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from accounts.models import User
from inventory.models import Category, Equipment


class APIEndpointTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Computing', code='IT', icon='bi-laptop')
        self.equipment = Equipment.objects.create(
            asset_code='UNIV-TEST-001',
            name='MacBook Pro M3 Max',
            category=self.category,
            location='CS Lab 1',
            condition=Equipment.Condition.GOOD,
            status=Equipment.Status.AVAILABLE,
        )
        self.borrower = User.objects.create_user(
            username='api_borrower', password='password123', role=User.Role.BORROWER
        )
        self.custodian = User.objects.create_user(
            username='api_custodian', password='password123', role=User.Role.CUSTODIAN
        )

    def test_login_api(self):
        url = reverse('api-login')
        response = self.client.post(url, {
            'username': 'api_borrower',
            'password': 'password123'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('token', response.data)
        self.assertEqual(response.data['user']['username'], 'api_borrower')

    def test_equipment_lookup_by_qr_code(self):
        self.client.force_authenticate(user=self.borrower)

        url = reverse('api-equipment-lookup-qr')
        response = self.client.get(f"{url}?code=UNIV-TEST-001")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['asset_code'], 'UNIV-TEST-001')
        self.assertEqual(response.data['name'], 'MacBook Pro M3 Max')

    def test_reservation_creation_and_conflict_via_api(self):
        self.client.force_authenticate(user=self.borrower)

        now = timezone.now()
        start = (now + timedelta(days=2)).isoformat()
        end = (now + timedelta(days=4)).isoformat()

        url = reverse('api-reservation-list')
        response = self.client.post(url, {
            'equipment_id': self.equipment.pk,
            'requested_start_date': start,
            'requested_end_date': end,
            'purpose': 'Mobile app testing'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'Pending')

        # Test conflicting reservation submission fails with 409 Conflict
        conflict_response = self.client.post(url, {
            'equipment_id': self.equipment.pk,
            'requested_start_date': (now + timedelta(days=3)).isoformat(),
            'requested_end_date': (now + timedelta(days=5)).isoformat(),
            'purpose': 'Conflicting request'
        }, format='json')

        self.assertEqual(conflict_response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(conflict_response.data.get('conflict'))

    def test_openapi_schema_endpoint(self):
        url = reverse('schema')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
