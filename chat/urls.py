from django.urls import path
from . import views

urlpatterns = [
    path("", views.chat_page, name="chat"),
    path("news/", views.news_page, name="news"),
    path("saved/", views.library, name="saved"),
    path("search/", views.library, name="search"),
    path("messages/<int:pk>/bookmark/", views.bookmark, name="bookmark"),
]
