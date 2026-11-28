from django import forms
from django.contrib.auth import authenticate
from accounts.models import User


class LoginForm(forms.Form):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'e.g. 2024-10293 or EMP-2019-042',
            'autocomplete': 'username',
            'autofocus': True,
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        })
    )

    def clean(self):
        cleaned_data = super().clean()
        identifier = (cleaned_data.get('username') or '').strip()
        password = cleaned_data.get('password')

        if identifier and password:
            matched_user = User.objects.filter(student_or_employee_id__iexact=identifier).first()
            auth_username = matched_user.username if matched_user else identifier
            self.user_cache = authenticate(username=auth_username, password=password)
            if self.user_cache is None:
                raise forms.ValidationError("Invalid credentials. Please verify your University/Employee ID and password.")
            elif not self.user_cache.is_active:
                raise forms.ValidationError("This user account has been disabled.")
        return cleaned_data

    def get_user(self):
        return self.user_cache


class UserRegistrationForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Create secure password'}),
        min_length=6
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat password'})
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'student_or_employee_id', 'department', 'contact_number']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Choose username'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'user@university.edu'}),
            'student_or_employee_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2026-10492'}),
            'department': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. College of Engineering'}),
            'contact_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+63 912 345 6789'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password')
        p2 = cleaned_data.get('confirm_password')
        if p1 and p2 and p1 != p2:
            self.add_error('confirm_password', "Passwords do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        user.role = User.Role.STUDENT  # Default self-registration role
        if commit:
            user.save()
        return user


class AdminUserManagementForm(forms.ModelForm):
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Leave blank to retain password'}),
        help_text='Only fill this if you want to set or reset this user’s password.'
    )

    class Meta:
        model = User
        fields = [
            'username', 'role', 'first_name', 'last_name', 'email',
            'student_or_employee_id', 'department', 'contact_number', 'is_active',
            'assigned_categories',
        ]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'student_or_employee_id': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_number': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'assigned_categories': forms.SelectMultiple(attrs={'class': 'form-select'}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        pwd = self.cleaned_data.get('password')
        if pwd:
            user.set_password(pwd)
        if commit:
            user.save()
        return user
