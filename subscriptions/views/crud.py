from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from dateutil.relativedelta import relativedelta

from ..models import Subscription, EmailAccount
from ..forms import SubscriptionForm

# ==============================================================================
# МОДУЛЬ CRUD: УПРАВЛІННЯ ПІДПИСКАМИ
# ==============================================================================

@login_required
def catalog_view(request):
    """
    Контролер каталогу: відображення списку підписок.
    ВИПРАВЛЕНО: тепер видалені підписки приховуються за замовчуванням.
    """
    # 1. Початковий фільтр: показуємо тільки НЕ видалені
    subs = Subscription.objects.filter(user=request.user, is_deleted=False)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    status_filter = request.GET.get('status')
    # Якщо вибрано конкретний статус, перефільтровуємо
    if status_filter == 'active':
        subs = subs.filter(is_active=True)
    elif status_filter == 'inactive':
        subs = subs.filter(is_active=False)
    elif status_filter == 'deleted':
        # Тільки тут ми показуємо архів (видалені)
        subs = Subscription.objects.filter(user=request.user, is_deleted=True)

    category_filter = request.GET.get('category')
    if category_filter:
        subs = subs.filter(category=category_filter)

    account_filter = request.GET.get('account')
    if account_filter:
        subs = subs.filter(email_account__email=account_filter)

    # ... сортування (залиште як було) ...
    sort_by = request.GET.get('sort', 'title') 
    if sort_by == 'price_asc': subs = subs.order_by('price')
    elif sort_by == 'price_desc': subs = subs.order_by('-price')
    elif sort_by == 'date_new': subs = subs.order_by('-created_at')
    elif sort_by == 'date_old': subs = subs.order_by('created_at')
    else: subs = subs.order_by('title')

    context = {
        'subscriptions': subs,
        'current_status': status_filter,
        'current_sort': sort_by,
        'selected_category': category_filter,
        'selected_account': account_filter,
        'all_accounts': all_accounts,
    }
    return render(request, 'subscriptions/catalog.html', context)


@login_required
def history_view(request):
    """
    Контролер історії: перегляд хронології змін та видалених підписок.
    """
    subs = Subscription.objects.filter(user=request.user).order_by('-updated_at')

    status_filter = request.GET.get('status')
    if status_filter == 'active':
        subs = subs.filter(is_active=True, is_deleted=False)
    elif status_filter == 'inactive':
        subs = subs.filter(is_active=False, is_deleted=False)
    elif status_filter == 'deleted':
        subs = subs.filter(is_deleted=True)

    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        subs = subs.filter(updated_at__date__gte=date_from)
    if date_to:
        subs = subs.filter(updated_at__date__lte=date_to)

    context = {
        'subscriptions': subs,
        'current_status': status_filter,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'subscriptions/history.html', context)


@login_required
def subscription_detail(request, pk):
    """
    Детальний перегляд підписки з розрахунком майбутніх платежів.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    
    # Розрахунок 6 наступних дат оплати
    future_payments = []
    if not sub.is_deleted and sub.is_active and not sub.is_one_time:
        today = date.today()
        current = sub.start_date
        
        # Перемотуємо дату до поточної
        while current < today:
            if 'monthly' in str(sub.period): current += relativedelta(months=sub.frequency)
            elif 'yearly' in str(sub.period): current += relativedelta(years=sub.frequency)
            elif 'weekly' in str(sub.period): current += relativedelta(weeks=sub.frequency)
            else: break
        
        # Генеруємо список майбутніх дат
        for _ in range(6):
            future_payments.append(current)
            if 'monthly' in str(sub.period): current += relativedelta(months=sub.frequency)
            elif 'yearly' in str(sub.period): current += relativedelta(years=sub.frequency)
            elif 'weekly' in str(sub.period): current += relativedelta(weeks=sub.frequency)
            else: break

    context = {'sub': sub, 'total_spent': sub.get_total_spent(), 'future_payments': future_payments}
    return render(request, 'subscriptions/detail.html', context)


@login_required
def add_subscription(request):
    """
    Створення нової підписки (або клонування існуючої).
    """
    clone_id = request.GET.get('clone_from')
    year = request.GET.get('year')
    month = request.GET.get('month')
    next_url = request.GET.get('next')

    user_emails = EmailAccount.objects.filter(user=request.user)

    initial_data = {}
    
    if year and month:
        try:
            initial_data['start_date'] = date(int(year), int(month), 1)
        except ValueError:
            initial_data['start_date'] = date.today()
    else:
        initial_data['start_date'] = date.today()

    if clone_id:
        source_sub = get_object_or_404(Subscription, pk=clone_id, user=request.user)
        initial_data.update({
            'title': source_sub.title,
            'price': source_sub.price,
            'category': source_sub.category,
            'period': source_sub.period,
            'frequency': source_sub.frequency,
            'is_one_time': source_sub.is_one_time,
            'payment_method': source_sub.payment_method,
            'email_text': source_sub.email_account.email if source_sub.email_account else '',
            'note': source_sub.note
        })

    if request.method == 'POST':
        form = SubscriptionForm(request.POST, user=request.user)
        resolution = request.POST.get('resolution_action') 
        next_url = request.POST.get('next') or next_url 

        if form.is_valid():
            title = form.cleaned_data['title']
            existing_active = Subscription.objects.filter(
                user=request.user, title__iexact=title, is_active=True, is_deleted=False
            )

            if existing_active.exists() and not resolution:
                return render(request, 'subscriptions/duplicate_confirm.html', {
                    'form': form, 'existing_sub': existing_active.first(), 'next': next_url
                })

            sub = form.save(commit=False)
            sub.user = request.user
            form.save() 

            if resolution == 'replace':
                for old in existing_active:
                    if old.id != sub.id:
                        old.is_active = False
                        old.updated_at = timezone.now()
                        old.save()
            
            if next_url: return redirect(next_url)
            return redirect('dashboard')
    else:
        form = SubscriptionForm(user=request.user, initial=initial_data)

    return render(request, 'subscriptions/add_subscription.html', {
        'form': form, 'next': next_url, 'user_emails': user_emails
    })


@login_required
def edit_subscription(request, pk):
    """
    Редагування існуючої підписки.
    """
    subscription = get_object_or_404(Subscription, pk=pk, user=request.user)
    next_url = request.GET.get('next')
    user_emails = EmailAccount.objects.filter(user=request.user)

    if request.method == 'POST':
        form = SubscriptionForm(request.POST, instance=subscription, user=request.user)
        next_url = request.POST.get('next') or next_url
        if form.is_valid():
            form.save()
            if next_url: return redirect(next_url)
            return redirect('dashboard')
    else:
        form = SubscriptionForm(instance=subscription, user=request.user)
    
    return render(request, 'subscriptions/edit_subscription.html', {
        'form': form, 
        'subscription': subscription, 
        'next': next_url, 
        'user_emails': user_emails 
    })


@login_required
def soft_delete_subscription(request, pk):
    """
    М'яке видалення. Перенаправляє туди, звідки прийшов запит.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    # Пріоритет: поле next з форми, потім заголовок Referer, потім дашборд
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or 'dashboard'

    if request.method == 'POST':
        sub.is_deleted = True
        sub.is_active = False
        sub.deleted_at = timezone.now()
        sub.save()
        return redirect(next_url)
    
    return render(request, 'subscriptions/delete_subscription.html', {'subscription': sub, 'next': next_url})


@login_required
def hard_delete_subscription(request, pk):
    """
    Повне видалення запису з бази даних (безповоротно).
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    next_url = request.GET.get('next') or request.POST.get('next')

    if request.method == 'POST':
        sub.delete()
        if next_url: return redirect(next_url)
        return redirect('catalog')
    return redirect('catalog')