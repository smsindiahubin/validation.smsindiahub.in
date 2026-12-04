from rest_framework import serializers
from apps.accounts.models import User, UserRole


class AdminUserSerializer(serializers.ModelSerializer):
    """
    Serializer for managing privileged Super Admin platform users.
    Only the two designated original root administrators can create new admin users.
    Newly created admin users can NEVER be root admins.
    """

    password = serializers.CharField(
        write_only=True,
        required=True,
        min_length=8,
        style={"input_type": "password"},
        help_text="Secure password for the new administrative user.",
    )
    is_root_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
            "role",
            "is_staff",
            "is_root_admin",
            "is_active",
            "last_login",
            "date_joined",
            "created_at",
        ]
        read_only_fields = ["id", "role", "is_staff", "is_root_admin", "last_login", "date_joined", "created_at"]

    def validate_email(self, value: str) -> str:
        normalized_email = value.strip().lower()
        if User.objects.filter(email=normalized_email).exists():
            raise serializers.ValidationError("An administrative user with this email already exists.")
        return normalized_email

    def create(self, validated_data):
        password = validated_data.pop("password")
        # Newly created admins are strictly non-root
        user = User.objects.create_user(
            role=UserRole.SUPER_ADMIN,
            is_staff=True,
            is_active=validated_data.get("is_active", True),
            is_root_admin=False,
            password=password,
            **validated_data,
        )
        return user
