from django import forms
from django.utils import timezone
from accounts.models import User
from inventory.models import Equipment
from reservations.models import Reservation, BorrowingRecord


class ReservationRequestForm(forms.ModelForm):
    requested_start_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            'class': 'form-control',
            'type': 'datetime-local'
        })
    )
    requested_end_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            'class': 'form-control',
            'type': 'datetime-local'
        })
    )

    class Meta:
        model = Reservation
        fields = ['equipment', 'requested_start_date', 'requested_end_date', 'purpose']
        widgets = {
            'equipment': forms.Select(attrs={'class': 'form-select'}),
            'purpose': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'State project, experiment, lecture, or laboratory experiment details...'
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Limit choices to active equipment (and exclude Faculty-Only items for Students)
        qs = Equipment.objects.filter(is_active=True).select_related('category')
        if user and getattr(user, 'role', None) == User.Role.STUDENT:
            qs = qs.filter(access_level=Equipment.AccessLevel.ALL)
        self.fields['equipment'].queryset = qs

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('requested_start_date')
        end = cleaned_data.get('requested_end_date')

        if start and end:
            if start >= end:
                self.add_error('requested_end_date', "Scheduled end date must be after scheduled start date.")
            if end <= timezone.now():
                self.add_error('requested_end_date', "Scheduled end date cannot be in the past.")
        return cleaned_data


class ReservationReviewForm(forms.Form):
    ACTION_CHOICES = (
        ('approve', 'Approve Reservation'),
        ('reject', 'Reject Reservation'),
    )
    action = forms.ChoiceField(choices=ACTION_CHOICES, widget=forms.RadioSelect(attrs={'class': 'btn-check'}))
    review_notes = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Mandatory feedback or approval instructions (required)...',
            'required': True,
        }),
        required=True
    )


class IssuanceForm(forms.Form):
    borrower = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Select the borrower receiving this equipment'
    )
    expected_return_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        help_text='Deadline for equipment return'
    )
    condition_on_release = forms.ChoiceField(
        choices=Equipment.Condition.choices,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    release_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'e.g. Power adapter and carrying bag included'})
    )

    def clean_expected_return_date(self):
        val = self.cleaned_data.get('expected_return_date')
        if val and val <= timezone.now():
            raise forms.ValidationError("Expected return date must be in the future.")
        return val


class ReturnProcessingForm(forms.Form):
    condition_on_return = forms.ChoiceField(
        choices=Equipment.Condition.choices,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Physical inspection condition upon return'
    )
    return_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Remarks on cosmetic, mechanical, or operational check...'})
    )
