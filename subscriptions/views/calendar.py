import copy
import calendar as cal_module
from datetime import date
from decimal import Decimal
from dateutil.relativedelta import relativedelta  # ❗ Додано для розрахунку термінів
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required

from ..models import Subscription, SubscriptionSkip, EmailAccount

@login_required
def skip_subscription(request, pk, year, month):
    """Створює запис SubscriptionSkip для конкретного місяця."""
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    try:
        skip_date = date(int(year), int(month), 1)
    except ValueError:
        return redirect('calendar')
    
    SubscriptionSkip.objects.get_or_create(user=request.user, subscription=sub, skip_date=skip_date)
    return redirect(request.GET.get('next') or f'/calendar/?year={year}')

@login_required
def stop_future_subscription(request, pk, year, month):
    """Масово створює пропуски (skips) для підписки до кінця року."""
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
    """
    subscriptions = Subscription.objects.filter(user=request.user, is_deleted=False)
    all_accounts = EmailAccount.objects.filter(user=request.user)

    # --- Фільтрація ---
    selected_category = request.GET.get('category')
    if selected_category:
        subscriptions = subscriptions.filter(category=selected_category)

    selected_account = request.GET.get('account')
    if selected_account:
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
        month_start = date(selected_year, month_idx, 1) # Початок місяця для порівняння

        for sub in subscriptions:
            skip_key = f"{sub.id}:{selected_year}-{month_idx}"
            if skip_key in skipped_map: continue
            
            # Перевіряємо, чи підписка взагалі активна в цей період
            if not sub.start_date: continue
            if not sub.is_active: continue
            if sub.start_date > month_end: continue

            should_pay = False
            show_in_calendar = False
            price_to_add = Decimal('0.00')
            freq = sub.frequency if sub.frequency else 1
            period = str(sub.period).strip().lower()

            # --- ЛОГІКА ВІДОБРАЖЕННЯ ТА ОПЛАТИ ---
            
            # 1. Одноразові (One-time) або Довічні (Lifetime)
            if sub.is_one_time or period == 'lifetime':
                # Розраховуємо термін дії для разової покупки
                end_date = sub.start_date
                if period == 'lifetime':
                    end_date = date.max
                elif 'yearly' in period:
                    end_date += relativedelta(years=freq)
                elif 'monthly' in period:
                    end_date += relativedelta(months=freq)
                elif 'weekly' in period:
                    end_date += relativedelta(weeks=freq)
                elif 'daily' in period:
                    end_date += relativedelta(days=freq)
                
                if period != 'lifetime':
                    end_date -= relativedelta(days=1)

                # Показуємо, якщо поточний місяць входить в оплачений термін
                if sub.start_date <= month_end and end_date >= month_start:
                    show_in_calendar = True
                    # Платимо ГРОШІ тільки в перший місяць покупки
                    if sub.start_date.year == selected_year and sub.start_date.month == month_idx:
                        should_pay = True
                        price_to_add = sub.price
            
            # 2. Регулярні (Regular) - показуємо завжди
            else:
                show_in_calendar = True 
                
                # Перевіряємо, чи треба ПЛАТИТИ в цьому місяці
                if 'daily' in period:
                    should_pay = True
                    days_count = Decimal(last_day)
                    freq_dec = Decimal(freq)
                    price_to_add = sub.price * (days_count / freq_dec)
                elif 'weekly' in period:
                    should_pay = True
                    weeks_in_month = Decimal("4.34") / Decimal(freq)
                    price_to_add = sub.price * weeks_in_month
                elif 'monthly' in period:
                    diff_months = (selected_year - sub.start_date.year) * 12 + (month_idx - sub.start_date.month)
                    if diff_months >= 0 and diff_months % freq == 0:
                        should_pay = True
                        price_to_add = sub.price
                elif 'yearly' in period:
                    if sub.start_date.month == month_idx: 
                        diff_years = selected_year - sub.start_date.year
                        if diff_years >= 0 and diff_years % freq == 0:
                            should_pay = True
                            price_to_add = sub.price

            # --- ДОДАВАННЯ В СПИСОК ---
            if show_in_calendar:
                sub_copy = copy.copy(sub)
                sub_copy.is_due_this_month = should_pay
                
                # Статус: чи минула дата (для галочки "виконано")
                is_paid_past = False
                if selected_year < today.year: is_paid_past = True
                elif selected_year > today.year: is_paid_past = False
                else:
                    if month_idx < today.month: is_paid_past = True
                    elif month_idx == today.month and today.day >= sub.start_date.day: is_paid_past = True
                
                sub_copy.is_paid_status = is_paid_past

                if should_pay:
                    sub_copy.price = round(price_to_add, 2)
                    month_cost += price_to_add
                    cat_name = sub.get_category_display()
                    category_totals[cat_name] = category_totals.get(cat_name, 0) + float(price_to_add)
                else:
                    # Якщо це "місяць тиші" (сплачено наперед), ціна 0
                    sub_copy.price = Decimal('0.00')

                month_subs.append(sub_copy)

        total_year_cost += month_cost
        monthly_costs_data.append(float(month_cost))
        is_current_month = (month_idx == today.month and selected_year == today.year)
        
        # Сортування: Спочатку ті, що до оплати, потім "відпочиваючі"
        month_subs.sort(key=lambda x: (not x.is_due_this_month, x.title))
        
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
    context = _get_calendar_context(request)
    return render(request, 'subscriptions/calendar.html', context)

@login_required
def analytics_view(request):
    context = _get_calendar_context(request)
    return render(request, 'subscriptions/analytics.html', context)