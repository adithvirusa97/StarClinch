from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .api import (
    LoginView, LogoutView, MeView, NotificationTemplateViewSet, ProfileView,
    RegistrationView, TriggerViewSet,
)

router = DefaultRouter()
router.register("triggers", TriggerViewSet)
router.register("templates", NotificationTemplateViewSet)

urlpatterns = [
    path("auth/register/", RegistrationView.as_view(), name="api-register"),
    path("auth/profile/", ProfileView.as_view(), name="api-profile"),
    path("auth/login/", LoginView.as_view(), name="api-login"),
    path("auth/logout/", LogoutView.as_view(), name="api-logout"),
    path("auth/me/", MeView.as_view(), name="api-me"),
    path("", include(router.urls)),
]
