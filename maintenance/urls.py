from django.urls import path

from . import views

app_name = "maintenance"

urlpatterns = [
    path("", views.work_order_list, name="list"),
    path("new/", views.work_order_create, name="create"),
    path("<int:pk>/", views.work_order_detail, name="detail"),
    path("<int:pk>/edit/", views.work_order_edit, name="edit"),
    path("<int:pk>/move/", views.work_order_move, name="move"),
]
