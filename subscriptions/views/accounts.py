from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from ..models import Subscription, PaymentMethod, EmailAccount
from ..forms import PaymentMethodForm, EmailAccountForm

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