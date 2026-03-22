from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from core.models import CustomUser, Institution, Student, Faculty


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip().upper()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            if user.must_change_password:
                return redirect('accounts:change_password')
            return redirect_by_type(user)
        else:
            messages.error(request, 'Invalid credentials. Please check your ID and password.')

    return render(request, 'accounts/login.html')


def register_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().upper()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')

        if not all([name, code, email, password]):
            messages.error(request, 'All fields are required.')
        elif password != confirm:
            messages.error(request, 'Passwords do not match.')
        elif len(password) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
        elif CustomUser.objects.filter(username=code).exists():
            messages.error(request, 'Institution code already registered.')
        else:
            user = CustomUser.objects.create_user(
                username=code,
                email=email,
                password=password,
                user_type='institution',
                must_change_password=False
            )
            Institution.objects.create(
                user=user,
                name=name,
                code=code,
                email=email
            )
            messages.success(request, 'Institution registered successfully! Please login.')
            return redirect('accounts:login')

    return render(request, 'accounts/register.html')


@login_required
def change_password_view(request):
    if request.method == 'POST':
        old_password = request.POST.get('old_password', '')
        new_password = request.POST.get('new_password', '')
        confirm = request.POST.get('confirm_password', '')

        if not request.user.check_password(old_password):
            messages.error(request, 'Current password is incorrect.')
        elif new_password != confirm:
            messages.error(request, 'New passwords do not match.')
        elif len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
        elif old_password == new_password:
            messages.error(request, 'New password must be different from current password.')
        else:
            request.user.set_password(new_password)
            request.user.must_change_password = False
            request.user.save()
            messages.success(request, 'Password changed successfully! Please login again.')
            return redirect('accounts:login')

    return render(request, 'accounts/change_password.html')


def logout_view(request):
    logout(request)
    return redirect('accounts:login')


def redirect_by_type(user):
    if user.user_type == 'institution':
        return redirect('institution:dashboard')
    elif user.user_type == 'faculty':
        return redirect('teacher:dashboard')
    elif user.user_type == 'student':
        return redirect('student:dashboard')
    return redirect('accounts:login')