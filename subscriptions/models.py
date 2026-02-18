import datetime
from datetime import date
from dateutil.relativedelta import relativedelta
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class PaymentMethod(models.Model):
    """
    Модель методів оплати (банківські картки, PayPal, гаманці).
    Зберігає назву методу для конкретного користувача.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Користувач")
    title = models.CharField(max_length=50, verbose_name="Назва (напр. Mono, USDT)")
    
    def get_short_display(self):
        """
        Повертає масковану назву картки (наприклад, 'Mono •• 4455').
        Якщо цифр у назві менше 4, повертає повну назву.
        """
        digits = [char for char in self.title if char.isdigit()]
        if len(digits) >= 4:
            last_4 = "".join(digits[-4:])
            name_part = self.title.split(' ')[0] 
            return f"{name_part} •• {last_4}"
        return self.title

    def __str__(self):
        return self.title


class EmailAccount(models.Model):
    """
    Модель для зберігання поштових акаунтів або логінів, 
    до яких прив'язані підписки.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Користувач")
    email = models.CharField(max_length=100, verbose_name="Email або Логін")
    note = models.TextField(blank=True, null=True, verbose_name="Нотатки (паролі/нюанси)")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email


class Subscription(models.Model):
    """
    Основна модель підписки.
    Зберігає всю інформацію про регулярний платіж, його вартість, 
    періодичність та статус.
    """
    PERIOD_CHOICES = [
        ('daily', 'Щодня'),
        ('weekly', 'Щотижня'),
        ('monthly', 'Щомісяця'),
        ('yearly', 'Щороку'),
        ('lifetime', 'Назавжди (Lifetime)'),
    ]

    CATEGORY_CHOICES = [
        ('education', 'Навчання'),
        ('work', 'Робота'),
        ('home', 'Дім'),
        ('entertainment', 'Розваги'),
        ('other', 'Інше'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Користувач")
    title = models.CharField(max_length=100, verbose_name="Назва сервісу")
    plan = models.CharField(max_length=100, blank=True, null=True, verbose_name="План (напр. Premium)")
    
    # Зв'язки
    email_account = models.ForeignKey(
        EmailAccount, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Прив'язана пошта"
    )
    payment_method = models.ForeignKey(
        PaymentMethod, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Метод оплати"
    )

    note = models.TextField(blank=True, null=True, verbose_name="Нотатки")

    category = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES, 
        default='other', 
        verbose_name="Категорія"
    )

    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Ціна")
    start_date = models.DateField(verbose_name="Дата початку/оплати")
    
    # Налаштування періодичності
    period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='monthly', verbose_name="Періодичність")
    frequency = models.PositiveIntegerField(default=1, verbose_name="Інтервал (кожні X)")
    
    # Статуси
    is_one_time = models.BooleanField(default=False, verbose_name="Це разова покупка")
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    is_deleted = models.BooleanField(default=False, verbose_name="Видалено (в кошик)")

    # Системні поля
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата останньої зміни")
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата видалення")

    def __str__(self):
        return f"{self.title} ({self.price} ₴)"

    # --- ДОДАНО НОВІ ВЛАСТИВОСТІ (PROPERTIES) ---

    @property
    def billing_type(self):
        """
        Повертає тип оплати у форматі рядка для використання в шаблонах.
        Це дозволяє використовувати {% if sub.billing_type == 'one_time' %}
        """
        return 'one_time' if self.is_one_time else 'recurring'

    @property
    def end_date(self):
        """
        Автоматично розраховує дату закінчення підписки.
        Бере дату старту і додає до неї період (рік, місяць тощо).
        """
        if not self.start_date or self.period == 'lifetime':
            return None
        
        freq = self.frequency if self.frequency > 0 else 1
        delta = None

        if self.period == 'daily':
            delta = relativedelta(days=freq)
        elif self.period == 'weekly':
            delta = relativedelta(weeks=freq)
        elif self.period == 'monthly':
            delta = relativedelta(months=freq)
        elif self.period == 'yearly':
            delta = relativedelta(years=freq)
        
        if delta:
            return self.start_date + delta
            
        return None

    # ---------------------------------------------

    def get_smart_period(self):
        """
        Генерує людино-читабельний опис періоду списання.
        """
        if self.is_one_time:
            return "Разово"
            
        if self.period == 'lifetime':
            return "Назавжди"
        
        freq = self.frequency if self.frequency > 0 else 1
        
        if self.period == 'yearly':
            if freq == 1: return "Щороку"
            return f"Кожні {freq} р."
        
        elif self.period == 'monthly':
            if freq == 1: return "Щомісяця"
            return f"Кожні {freq} міс."
            
        elif self.period == 'weekly':
            if freq == 1: return "Щотижня"
            return f"Кожні {freq} тиж."
            
        elif self.period == 'daily':
            if freq == 1: return "Щодня"
            return f"Кожні {freq} дн."
            
        return self.get_period_display()

    def get_category_with_icon(self):
        """Повертає назву категорії з відповідним емодзі."""
        icons = {
            'education': '🎓 Навчання',
            'work': '💼 Робота',
            'home': '🏠 Дім',
            'entertainment': '🎬 Розваги',
            'other': '👾 Інше'
        }
        return icons.get(self.category, '👾 Інше')

    def get_total_spent(self):
        """
        Розраховує загальну суму витрат на цю підписку.
        """
        today = datetime.date.today()
        if self.start_date > today:
            return 0
            
        if self.is_one_time or self.period == 'lifetime':
            return self.price

        count = 0
        freq = self.frequency if self.frequency > 0 else 1

        if 'daily' in self.period:
            delta = today - self.start_date
            count = (delta.days // freq) + 1
        
        elif 'weekly' in self.period:
            delta = today - self.start_date
            weeks = delta.days // 7
            count = (weeks // freq) + 1
            
        elif 'monthly' in self.period:
            delta_months = (today.year - self.start_date.year) * 12 + (today.month - self.start_date.month)
            if today.day < self.start_date.day:
                delta_months -= 1 
            count = (delta_months // freq) + 1
            
        elif 'yearly' in self.period:
            delta_years = today.year - self.start_date.year
            if (today.month, today.day) < (self.start_date.month, self.start_date.day):
                delta_years -= 1
            count = (delta_years // freq) + 1
            
        if count < 1: count = 1 
        
        return count * self.price

    def get_next_payment_date(self):
        """
        Обчислює дату наступного платежу.
        """
        if not self.is_active or self.is_deleted:
            return None
            
        if self.is_one_time or self.period == 'lifetime':
            return None

        today = date.today()
        next_payment = self.start_date
        
        if next_payment >= today:
            return next_payment

        freq = self.frequency if self.frequency > 0 else 1
        
        while next_payment < today:
            if 'daily' in str(self.period):
                next_payment += relativedelta(days=freq)
            elif 'weekly' in str(self.period):
                next_payment += relativedelta(weeks=freq)
            elif 'monthly' in str(self.period):
                next_payment += relativedelta(months=freq)
            elif 'yearly' in str(self.period):
                next_payment += relativedelta(years=freq)
            else:
                break 
                
        return next_payment


class SubscriptionSkip(models.Model):
    """
    Модель для реєстрації пропущених платежів.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Користувач")
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, verbose_name="Підписка")
    skip_date = models.DateField(verbose_name="Дата пропуску (перше число місяця)")

    def __str__(self):
        return f"Skip {self.subscription.title} on {self.skip_date}"