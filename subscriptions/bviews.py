import copy
import calendar as cal_module
from datetime import date
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.utils import timezone
from dateutil.relativedelta import relativedelta

from .models import Subscription, PaymentMethod, SubscriptionSkip, EmailAccount
from .forms import SubscriptionForm, PaymentMethodForm, UserRegisterForm, EmailAccountForm


def home(request):
    """
    Рендеринг головної посадкової сторінки (Landing page).
    Доступна для неавторизованих користувачів.
    """
    return render(request, 'home.html')


# --- CALENDAR ACTIONS ---

@login_required
def skip_subscription(request, pk, year, month):
    """
    Створює запис SubscriptionSkip для конкретного місяця.
    Використовується для функції 'Пропустити цей місяць' без видалення підписки.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    try:
        skip_date = date(int(year), int(month), 1)
    except ValueError:
        return redirect('calendar')
     
    SubscriptionSkip.objects.get_or_create(user=request.user, subscription=sub, skip_date=skip_date)
    return redirect(request.GET.get('next') or f'/calendar/?year={year}')


@login_required
def stop_future_subscription(request, pk, year, month):
    """
    Масово створює пропуски (skips) для підписки, починаючи з обраного місяця
    і до кінця поточного року. Емулює 'зупинку' сервісу.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    for m in range(int(month), 13):
        try:
            skip_date = date(int(year), m, 1)
            SubscriptionSkip.objects.get_or_create(user=request.user, subscription=sub, skip_date=skip_date)
        except ValueError:
            continue
    return redirect(request.GET.get('next') or f'/calendar/?year={year}')


# --- DASHBOARD ---

@login_required
def dashboard(request):
    """
    Головна панель користувача.
    """
    today = date.today()
    try:
        view_year = int(request.GET.get('year', today.year))
        view_month = int(request.GET.get('month', today.month))
    except ValueError:
        view_year = today.year
        view_month = today.month

    view_date = date(view_year, view_month, 1)
    next_date = view_date + relativedelta(months=1)
    prev_date = view_date - relativedelta(months=1)
     
    last_day_val = cal_module.monthrange(view_year, view_month)[1]
    month_end_date = date(view_year, view_month, last_day_val)

    subscriptions = Subscription.objects.filter(user=request.user, is_active=True, is_deleted=False)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    # Застосування фільтрів
    selected_account = request.GET.get('account')
    if selected_account:
        subscriptions = subscriptions.filter(email_account_id=selected_account)

    selected_category = request.GET.get('category')
    if selected_category:
        subscriptions = subscriptions.filter(category=selected_category)

    # Сортування
    sort_by = request.GET.get('sort', 'date')
    if sort_by == 'title':
        subscriptions = subscriptions.order_by('title')
    elif sort_by == 'price_desc':
        subscriptions = subscriptions.order_by('-price')
    elif sort_by == 'price_asc':
        subscriptions = subscriptions.order_by('price')
    else:
        subscriptions = subscriptions.order_by('start_date__day')

    visible_subscriptions = []
    total_cost = 0
     
    # Отримання пропусків для швидкої перевірки
    skips = SubscriptionSkip.objects.filter(user=request.user)
    skipped_map = {f"{skip.subscription.id}:{skip.skip_date.year}-{skip.skip_date.month}" for skip in skips}

    # Логіка визначення платіжності в поточному місяці
    for sub in subscriptions:
        if sub.start_date > month_end_date:
            continue

        should_pay_this_month = False
        payment_date = None
        freq = sub.frequency if sub.frequency else 1

        if sub.is_one_time or sub.period == 'lifetime':
            if sub.start_date.year == view_year and sub.start_date.month == view_month:
                should_pay_this_month = True
                payment_date = sub.start_date
        else:
            period = str(sub.period).strip().lower()
            if 'monthly' in period:
                diff_months = (view_year - sub.start_date.year) * 12 + (view_month - sub.start_date.month)
                if diff_months >= 0 and diff_months % freq == 0:
                    should_pay_this_month = True
                    try:
                        payment_date = date(view_year, view_month, sub.start_date.day)
                    except ValueError:
                        payment_date = month_end_date
            elif 'yearly' in period:
                if sub.start_date.month == view_month:
                    diff_years = view_year - sub.start_date.year
                    if diff_years >= 0 and diff_years % freq == 0:
                        should_pay_this_month = True
                        try:
                            payment_date = date(view_year, view_month, sub.start_date.day)
                        except ValueError:
                            payment_date = month_end_date
            elif 'weekly' in period or 'daily' in period:
                 should_pay_this_month = True
                 payment_date = date(view_year, view_month, 1)

        # Перевірка на пропуск користувачем
        skip_key = f"{sub.id}:{view_year}-{view_month}"
        if skip_key in skipped_map:
            should_pay_this_month = False

        if should_pay_this_month:
            sub.payment_date_display = payment_date
            sub.is_due_this_month = True
            total_cost += sub.price
            visible_subscriptions.append(sub)
        else:
            if sub.is_one_time and sub.start_date < date(view_year, view_month, 1):
                continue
            sub.payment_date_display = None
            sub.is_due_this_month = False
            visible_subscriptions.append(sub)

    # Фінальне сортування за датою платежу
    if sort_by == 'date':
        visible_subscriptions.sort(key=lambda x: (not x.is_due_this_month, x.payment_date_display if x.payment_date_display else date.max))

    # Підготовка даних для графіків
    labels = []
    data = []
    if selected_category:
        for sub in visible_subscriptions:
            if sub.is_due_this_month:
                labels.append(sub.title)
                data.append(float(sub.price))
    else:
        categories_data = {}
        for sub in visible_subscriptions:
            if sub.is_due_this_month:
                cat_name = sub.get_category_display()
                categories_data[cat_name] = categories_data.get(cat_name, 0) + float(sub.price)
        labels = list(categories_data.keys())
        data = list(categories_data.values())

    context = {
        'subscriptions': visible_subscriptions,
        'total_cost': total_cost,
        'labels': labels,
        'data': data,
        'selected_category': selected_category,
        'all_accounts': all_accounts,
        'selected_account': selected_account,
        'view_date': view_date,
        'next_date': next_date,
        'prev_date': prev_date,
        'current_sort': sort_by,
    }
    return render(request, 'subscriptions/dashboard.html', context)


# --- CATALOG & HISTORY ---

@login_required
def catalog_view(request):
    """
    Відображає повний список підписок.
    """
    subs = Subscription.objects.filter(user=request.user)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    # 1. Фільтр Статусу
    status_filter = request.GET.get('status')
    if status_filter == 'active':
        subs = subs.filter(is_active=True, is_deleted=False)
    elif status_filter == 'inactive':
        subs = subs.filter(is_active=False, is_deleted=False)
    elif status_filter == 'deleted':
        subs = subs.filter(is_deleted=True)

    # 2. Фільтр Категорії
    category_filter = request.GET.get('category')
    if category_filter:
        subs = subs.filter(category=category_filter)

    # 3. Фільтр Акаунту
    account_filter = request.GET.get('account')
    if account_filter:
        subs = subs.filter(email_account_id=account_filter)

    # 4. Сортування
    sort_by = request.GET.get('sort', 'title') 
    if sort_by == 'price_asc': subs = subs.order_by('price')
    elif sort_by == 'price_desc': subs = subs.order_by('-price')
    elif sort_by == 'date_new': subs = subs.order_by('-created_at')
    elif sort_by == 'date_old': subs = subs.order_by('created_at')
    elif sort_by == 'date_payment': subs = subs.order_by('start_date__day')
    elif sort_by == 'month': subs = subs.order_by('start_date__month', 'start_date__day')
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
    Відображає історію змін підписок.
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


# --- CRUD OPERATIONS ---

@login_required
def subscription_detail(request, pk):
    """
    Сторінка деталей конкретної підписки.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
     
    future_payments = []
    if not sub.is_deleted and sub.is_active and not sub.is_one_time:
        today = date.today()
        current = sub.start_date
        while current < today:
            if 'monthly' in str(sub.period): current += relativedelta(months=sub.frequency)
            elif 'yearly' in str(sub.period): current += relativedelta(years=sub.frequency)
            elif 'weekly' in str(sub.period): current += relativedelta(weeks=sub.frequency)
            else: break
         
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
    Створення нової підписки.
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
            'email_account': source_sub.email_account,
            'note': source_sub.note
        })

    if request.method == 'POST':
        # Передаємо user=request.user, щоб форма могла обробити email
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
            sub.save()

            if resolution == 'replace':
                for old in existing_active:
                    if old.id != sub.id:
                        old.is_active = False
                        old.updated_at = timezone.now()
                        old.save()
             
            if next_url: return redirect(next_url)
            return redirect('dashboard')
    else:
        # Передаємо user=request.user для ініціалізації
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
        # Передаємо user=request.user
        form = SubscriptionForm(request.POST, instance=subscription, user=request.user)
        next_url = request.POST.get('next') or next_url

        if form.is_valid():
            form.save()
            if next_url: return redirect(next_url)
            return redirect('dashboard')
    else:
        # Передаємо user=request.user
        form = SubscriptionForm(instance=subscription, user=request.user)
     
    return render(request, 'subscriptions/edit_subscription.html', {
        'form': form, 'subscription': subscription, 'next': next_url, 'user_emails': user_emails
    })


@login_required
def soft_delete_subscription(request, pk):
    """
    М'яке видалення.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    next_url = request.GET.get('next') or request.POST.get('next')

    if request.method == 'POST':
        sub.is_deleted = True
        sub.is_active = False
        sub.deleted_at = timezone.now()
        sub.save()
        if next_url: return redirect(next_url)
        return redirect('dashboard')
     
    return render(request, 'subscriptions/delete_subscription.html', {'subscription': sub, 'next': next_url})

@login_required
def delete_subscription(request, pk):
    return soft_delete_subscription(request, pk)

@login_required
def hard_delete_subscription(request, pk):
    """Повне видалення запису."""
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    next_url = request.GET.get('next') or request.POST.get('next')

    if request.method == 'POST':
        sub.delete()
        if next_url: return redirect(next_url)
        return redirect('catalog')
    return redirect('catalog')


# --- CALENDAR HELPERS & VIEWS ---

def _get_calendar_context(request):
    """
    Допоміжна функція для календаря.
    """
    subscriptions = Subscription.objects.filter(user=request.user, is_deleted=False)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    # Фільтрація
    selected_category = request.GET.get('category')
    if selected_category:
        subscriptions = subscriptions.filter(category=selected_category)

    selected_account = request.GET.get('account')
    if selected_account:
        subscriptions = subscriptions.filter(email_account_id=selected_account)

    skips = SubscriptionSkip.objects.filter(user=request.user)
    skipped_map = {f"{skip.subscription.id}:{skip.skip_date.year}-{skip.skip_date.month}" for skip in skips}
    month_names = ["", "Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень", "Липень", "Серпень", "Вересень", "Жовтень", "Листопад", "Грудень"]
     
    today = date.today()
    try:
        selected_year = int(request.GET.get('year', today.year))
    except ValueError:
        selected_year = today.year

    year_plan = []
    total_year_cost = 0
    monthly_costs_data = []
    category_totals = {}

    for month_idx in range(1, 13):
        month_subs = []
        month_cost = 0
        last_day = cal_module.monthrange(selected_year, month_idx)[1]
        month_end = date(selected_year, month_idx, last_day)

        for sub in subscriptions:
            skip_key = f"{sub.id}:{selected_year}-{month_idx}"
            if skip_key in skipped_map: continue
            if not sub.start_date: continue
            if not sub.is_active: continue
            if sub.start_date > month_end: continue

            should_add = False
            price_to_add = Decimal('0.00')
            freq = sub.frequency if sub.frequency else 1
             
            if sub.is_one_time or sub.period == 'lifetime':
                if sub.start_date.year == selected_year and sub.start_date.month == month_idx: 
                    should_add = True
                    price_to_add = sub.price
            else:
                period = str(sub.period).strip().lower()
                if 'daily' in period:
                    should_add = True
                    days_count = Decimal(last_day)
                    freq_dec = Decimal(freq)
                    price_to_add = sub.price * (days_count / freq_dec)
                elif 'weekly' in period:
                    should_add = True
                    weeks_in_month = Decimal("4.34") / Decimal(freq)
                    price_to_add = sub.price * weeks_in_month
                elif 'monthly' in period:
                    diff_months = (selected_year - sub.start_date.year) * 12 + (month_idx - sub.start_date.month)
                    if diff_months >= 0 and diff_months % freq == 0:
                        should_add = True
                        price_to_add = sub.price
                elif 'yearly' in period:
                    if sub.start_date.month == month_idx: 
                        diff_years = selected_year - sub.start_date.year
                        if diff_years >= 0 and diff_years % freq == 0:
                            should_add = True
                            price_to_add = sub.price

            if should_add:
                is_paid = False
                if selected_year < today.year: is_paid = True
                elif selected_year > today.year: is_paid = False
                else:
                    if month_idx < today.month: is_paid = True
                    elif month_idx == today.month and today.day >= sub.start_date.day: is_paid = True
                 
                sub_copy = copy.copy(sub)
                sub_copy.is_paid_status = is_paid
                sub_copy.price = round(price_to_add, 2)
                month_subs.append(sub_copy)
                month_cost += price_to_add
                cat_name = sub.get_category_display()
                category_totals[cat_name] = category_totals.get(cat_name, 0) + float(price_to_add)

        total_year_cost += month_cost
        monthly_costs_data.append(float(month_cost))
        is_current_month = (month_idx == today.month and selected_year == today.year)
        year_plan.append({'name': month_names[month_idx], 'subscriptions': month_subs, 'total': round(month_cost, 2), 'is_current': is_current_month})

    sorted_categories = dict(sorted(category_totals.items(), key=lambda item: item[1], reverse=True))
    all_subs = Subscription.objects.filter(user=request.user).order_by('title')
    unique_subs_list = []
    seen_titles = set()
    for sub in all_subs:
        if sub.title not in seen_titles:
            unique_subs_list.append(sub)
            seen_titles.add(sub.title)

    return {
        'year_plan': year_plan, 'total_year_cost': round(total_year_cost, 2), 'current_year': selected_year,
        'next_year': selected_year + 1, 'prev_year': selected_year - 1, 'selected_category': selected_category,
        'selected_account': selected_account,
        'all_accounts': all_accounts,
        'chart_months': month_names[1:], 'chart_monthly_data': monthly_costs_data,
        'chart_cat_labels': list(category_totals.keys()), 'chart_cat_data': list(category_totals.values()),
        'category_totals': sorted_categories, 'unique_subscriptions': unique_subs_list,
    }

@login_required
def calendar_view(request):
    """Рендеринг сторінки річного календаря."""
    context = _get_calendar_context(request)
    return render(request, 'subscriptions/calendar.html', context)

@login_required
def analytics_view(request):
    """Рендеринг сторінки аналітики."""
    context = _get_calendar_context(request)
    return render(request, 'subscriptions/analytics.html', context)


# --- SETTINGS & ACCOUNTS ---

@login_required
def cards_view(request):
    """Керування методами оплати."""
    user_cards = PaymentMethod.objects.filter(user=request.user)
    if request.method == 'POST':
        form = PaymentMethodForm(request.POST)
        if form.is_valid():
            card = form.save(commit=False)
            card.user = request.user
            card.save()
            return redirect('cards')
    else:
        form = PaymentMethodForm()
    return render(request, 'subscriptions/cards.html', {'cards': user_cards, 'form': form})

@login_required
def delete_card(request, pk):
    card = get_object_or_404(PaymentMethod, pk=pk, user=request.user)
    card.delete()
    return redirect('cards')

def register(request):
    """Реєстрація нового користувача."""
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        form = UserRegisterForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def accounts_view(request):
    """
    Керування поштовими акаунтами.
    """
    accounts = EmailAccount.objects.filter(user=request.user).order_by('-created_at')
     
    if request.method == 'POST':
        form = EmailAccountForm(request.POST)
        if form.is_valid():
            acc = form.save(commit=False)
            acc.user = request.user
            acc.save()
            return redirect('accounts')
    else:
        form = EmailAccountForm()
     
    subscriptions = Subscription.objects.filter(user=request.user, is_deleted=False)
    accounts_data = []
    for acc in accounts:
        count = subscriptions.filter(email_account=acc).count()
        accounts_data.append({'obj': acc, 'sub_count': count})

    return render(request, 'subscriptions/accounts.html', {'accounts': accounts_data, 'form': form})

@login_required
def edit_account(request, pk):
    """Редагування поштового акаунту."""
    acc = get_object_or_404(EmailAccount, pk=pk, user=request.user)
    if request.method == 'POST':
        form = EmailAccountForm(request.POST, instance=acc)
        if form.is_valid():
            form.save()
            return redirect('accounts')
    return redirect('accounts')

@login_required
def delete_account(request, pk):
    """Видалення поштового акаунту."""
    acc = get_object_or_404(EmailAccount, pk=pk, user=request.user)
    acc.delete()
    return redirect('accounts')