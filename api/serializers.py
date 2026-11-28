from rest_framework import serializers
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field, OpenApiTypes
from accounts.models import User
from inventory.models import Equipment, Category
from reservations.models import Reservation, BorrowingRecord, Notification


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'code', 'icon', 'description', 'created_at']


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    assigned_categories = CategorySerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email',
            'role', 'role_display', 'department', 'contact_number',
            'student_or_employee_id', 'is_active', 'date_joined',
            'assigned_categories',
        ]
        read_only_fields = ['id', 'role_display', 'date_joined']


class EquipmentSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source='category', write_only=True
    )
    is_available = serializers.BooleanField(read_only=True)
    condition_display = serializers.CharField(source='get_condition_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    access_level_display = serializers.CharField(source='get_access_level_display', read_only=True)
    qr_code_url = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = [
            'id', 'asset_code', 'serial_number', 'name', 'category', 'category_id',
            'item_type', 'location', 'condition', 'condition_display',
            'status', 'status_display', 'access_level', 'access_level_display',
            'is_active', 'is_available',
            'description', 'qr_code_image', 'qr_code_url', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'qr_code_image', 'created_at', 'updated_at']

    @extend_schema_field(OpenApiTypes.STR)
    def get_qr_code_url(self, obj):
        if obj.qr_code_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.qr_code_image.url)
            return obj.qr_code_image.url
        return None


class ReservationSerializer(serializers.ModelSerializer):
    borrower = UserSerializer(read_only=True)
    equipment = EquipmentSerializer(read_only=True)
    reviewed_by = UserSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Reservation
        fields = [
            'id', 'borrower', 'equipment', 'requested_start_date', 'requested_end_date',
            'purpose', 'status', 'status_display', 'review_notes', 'reviewed_by',
            'reviewed_at', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'review_notes', 'reviewed_by', 'reviewed_at', 'created_at', 'updated_at']


class ReservationCreateSerializer(serializers.Serializer):
    equipment_id = serializers.IntegerField()
    requested_start_date = serializers.DateTimeField()
    requested_end_date = serializers.DateTimeField()
    purpose = serializers.CharField(max_length=1000)

    def validate(self, data):
        start = data.get('requested_start_date')
        end = data.get('requested_end_date')
        if start >= end:
            raise serializers.ValidationError({"requested_end_date": "End date must be after start date."})
        if end <= timezone.now():
            raise serializers.ValidationError({"requested_end_date": "End date cannot be in the past."})
        return data


class ReservationReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['approve', 'reject'])
    review_notes = serializers.CharField(min_length=3, max_length=1000, required=True)


class BorrowingRecordSerializer(serializers.ModelSerializer):
    equipment = EquipmentSerializer(read_only=True)
    borrower = UserSerializer(read_only=True)
    issued_by = UserSerializer(read_only=True)
    returned_by_custodian = UserSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    time_remaining_or_overdue = serializers.CharField(read_only=True)

    class Meta:
        model = BorrowingRecord
        fields = [
            'id', 'reservation', 'equipment', 'borrower', 'issued_by',
            'issued_at', 'expected_return_date', 'condition_on_release',
            'release_notes', 'returned_at', 'returned_by_custodian',
            'condition_on_return', 'return_notes', 'status', 'status_display',
            'is_overdue', 'time_remaining_or_overdue', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'returned_at', 'created_at', 'updated_at']


class IssueEquipmentSerializer(serializers.Serializer):
    equipment_id = serializers.IntegerField()
    borrower_id = serializers.IntegerField()
    expected_return_date = serializers.DateTimeField()
    condition_on_release = serializers.ChoiceField(
        choices=Equipment.Condition.choices, default=Equipment.Condition.GOOD
    )
    release_notes = serializers.CharField(required=False, allow_blank=True)
    reservation_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_expected_return_date(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Expected return date must be in the future.")
        return value


class ReturnEquipmentSerializer(serializers.Serializer):
    condition_on_return = serializers.ChoiceField(choices=Equipment.Condition.choices)
    return_notes = serializers.CharField(required=False, allow_blank=True)


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'id', 'recipient', 'title', 'message', 'notification_type',
            'is_read', 'action_url', 'created_at'
        ]
        read_only_fields = ['id', 'recipient', 'title', 'message', 'notification_type', 'created_at']
