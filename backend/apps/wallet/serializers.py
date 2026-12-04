from rest_framework import serializers

from apps.wallet.models import (
    PaymentMode,
    RechargeRequest,
    RechargeStatus,
    TransactionType,
    Wallet,
    WalletTransaction,
)


class WalletBalanceSerializer(serializers.ModelSerializer):
    available_paise = serializers.IntegerField(read_only=True)
    balance_inr = serializers.CharField(read_only=True)
    reserved_inr = serializers.CharField(read_only=True)
    available_inr = serializers.CharField(read_only=True)

    class Meta:
        model = Wallet
        fields = [
            "id",
            "balance_paise",
            "reserved_paise",
            "available_paise",
            "balance_inr",
            "reserved_inr",
            "available_inr",
            "currency",
            "is_locked",
            "updated_at",
        ]


class WalletTransactionSerializer(serializers.ModelSerializer):
    amount_inr = serializers.SerializerMethodField()
    balance_after_inr = serializers.SerializerMethodField()
    reserved_after_inr = serializers.SerializerMethodField()

    class Meta:
        model = WalletTransaction
        fields = [
            "id",
            "transaction_type",
            "amount_paise",
            "amount_inr",
            "balance_after_paise",
            "balance_after_inr",
            "reserved_after_paise",
            "reserved_after_inr",
            "reference_id",
            "reference_type",
            "description",
            "metadata",
            "created_at",
        ]

    def get_amount_inr(self, obj):
        return f"{obj.amount_paise / 100:.2f}"

    def get_balance_after_inr(self, obj):
        return f"{obj.balance_after_paise / 100:.2f}"

    def get_reserved_after_inr(self, obj):
        return f"{obj.reserved_after_paise / 100:.2f}"


class RechargeRequestCreateSerializer(serializers.ModelSerializer):
    amount_inr = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        write_only=True,
        help_text="Recharge amount in INR (minimum 100.00)",
    )

    class Meta:
        model = RechargeRequest
        fields = [
            "id",
            "amount_inr",
            "amount_paise",
            "payment_reference_utr",
            "payment_mode",
            "evidence_file",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "amount_paise", "status", "created_at"]

    def validate_amount_inr(self, value):
        if value < 100:
            raise serializers.ValidationError("Minimum recharge amount is 100.00 INR.")
        return value

    def create(self, validated_data):
        amount_inr = validated_data.pop("amount_inr")
        amount_paise = int(amount_inr * 100)
        validated_data["amount_paise"] = amount_paise
        return super().create(validated_data)


class RechargeRequestDetailSerializer(serializers.ModelSerializer):
    amount_inr = serializers.CharField(read_only=True)

    class Meta:
        model = RechargeRequest
        fields = [
            "id",
            "amount_paise",
            "amount_inr",
            "payment_reference_utr",
            "payment_mode",
            "evidence_file",
            "status",
            "review_notes",
            "reviewed_at",
            "created_at",
        ]
