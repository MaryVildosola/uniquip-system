from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        CUSTODIAN = 'CUSTODIAN', 'Custodian'
        STUDENT = 'STUDENT', 'Student'
        FACULTY = 'FACULTY', 'Faculty'
        BORROWER = 'BORROWER', 'Borrower'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        help_text='System authorization level'
    )
    assigned_categories = models.ManyToManyField(
        'inventory.Category',
        blank=True,
        related_name='assigned_custodians',
        help_text='Equipment categories assigned to this custodian'
    )
    department = models.CharField(max_length=150, blank=True, help_text='College or Academic Department')
    contact_number = models.CharField(max_length=25, blank=True, help_text='Primary contact number')
    student_or_employee_id = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
        help_text='Official University ID number'
    )

    class Meta:
        ordering = ['username']

    def __str__(self):
        full = self.get_full_name()
        display = full if full else self.username
        return f"{display} ({self.get_role_display()})"

    @property
    def is_administrator(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_custodian(self):
        return self.role == self.Role.CUSTODIAN

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_faculty(self):
        return self.role == self.Role.FACULTY

    @property
    def is_borrower(self):
        return self.role in [self.Role.STUDENT, self.Role.FACULTY, self.Role.BORROWER]

    @property
    def is_custodian_or_admin(self):
        return self.is_administrator or self.is_custodian or self.is_staff

    def save(self, *args, **kwargs):
        # Automatically ensure administrators and custodians can access staff admin if needed
        if self.role in [self.Role.ADMIN, self.Role.CUSTODIAN]:
            self.is_staff = True
        super().save(*args, **kwargs)
