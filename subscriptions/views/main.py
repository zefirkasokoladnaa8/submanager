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

    # 1. Отримуємо всі активні підписки
    subscriptions = Subscription.objects.filter(user=request.user, is_active=True, is_deleted=False)
    
    # 2. Фільтри (account, category, sort)
    selected_account = request.GET.get('account')
    if selected_account:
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
    all_accounts = EmailAccount.objects.filter(user=request.user)

    for sub in subscriptions:
        # Якщо підписка починається в майбутньому (пізніше поточного місяця) — не показуємо
        if sub.start_date > month_end_date:
            continue

        should_pay_this_month = False
        payment_date = None
        freq = sub.frequency if sub.frequency else 1
        period = str(sub.period).strip().lower()
        
        # Прапорець: чи показувати підписку в списку цього місяця?
        show_in_list = True

        # --- ЛОГІКА ДЛЯ ОДНОРАЗОВИХ (One-time) ---
        if sub.is_one_time:
            # 1. Розраховуємо дату закінчення дії підписки
            end_date = sub.start_date
            if 'yearly' in period:
                end_date = sub.start_date + relativedelta(years=freq)
            elif 'monthly' in period:
                end_date = sub.start_date + relativedelta(months=freq)
            elif 'weekly' in period:
                end_date = sub.start_date + relativedelta(weeks=freq)
            elif 'daily' in period:
                end_date = sub.start_date + relativedelta(days=freq)
            
            # Підписка діє до кінця періоду (мінус 1 день)
            end_date = end_date - relativedelta(days=1)

            # 2. Перевіряємо, чи входить поточний місяць перегляду в період дії
            # (Початок перегляду має бути до дати закінчення)
            if view_date > end_date:
                show_in_list = False # Термін дії скінчився, приховуємо
            
            # 3. Перевіряємо, чи треба платити (тільки в місяць старту)
            if sub.start_date.year == view_year and sub.start_date.month == view_month:
                should_pay_this_month = True
                payment_date = sub.start_date

        # --- ЛОГІКА ДЛЯ РЕГУЛЯРНИХ (Річні, Місячні) ---
        else:
            # Регулярні показуємо ЗАВЖДИ (якщо вони вже почалися)
            show_in_list = True
            
            # Перевіряємо, чи випадає оплата саме на цей місяць
            is_payment_month = False

            if 'monthly' in period:
                diff_months = (view_year - sub.start_date.year) * 12 + (view_month - sub.start_date.month)
                if diff_months >= 0 and diff_months % freq == 0:
                    is_payment_month = True
            
            elif 'yearly' in period:
                if sub.start_date.month == view_month:
                    diff_years = view_year - sub.start_date.year
                    if diff_years >= 0 and diff_years % freq == 0:
                        is_payment_month = True
            
            elif 'weekly' in period or 'daily' in period:
                 is_payment_month = True

            # Якщо це місяць оплати, встановлюємо дату і статус
            if is_payment_month:
                should_pay_this_month = True
                try:
                    payment_date = date(view_year, view_month, sub.start_date.day)
                except ValueError:
                    payment_date = month_end_date

        # Перевірка на пропуски (Skips)
        skip_key = f"{sub.id}:{view_year}-{view_month}"
        if skip_key in skipped_map:
            should_pay_this_month = False

        # --- ФІНАЛЬНА ОБРОБКА ---
        if show_in_list:
            sub.is_due_this_month = should_pay_this_month
            
            if should_pay_this_month:
                # Якщо треба платити: ставимо дату і додаємо ціну до загальної
                sub.payment_date_display = payment_date
                total_cost += sub.price
            else:
                # Якщо не треба платити (або пропуск, або інший місяць річної, або разова в дії):
                # Дата не актуальна, ціну не додаємо
                sub.payment_date_display = None 

            visible_subscriptions.append(sub)

    # Сортування: Спочатку ті, що треба платити, потім ті, що "Оплачено"
    if sort_by == 'date':
        visible_subscriptions.sort(key=lambda x: (not x.is_due_this_month, x.payment_date_display.day if x.payment_date_display else 32))

    # --- ГРАФІКИ (Беремо тільки ті, що треба платити в цьому місяці) ---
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