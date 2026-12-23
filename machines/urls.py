from django.urls import path

from . import views

app_name = "machines"

urlpatterns = [
    path("", views.MachineListView.as_view(), name="list"),
    path("new/", views.MachineCreateView.as_view(), name="create"),
    path("<int:pk>/", views.MachineDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.MachineUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.MachineDeleteView.as_view(), name="delete"),
]
