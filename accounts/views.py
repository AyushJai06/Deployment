
from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.utils.http import url_has_allowed_host_and_scheme
from orders.models import Order
from orders.views import ORDER_TIMELINE
from .forms import ProfileUpdateForm
from .models import UserProfile


def register(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':

        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            UserProfile.objects.get_or_create(user=user)
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')

            messages.success(
                request,
                'Your account has been created successfully!'
            )

            return redirect('home')

    else:
        form = UserCreationForm()

    return render(request, 'accounts/register.html', {
        'form': form
    })


def user_login(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)

            return redirect('home')

    else:
        form = AuthenticationForm()

    return render(request, 'accounts/login.html', {
        'form': form
    })


def user_logout(request):

    if request.method == 'POST':
        logout(request)

    return redirect('home')


@login_required
def profile(request):
    user_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileUpdateForm(
            request.POST,
            instance=user_profile,
            user=request.user,
        )
        if form.is_valid():
            form.save()
            messages.success(request, 'Your personal details have been updated.')
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=user_profile, user=request.user)

    allowed_orders = list(request.session.get('allowed_order_ids', []))
    orders = list(
        Order.objects.filter(Q(user=request.user) | Q(id__in=allowed_orders))
        .prefetch_related('items__product')
        .order_by('-created_at')
        .distinct()
    )

    order_cards = [
        {
            'order': order,
            'step_index': ORDER_TIMELINE.index(order.status)
            if order.status in ORDER_TIMELINE
            else -1,
        }
        for order in orders
    ]
    total_spent = sum((order.total_amount for order in orders), Decimal('0.00'))

    return render(request, 'accounts/profile.html', {
        'form': form,
        'profile': user_profile,
        'order_cards': order_cards,
        'orders_count': len(orders),
        'total_spent': total_spent,
        'timeline': ORDER_TIMELINE,
    })
