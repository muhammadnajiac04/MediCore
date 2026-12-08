from django.contrib.auth import views as auth_views
from django.urls import path

from .views import (
    access_grant_create,
    access_grant_list,
    access_grant_revoke,
    profile_detail,
    profile_edit,
    register,
)

urlpatterns = [
    path("register/", register, name="register"),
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

    path("access/", access_grant_list, name="access_grant_list"),
    path("access/grant/", access_grant_create, name="access_grant_create"),
    path(
    "access/<int:grant_id>/revoke/",
    access_grant_revoke,
    name="access_grant_revoke",
),
]