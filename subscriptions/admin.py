from django.contrib import admin
from .models import Subscription, SubscriptionSkip, EmailAccount, PaymentMethod

@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    """
    Адміністративний клас для керування підписками.
    Налаштовує відображення, фільтрацію та форму редагування.
    """
    
    # Відображення полів у списку записів
    list_display = ('title', 'user', 'price', 'period', 'start_date', 'is_active', 'category')
    
    # Поля, доступні для редагування безпосередньо у списку
    list_editable = ('price', 'is_active')
    
    # Фільтри бічної панелі
    list_filter = ('user', 'is_active', 'period', 'category', 'start_date')
    
    # Поля, за якими здійснюється пошук
    search_fields = ('title', 'user__username', 'user__email')
    
    # Сортування за замовчуванням (новіші зверху)
    ordering = ('-created_at',)
    
    # Налаштування груп полів у формі редагування
    fieldsets = (
        ('Основна інформація', {
            'fields': ('user', 'title', 'category', 'email_account')
        }),
        ('Фінансові деталі', {
            'fields': ('price', 'period', 'frequency', 'payment_method')
        }),
        ('Параметри активності', {
            'fields': ('start_date', 'is_active', 'is_one_time')
        }),
        ('Додатково', {
            'fields': ('note', 'is_deleted'),
            'classes': ('collapse',),  # Блок згорнуто за замовчуванням
        }),
    )

@admin.register(EmailAccount)
class EmailAccountAdmin(admin.ModelAdmin):
    """Керування прив'язаними поштовими акаунтами"""
    list_display = ('email', 'user', 'created_at')
    list_filter = ('user',)
    search_fields = ('email', 'user__username')

@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    """Керування методами оплати"""
    list_display = ('title', 'user')
    list_filter = ('user',)
    search_fields = ('title', 'user__username')

@admin.register(SubscriptionSkip)
class SubscriptionSkipAdmin(admin.ModelAdmin):
    """Перегляд пропущених місяців (Skipped months)"""
    list_display = ('subscription', 'user', 'skip_date')
    list_filter = ('user', 'skip_date')
    search_fields = ('subscription__title', 'user__username')