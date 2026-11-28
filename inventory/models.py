import io
import qrcode
from PIL import Image, ImageDraw, ImageFont
from django.core.files.base import ContentFile
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True, help_text='Short prefix for assets (e.g. LAB, IT, AUD)')
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='bi-box-seam', help_text='Bootstrap Icon class name')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class Equipment(models.Model):
    class Condition(models.TextChoices):
        GOOD = 'Good', 'Good'
        FAIR = 'Fair', 'Fair'
        DAMAGED = 'Damaged', 'Damaged'
        MAINTENANCE = 'Under Maintenance', 'Under Maintenance'

    class Status(models.TextChoices):
        AVAILABLE = 'Available', 'Available'
        RESERVED = 'Reserved', 'Reserved'
        BORROWED = 'Borrowed', 'Borrowed'
        DEACTIVATED = 'Deactivated', 'Deactivated'

    class AccessLevel(models.TextChoices):
        ALL = 'ALL', 'All (Student & Faculty)'
        FACULTY_ONLY = 'FACULTY_ONLY', 'Faculty Only'

    asset_code = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text='Unique university barcode/asset tag (e.g. UNIV-EQ-2026-001)'
    )
    serial_number = models.CharField(max_length=100, blank=True, null=True, help_text='Manufacturer serial number')
    name = models.CharField(max_length=200, help_text='Full equipment title/model')
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='equipment_items',
        help_text='Primary category'
    )
    item_type = models.CharField(
        max_length=100,
        blank=True,
        help_text='Specific sub-classification (e.g. Oscilloscope, Projector, Centrifuge)'
    )
    location = models.CharField(max_length=150, help_text='Laboratory room or department office')
    condition = models.CharField(
        max_length=30,
        choices=Condition.choices,
        default=Condition.GOOD
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.AVAILABLE
    )
    access_level = models.CharField(
        max_length=20,
        choices=AccessLevel.choices,
        default=AccessLevel.ALL,
        help_text='Borrower access permission level (ALL or FACULTY_ONLY)'
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Soft-deactivation flag. Inactive equipment cannot be reserved or borrowed.'
    )
    description = models.TextField(blank=True, help_text='Technical specifications, user instructions or accessories')
    qr_code_image = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['asset_code']),
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['category', 'condition']),
        ]

    def __str__(self):
        return f"{self.asset_code} - {self.name} ({self.location})"

    def generate_qr_code(self):
        """
        Generates a high-quality printable QR code containing the asset_code
        with an integrated label header and footer.
        """
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=2,
        )
        # Encodes the exact asset_code for easy scanning with mobile scanner or barcode reader
        qr.add_data(self.asset_code)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0f172a", back_color="white").convert('RGB')

        # Add clean branding border and text badge at bottom
        width, height = img.size
        new_height = height + 40
        canvas = Image.new('RGB', (width, new_height), 'white')
        canvas.paste(img, (0, 0))

        draw = ImageDraw.Draw(canvas)
        # Draw asset code label text
        label_text = self.asset_code
        # Draw a subtle top line for label
        draw.line([(10, height), (width - 10, height)], fill='#e2e8f0', width=1)
        # Approximate centered text placement
        bbox = draw.textbbox((0, 0), label_text)
        text_w = bbox[2] - bbox[0]
        x_pos = max(10, (width - text_w) // 2)
        draw.text((x_pos, height + 12), label_text, fill='#1e293b')

        buffer = io.BytesIO()
        canvas.save(buffer, format='PNG', quality=95)
        filename = f"qr_{self.asset_code}.png"
        self.qr_code_image.save(filename, ContentFile(buffer.getvalue()), save=False)

    def save(self, *args, **kwargs):
        # Synchronize item_type default if left empty
        if not self.item_type and self.category:
            self.item_type = self.category.name

        # If deactivated, ensure status reflects it
        if not self.is_active and self.status != self.Status.DEACTIVATED:
            self.status = self.Status.DEACTIVATED
        elif self.is_active and self.status == self.Status.DEACTIVATED:
            self.status = self.Status.AVAILABLE

        # Check if asset_code changed or qr code image missing
        regenerate_qr = False
        if not self.qr_code_image:
            regenerate_qr = True
        elif self.pk:
            orig = Equipment.objects.filter(pk=self.pk).values('asset_code').first()
            if orig and orig['asset_code'] != self.asset_code:
                regenerate_qr = True

        super().save(*args, **kwargs)

        if regenerate_qr:
            self.generate_qr_code()
            super().save(update_fields=['qr_code_image'])

    def soft_deactivate(self):
        """Soft-deactivates the equipment item without deleting records."""
        self.is_active = False
        self.status = self.Status.DEACTIVATED
        self.save(update_fields=['is_active', 'status', 'updated_at'])

    def reactivate(self):
        """Reactivates a deactivated equipment item."""
        self.is_active = True
        self.status = self.Status.AVAILABLE
        self.save(update_fields=['is_active', 'status', 'updated_at'])

    @property
    def is_available(self):
        return self.is_active and self.status == self.Status.AVAILABLE

    @property
    def is_faculty_only(self):
        return self.access_level == self.AccessLevel.FACULTY_ONLY
