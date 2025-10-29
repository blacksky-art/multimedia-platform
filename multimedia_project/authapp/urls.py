from django.urls import path, include
from . import views
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("login/", views.login, name="login"),
    path("google-login/", views.google_login, name="google_login"),
    path("protected/", views.protected_route, name="protected"),
    path("change-password/", views.change_password, name="change_password"),
    path("update-role/<int:user_id>/", views.update_role, name="update_role"),
    path("profile/", views.user_profile, name="user_profile"),
    
    # JWT endpoints
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
]
