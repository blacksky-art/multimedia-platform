from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from .models import User
from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    UserSerializer,
    ChangePasswordSerializer,
    UserRoleSerializer
)
from google.oauth2 import id_token
from google.auth.transport import requests as grequests

GOOGLE_CLIENT_ID = "776911166592-e88plbf71ugp8esg7adr0doliugk5hev.apps.googleusercontent.com"

# Custom JWT Token with user information in payload
class CustomAccessToken(AccessToken):
    def __init__(self, token=None, verify_expiration=True):
        super().__init__(token, verify_expiration)
        self.payload = self.payload.copy() if self.payload else {}

    @classmethod
    def for_user(cls, user):
        token = super().for_user(user)
        token.payload.update({
            'user_id': user.id,
            'email': user.email,
            'username': user.username,
            'role': user.role,
        })
        return token

# ---------------- SIGNUP ----------------
@api_view(["POST"])
@permission_classes([AllowAny])
def signup(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        email = serializer.validated_data["email"]
        if User.objects.filter(email=email).exists():
            return Response({"message": "Email already exists", "error": True}, status=400)
        serializer.save()
        return Response({"message": "User registered successfully", "error": False}, status=201)
    return Response({"message": serializer.errors, "error": True}, status=400)

# ---------------- LOGIN ----------------
@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.validated_data
        refresh = RefreshToken.for_user(user)
        # Use custom token with user information
        access_token = CustomAccessToken.for_user(user)
        return Response({
            "message": "Login successful",
            "error": False,
            "token": {
                "refresh": str(refresh),
                "access": str(access_token),
            },
            "user": UserSerializer(user).data,
        })
    return Response({"message": serializer.errors, "error": True}, status=401)

# ---------------- PROTECTED ROUTE ----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def protected_route(request):
    return Response({
        "message": "Protected route",
        "user": UserSerializer(request.user).data
    })

# ---------------- CHANGE PASSWORD ----------------
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Password updated successfully", "error": False})
    return Response({"message": serializer.errors, "error": True}, status=400)

# ---------------- UPDATE ROLE (ADMIN ONLY) ----------------
@api_view(["PATCH"])
@permission_classes([IsAdminUser])
def update_role(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    serializer = UserRoleSerializer(user, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Role updated successfully"})
    return Response({"message": serializer.errors, "error": True}, status=400)

# ---------------- GOOGLE LOGIN ----------------
@api_view(["POST"])
@permission_classes([AllowAny])
def google_login(request):
    credential = request.data.get("credential")
    if not credential:
        return Response({"message": "Credential is required", "error": True}, status=400)

    try:
        # Verify Google token
        idinfo = id_token.verify_oauth2_token(credential, grequests.Request(), GOOGLE_CLIENT_ID)

        email = idinfo.get("email")
        username = idinfo.get("name") or email.split("@")[0]

        # Get or create user with email
        user, created = User.objects.get_or_create(
            email=email, defaults={"username": username, "role": "user"}
        )

        refresh = RefreshToken.for_user(user)
        # Use custom token with user information
        access_token = CustomAccessToken.for_user(user)
        return Response({
            "message": "Google login successful",
            "error": False,
            "token": {
                "refresh": str(refresh),
                "access": str(access_token),
            },
            "user": UserSerializer(user).data,
            "is_new": created,
        })
    except ValueError:
        return Response({"message": "Invalid Google token", "error": True}, status=401)
    except Exception as e:
        print(f"Unexpected error in google_login: {e}")
        return Response({"message": "Google login failed", "error": True}, status=500)

# ---------------- USER PROFILE ----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_profile(request):
    user = request.user
    serializer = UserSerializer(user)
    return Response({
        "user": serializer.data,
        "message": "User profile fetched successfully"
    })
