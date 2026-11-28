from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User
from accounts.permissions import IsAdministratorUser, IsCustodianOrAdminUser, IsBorrowerUser


class UserModelAndRoleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_test',
            password='password123',
            role=User.Role.ADMIN
        )
        self.custodian = User.objects.create_user(
            username='custodian_test',
            password='password123',
            role=User.Role.CUSTODIAN
        )
        self.borrower = User.objects.create_user(
            username='borrower_test',
            password='password123',
            role=User.Role.BORROWER
        )

    def test_user_role_properties(self):
        self.assertTrue(self.admin.is_administrator)
        self.assertFalse(self.admin.is_custodian)
        self.assertFalse(self.admin.is_borrower)

        self.assertFalse(self.custodian.is_administrator)
        self.assertTrue(self.custodian.is_custodian)
        self.assertTrue(self.custodian.is_custodian_or_admin)

        self.assertFalse(self.borrower.is_administrator)
        self.assertFalse(self.borrower.is_custodian)
        self.assertTrue(self.borrower.is_borrower)

    def test_web_role_based_access(self):
        client = Client()

        # Unauthenticated access redirects to login
        response = client.get(reverse('user_list'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

        # Borrower denied access to staff user list
        client.login(username='borrower_test', password='password123')
        response = client.get(reverse('user_list'))
        self.assertEqual(response.status_code, 403)

        # Admin granted access
        client.login(username='admin_test', password='password123')
        response = client.get(reverse('user_list'))
        self.assertEqual(response.status_code, 200)
