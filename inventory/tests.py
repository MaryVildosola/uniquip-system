import os
from django.test import TestCase
from inventory.models import Category, Equipment


class EquipmentModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name='Test Electronics',
            code='TST',
            icon='bi-cpu'
        )
        self.equipment = Equipment.objects.create(
            asset_code='TEST-EQ-001',
            name='Test Digital Multimeter',
            category=self.category,
            location='Physics Lab 1',
            condition=Equipment.Condition.GOOD,
            status=Equipment.Status.AVAILABLE
        )

    def test_equipment_creation_and_qr_generation(self):
        self.assertEqual(self.equipment.asset_code, 'TEST-EQ-001')
        self.assertTrue(self.equipment.is_available)
        self.assertTrue(self.equipment.is_active)
        # Verify QR code image generated
        self.assertTrue(bool(self.equipment.qr_code_image))
        self.assertTrue(os.path.exists(self.equipment.qr_code_image.path))

    def test_soft_deactivation_and_reactivation(self):
        self.equipment.soft_deactivate()
        self.assertFalse(self.equipment.is_active)
        self.assertEqual(self.equipment.status, Equipment.Status.DEACTIVATED)
        self.assertFalse(self.equipment.is_available)

        self.equipment.reactivate()
        self.assertTrue(self.equipment.is_active)
        self.assertEqual(self.equipment.status, Equipment.Status.AVAILABLE)
        self.assertTrue(self.equipment.is_available)
