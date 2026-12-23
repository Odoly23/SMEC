from django.urls import path

from . import views

app_name = "control"

urlpatterns = [
    path("", views.control_list, name="list"),
    path("request/", views.control_request, name="request"),
    path("<int:pk>/decide/", views.control_decide, name="decide"),
]
