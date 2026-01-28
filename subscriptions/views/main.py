from datetime import date
from decimal import Decimal
import calendar as cal_module
from dateutil.relativedelta import relativedelta

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login

from ..models import Subscription, SubscriptionSkip, EmailAccount
from ..forms import UserRegisterForm

def home(request):
    """
    Рендеринг головної посадкової сторінки (Landing page).
    Доступна для неавторизованих користувачів.
    """
    return render(request, 'home.html')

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

    selected_account = request.GET.get('account')
    if selected_account:
        # Фільтруємо по полю email у зв'язаній таблиці
        subscriptions = subscriptions.filter(email_account__email=selected_account)

    selected_category = request.GET.get('category')
    if selected_category:
        subscriptions = subscriptions.filter(category=selected_category)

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
    
    skips = SubscriptionSkip.objects.filter(user=request.user)
    skipped_map = {f"{skip.subscription.id}:{skip.skip_date.year}-{skip.skip_date.month}" for skip in skips}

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

    if sort_by == 'date':
        visible_subscriptions.sort(key=lambda x: (not x.is_due_this_month, x.payment_date_display if x.payment_date_display else date.max))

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