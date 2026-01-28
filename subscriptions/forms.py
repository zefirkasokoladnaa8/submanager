from django import forms
from django.contrib.auth.models import User
from .models import Subscription, PaymentMethod, EmailAccount

class SubscriptionForm(forms.ModelForm):
    """
    Форма з жорстким розмежуванням текстового поля та поля моделі.
    """
    
    email_text = forms.CharField(
        required=False,
        label="Прив'язана пошта (Акаунт)",
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Введіть e-mail або оберіть зі списку →',
            'autocomplete': 'off',
            'list': 'email_list'
        })
    )

    class Meta:
        model = Subscription
        fields = [
            'title', 'category', 'price', 'start_date', 
            'period', 'frequency', 'is_one_time', 'plan', 
            'payment_method', 'note', 'is_active'
        ]
        widgets = {
            'start_date': forms.DateInput(
                format='%Y-%m-%d', 
                attrs={'type': 'date', 'class': 'form-control'}
            ),
            'price': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'plan': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Premium, Family...'}),
            'note': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Ваші нотатки...'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'period': forms.Select(attrs={'class': 'form-select'}),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super(SubscriptionForm, self).__init__(*args, **kwargs)
        
        if self.user:
            self.fields['payment_method'].queryset = PaymentMethod.objects.filter(user=self.user)

        if self.instance.pk and self.instance.email_account:
            self.fields['email_text'].initial = self.instance.email_account.email

    def clean_email_text(self):
        """
        Обробка: перетворюємо текст назад у об'єкт EmailAccount
        """
        data = self.cleaned_data.get('email_text')
        if not data:
            return None
        
        email_str = data.strip().lower()
        
        if self.user:
            
            account_obj, _ = EmailAccount.objects.get_or_create(
                user=self.user,
                email=email_str,
                defaults={'note': ''}  
            )
            return account_obj
        return None

    def save(self, commit=True):
        instance = super().save(commit=False)
        account_obj = self.cleaned_data.get('email_text')
        instance.email_account = account_obj
        
        if commit:
            instance.save()
        return instance


# --- Інші форми без змін ---

class PaymentMethodForm(forms.ModelForm):
    class Meta:
        model = PaymentMethod
        fields = ['title']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Mono Black, PayPal...'})
        }

class UserRegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    class Meta:
        model = User
        fields = ['username', 'email', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit: user.save()
        return user

class EmailAccountForm(forms.ModelForm):
    class Meta:
        model = EmailAccount
        fields = ['email', 'note']
        widgets = {
            'email': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'name@gmail.com'}),
            'note': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': '...'}),
        }