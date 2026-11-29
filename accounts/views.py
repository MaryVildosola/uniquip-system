from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from accounts.forms import LoginForm, UserRegistrationForm, AdminUserManagementForm
from accounts.models import User
from accounts.permissions import admin_required, custodian_or_admin_required


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            next_url = request.GET.get('next') or 'dashboard'
            return redirect(next_url)
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out securely.")
    return redirect('landing')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Registration successful! You are now logged in.")
            return redirect('dashboard')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


@login_required
def profile_view(request):
    user = request.user
    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.contact_number = request.POST.get('contact_number', user.contact_number)
        user.department = request.POST.get('department', user.department)
        user.save()
        messages.success(request, "Your profile has been updated successfully.")
        return redirect('profile')

    return render(request, 'accounts/profile.html', {'user': user})


@login_required
@login_required
@admin_required
def user_list_view(request):
    queryset = User.objects.all().order_by('role', 'username')

    # Search filter
    q = request.GET.get('q')
    if q:
        queryset = queryset.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(email__icontains=q) |
            Q(student_or_employee_id__icontains=q) |
            Q(department__icontains=q)
        )

    role_filter = request.GET.get('role')
    if role_filter in [User.Role.ADMIN, User.Role.CUSTODIAN, User.Role.BORROWER]:
        queryset = queryset.filter(role=role_filter)

    paginator = Paginator(queryset, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'accounts/user_list.html', {
        'page_obj': page_obj,
        'q': q or '',
        'role_filter': role_filter or '',
        'roles': User.Role.choices,
    })


@login_required
@admin_required
def user_create_view(request):
    if request.method == 'POST':
        form = AdminUserManagementForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f"User '{user.username}' created successfully.")
            return redirect('user_list')
    else:
        form = AdminUserManagementForm()

    return render(request, 'accounts/user_form.html', {
        'form': form,
        'title': 'Create New User Account',
        'is_edit': False,
    })


@login_required
@admin_required
def user_edit_view(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = AdminUserManagementForm(request.POST, instance=target_user)
        if form.is_valid():
            user = form.save()
            messages.success(request, f"User '{user.username}' updated successfully.")
            return redirect('user_list')
    else:
        form = AdminUserManagementForm(instance=target_user)

    return render(request, 'accounts/user_form.html', {
        'form': form,
        'title': f"Edit User: {target_user.username}",
        'is_edit': True,
        'target_user': target_user,
    })
