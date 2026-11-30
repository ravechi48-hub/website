from rest_framework import permissions, serializers
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        form = AuthTokenSerializer(data=request.data, context={'request': request})
        form.is_valid(raise_exception=True)
        user = form.validated_data['user']
        if not user.is_staff:
            # Same wording as a wrong password, so accounts can't be probed
            raise serializers.ValidationError(
                {'non_field_errors': ['Unable to log in with provided credentials.']}
            )
        Token.objects.filter(user=user).delete()
        return Response({'token': Token.objects.create(user=user).key, 'username': user.get_username()})


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        request.auth.delete()
        return Response(status=204)
