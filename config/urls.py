from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # --- ДОДАЙ ЦЕЙ РЯДОК ---
    # Це підключає готові сторінки входу/виходу Django
    path('accounts/', include('django.contrib.auth.urls')), 
    
    # Наш додаток (головна сторінка)
    path('', include('subscriptions.urls')),
]