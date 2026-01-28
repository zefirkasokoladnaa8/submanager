from datetime import date
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from .models import Subscription, SubscriptionSkip

class SubscriptionTests(TestCase):
    """
    Набір тестів для перевірки основного функціоналу додатку Subscriptions.
    Включає перевірку моделей, контролерів (views), доступу та бізнес-логіки.
    """
    
    def setUp(self):
        """
        Налаштування тестового оточення перед кожним тестом.
        Створює тестового користувача, виконує вхід в систему 
        та створює базову підписку для подальших маніпуляцій.
        """
        self.user = User.objects.create_user(username='testuser', password='password123')
        self.client.login(username='testuser', password='password123')
        
        self.subscription = Subscription.objects.create(
            user=self.user,
            title="Netflix Test",
            price=400.00,
            category="entertainment",
            period="monthly",
            start_date=date(2026, 1, 1),
            is_active=True
        )

    def test_model_str(self):
        """Перевіряє коректність рядкового представлення об'єкта (__str__)."""
        expected_string = "Netflix Test (400.0 ₴)"
        self.assertEqual(str(self.subscription), expected_string)

    def test_dashboard_access(self):
        """
        Перевіряє контроль доступу (ACL).
        Неавторизований запит до дашборду повинен повертати редірект (302) на сторінку входу.
        """
        self.client.logout()
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302) 
        self.assertIn('/login/', response.url)

    def test_dashboard_content(self):
        """
        Перевіряє успішне завантаження дашборду (200 OK) 
        та наявність створеної підписки в контексті відповіді.
        """
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'subscriptions/dashboard.html')
        
        self.assertContains(response, "Netflix Test")
        self.assertContains(response, "400")

    def test_add_new_subscription(self):
        """
        Тестує створення нового запису підписки через POST-запит.
        Перевіряє редірект після успіху та фактичне створення запису в БД.
        """
        url = reverse('add_subscription')
        
        data = {
            'title': 'Spotify Premium',
            'price': 150,
            'category': 'entertainment',
            'period': 'monthly',
            'frequency': 1,
            'start_date': '2026-02-01',
            'is_active': True
        }
        
        response = self.client.post(url, data)
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Subscription.objects.count(), 2)
        
        new_sub = Subscription.objects.get(title='Spotify Premium')
        self.assertEqual(new_sub.price, 150)

    def test_edit_subscription(self):
        """
        Тестує редагування існуючої підписки.
        Перевіряє, чи зберігаються зміни полів у базі даних.
        """
        url = reverse('edit_subscription', args=[self.subscription.id])
        
        data = {
            'title': 'Netflix Test',
            'price': 550, 
            'category': 'entertainment',
            'period': 'monthly',
            'frequency': 1,
            'start_date': '2026-01-01',
            'is_active': True
        }
        
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.price, 550)

    def test_soft_delete(self):
        """
        Тестує механізм 'м'якого видалення' (Soft Delete).
        Запис повинен залишитися в БД, але отримати прапорець is_deleted=True.
        """
        url = reverse('delete_subscription', args=[self.subscription.id])
        
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        
        self.subscription.refresh_from_db()
        self.assertTrue(self.subscription.is_deleted)
        self.assertFalse(self.subscription.is_active)

    def test_calendar_logic(self):
        """
        Перевіряє бізнес-логіку відображення у календарі.
        Щомісячна підписка від 1 січня повинна з'являтися у списку витрат за лютий.
        """
        url = reverse('calendar')
        
        response = self.client.get(url, {'year': 2026, 'month': 2})
        self.assertEqual(response.status_code, 200)
        
        self.assertContains(response, "Netflix Test")
        self.assertContains(response, "400")

    def test_skip_month(self):
        """
        Тестує функціонал пропуску місяця (Skip).
        Перевіряє створення запису в моделі SubscriptionSkip для конкретної дати.
        """
        # Імітація пропуску за Березень 2026
        url_skip = reverse('skip_subscription', args=[self.subscription.id, 2026, 3])
        self.client.get(url_skip)
        
        is_skipped = SubscriptionSkip.objects.filter(
            subscription=self.subscription, 
            skip_date=date(2026, 3, 1)
        ).exists()
        
        self.assertTrue(is_skipped, "Запис SubscriptionSkip не було створено.")