from collections.abc import Mapping

from django.contrib.auth import authenticate
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .delivery import deliver
from .events import fire_trigger
from .models import DeliveryAttempt, NotificationProfile, NotificationTemplate, Trigger
from .serializers import (
    NotificationProfileSerializer, NotificationTemplateSerializer, RegistrationSerializer,
    TestSendSerializer, TriggerSerializer,
)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        if not isinstance(request.data, Mapping):
            return Response({"detail": "Expected an object."}, status=400)
        username = request.data.get("username")
        password = request.data.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return Response({"detail": "Username and password are required."}, status=400)
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        token, _ = Token.objects.get_or_create(user=user)
        fire_trigger("login", user)
        return Response({"token": token.key, "username": user.username, "is_staff": user.is_staff})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        request.auth.delete()
        fire_trigger("logout", user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response({"username": request.user.username, "is_staff": request.user.is_staff})



class RegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"username": user.username, "email": user.email}, status=201)


class ProfileView(APIView):
    def get(self, request):
        profile, _ = NotificationProfile.objects.get_or_create(user=request.user)
        return Response(NotificationProfileSerializer(profile).data)

    def patch(self, request):
        profile, _ = NotificationProfile.objects.get_or_create(user=request.user)
        serializer = NotificationProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TriggerViewSet(viewsets.ModelViewSet):
    queryset = Trigger.objects.order_by("id")
    serializer_class = TriggerSerializer
    permission_classes = [IsAdminUser]


class NotificationTemplateViewSet(viewsets.ModelViewSet):
    queryset = NotificationTemplate.objects.select_related("trigger").order_by("trigger_id", "channel")
    serializer_class = NotificationTemplateSerializer
    permission_classes = [IsAdminUser]

    @action(detail=True, methods=["post"], url_path="test-send")
    def test_send(self, request, pk=None):
        template = self.get_object()
        serializer = TestSendSerializer(data=request.data, context={"template": template})
        serializer.is_valid(raise_exception=True)
        recipient = serializer.validated_data
        values = {
            "username": recipient.get("username", request.user.username),
            "email": recipient.get("email", request.user.email),
            "phone": recipient.get("phone", ""),
            "trigger_name": template.trigger.name,
        }
        attempt = deliver(template, recipient, values)
        response = {
            "id": attempt.pk, "status": attempt.status,
            "provider_message_id": attempt.provider_message_id, "error": attempt.error,
        }
        return Response(response, status=200 if attempt.status == DeliveryAttempt.Status.ACCEPTED else 502)
