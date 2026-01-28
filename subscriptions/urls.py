from django.urls import path
from . import views

# ==============================================================================
# URL CONFIGURATION: SUBSCRIPTIONS APP
# ==============================================================================
# Цей файл визначає маршрутизацію для всіх функцій управління підписками.
# Логіка обробки розділена на модулі всередині пакета subscriptions/views/.

urlpatterns = [
    # 1. CORE NAVIGATION (main.py)
    # --------------------------------------------------------------------------
    # Основні точки входу в додаток та панель управління.
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('register/', views.register, name='register'),

    # 2. SUBSCRIPTION CATALOG & ANALYTICS (crud.py & calendar.py)
    # --------------------------------------------------------------------------
    # Інструменти для перегляду та аналізу даних користувача.
    path('catalog/', views.catalog_view, name='catalog'),
    path('history/', views.history_view, name='history'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('analytics/', views.analytics_view, name='analytics'),

    # 3. SUBSCRIPTION MANAGEMENT (CRUD - crud.py)
    # --------------------------------------------------------------------------
    # Операції створення, перегляду, оновлення та видалення записів.
    path('add/', views.add_subscription, name='add_subscription'),
    path('subscription/<int:pk>/', views.subscription_detail, name='subscription_detail'),
    path('edit/<int:pk>/', views.edit_subscription, name='edit_subscription'),
    
    # Логіка видалення (Soft Delete та Hard Delete для повного очищення)
    path('delete/<int:pk>/', views.soft_delete_subscription, name='delete_subscription'),
    path('delete/hard/<int:pk>/', views.hard_delete_subscription, name='hard_delete_subscription'),

    # 4. CALENDAR ACTIONS & BUSINESS LOGIC (calendar.py)
    # --------------------------------------------------------------------------
    # Специфічні дії для тимчасового призупинення або пропуску оплат.
    path('skip/<int:pk>/<int:year>/<int:month>/', views.skip_subscription, name='skip_subscription'),
    path('stop_future/<int:pk>/<int:year>/<int:month>/', views.stop_future_subscription, name='stop_future_subscription'),

    # 5. USER SETTINGS & PAYMENT METHODS (accounts.py)
    # --------------------------------------------------------------------------
    # Керування фінансовими інструментами та поштовими акаунтами.
    path('cards/', views.cards_view, name='cards'),
    path('cards/delete/<int:pk>/', views.delete_card, name='delete_card'),
    path('accounts/', views.accounts_view, name='accounts'),
    path('accounts/delete/<int:pk>/', views.delete_account, name='delete_account'),
]