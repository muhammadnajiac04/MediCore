from django.contrib.auth import views as auth_views
from django.urls import path

from .views import profile_detail, profile_edit

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="accounts/login.html"),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
    path("profile/", profile_detail, name="profile_detail"),
    path("profile/edit/", profile_edit, name="profile_edit"),
    path("profile/<int:user_id>/", profile_detail, name="patient_profile_detail"),
]