"""
URL configuration for myproject project.

The `urlpatterns` list routes URLs to views. For more information please see:
https://docs.djangoproject.com/en/6.1/topics/http/urls/
"""
from django.contrib import admin
from django.urls import include, path
from django.contrib.auth import views as auth_views
from main import views
from chat import direct_views, views as chat_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='index'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('register/', views.register, name='register'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('members/images/<int:pk>/', direct_views.profile_image, name='profile_image'),
    path('members/<int:pk>/', direct_views.profile, name='profile'),
    path('members/edit/', direct_views.edit_profile, name='edit_profile'),
    path('messages/', direct_views.inbox, name='inbox'),
    path('messages/<int:pk>/', direct_views.direct_thread, name='direct_thread'),
    path('messages/<int:pk>/updates/', direct_views.direct_updates, name='direct_updates'),
    path('messages/<int:pk>/read/', direct_views.direct_read, name='direct_read'),
    path('poll/new/', views.create_poll, name='create_poll'),
    path('poll/<int:pk>/vote/', views.vote, name='vote'),
    path('terms/', views.terms, name='terms'),
    path('chat/', include('chat.urls')),
    path('news/', chat_views.news_page, name='news'),
]
