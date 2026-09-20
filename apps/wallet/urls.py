from django.urls import path

from . import views

app_name = "wallet"

urlpatterns = [
    path("", views.wallet_home_view, name="home"),
    path("quick/", views.quick_access_view, name="quick_access"),
    path("add/", views.item_create_view, name="item_create"),
    path("checklist/<slug:slug>/", views.add_process_checklist_view, name="add_process_checklist"),
    path("<int:pk>/", views.item_detail_view, name="item_detail"),
    path("<int:pk>/edit/", views.item_edit_view, name="item_edit"),
    path("<int:pk>/delete/", views.item_delete_view, name="item_delete"),
    path("<int:pk>/pin/", views.toggle_pin_view, name="toggle_pin"),
    path("<int:pk>/file/", views.item_file_view, name="item_file"),
]
