from django.urls import path

from . import views

app_name = "licenses"

urlpatterns = [
    path("", views.check_view, name="check"),
    path("notify/", views.subscribe_view, name="subscribe"),
    path("notify/<int:pk>/cancel/", views.unsubscribe_view, name="unsubscribe"),
]
