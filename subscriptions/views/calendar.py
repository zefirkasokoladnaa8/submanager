import copy
import calendar as cal_module
from datetime import date
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required

from ..models import Subscription, SubscriptionSkip, EmailAccount

@login_required
def skip_subscription(request, pk, year, month):
    """
    Створює запис SubscriptionSkip для конкретного місяця.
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
    Масово створює пропуски (skips) для підписки до кінця року.
    """
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    for m in range(int(month), 13):
        try:
            skip_date = date(int(year), m, 1)
            SubscriptionSkip.objects.get_or_create(user=request.user, subscription=sub, skip_date=skip_date)
        except ValueError:
            continue
    return redirect(request.GET.get('next') or f'/calendar/?year={year}')

def _get_calendar_context(request):
    """
    Допоміжна функція для календаря та аналітики.
    Розраховує вартість підписок по місяцях з урахуванням фільтрів.
    """
    subscriptions = Subscription.objects.filter(user=request.user, is_deleted=False)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    # --- Фільтрація ---
    selected_category = request.GET.get('category')
    if selected_category:
        subscriptions = subscriptions.filter(category=selected_category)

    selected_account = request.GET.get('account')
    if selected_account:
        #  Фільтрація по полю email у зв'язаній моделі, а не по ID
        subscriptions = subscriptions.filter(email_account__email=selected_account)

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