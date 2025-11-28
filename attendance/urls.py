from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # 認証
    path('login/', auth_views.LoginView.as_view(template_name='attendance/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    
    # メイン機能
    path('dashboard/', views.dashboard, name='dashboard'),
    path('clock/<str:action>/', views.ClockActionView.as_view(), name='clock_action'),
    path('requests/', views.request_list, name='request_list'),
]
