from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes

from accounts.models import User
from accounts.permissions import IsCustodianOrAdminUser, IsAdministratorUser, IsOwnerOrStaff
from inventory.models import Equipment, Category
from reservations.models import Reservation, BorrowingRecord, Notification
from reservations.services import (
    create_reservation_with_lock, approve_reservation_service,
    reject_reservation_service, issue_equipment_service,
    return_equipment_service, ReservationConflictError,
    monitor_and_sync_overdue_borrowings
)
from api.serializers import (
    UserSerializer, EquipmentSerializer, CategorySerializer,
    ReservationSerializer, ReservationCreateSerializer, ReservationReviewSerializer,
    BorrowingRecordSerializer, IssueEquipmentSerializer, ReturnEquipmentSerializer,
    NotificationSerializer
)


class LoginAPIView(APIView):
    """
    User login endpoint returning JWT tokens and DRF AuthToken for mobile (Flutter) and web clients.
    """
    permission_classes = [AllowAny]

    @extend_schema(
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'university_id': {'type': 'string', 'description': 'Official Student or Employee ID'},
                    'username': {'type': 'string', 'description': 'Fallback username or University ID'},
                    'password': {'type': 'string'},
                },
                'required': ['password'],
            }
        },
        responses={200: UserSerializer}
    )
    def post(self, request):
        identifier = (
            request.data.get('university_id')
            or request.data.get('student_or_employee_id')
            or request.data.get('username')
            or ''
        ).strip()
        password = request.data.get('password')

        if not identifier or not password:
            return Response(
                {'detail': 'Student / Employee ID and password are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        matched_user = User.objects.filter(student_or_employee_id__iexact=identifier).first()
        auth_username = matched_user.username if matched_user else identifier

        user = authenticate(username=auth_username, password=password)
        if not user:
            return Response(
                {'detail': 'Invalid Student / Employee ID or password.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not user.is_active:
            return Response(
                {'detail': 'User account is deactivated.'},
                status=status.HTTP_403_FORBIDDEN
            )

        refresh = RefreshToken.for_user(user)
        token, _ = Token.objects.get_or_create(user=user)

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'token': token.key,
            'user': UserSerializer(user).data
        })


class LogoutAPIView(APIView):
    """
    Logs out the authenticated user.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: {'type': 'object', 'properties': {'detail': {'type': 'string'}}}})
    def post(self, request):
        # Delete DRF Token if exists
        Token.objects.filter(user=request.user).delete()
        return Response({'detail': 'Logged out successfully.'})


class UserProfileAPIView(APIView):
    """
    Returns the authenticated user's profile and current borrowing status.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSerializer})
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class CategoryViewSet(viewsets.ModelViewSet):
    """
    Category classification endpoints.
    """
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_custodian and user.assigned_categories.exists():
            return user.assigned_categories.all()
        return Category.objects.all()

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsCustodianOrAdminUser()]
        return [IsAuthenticated()]


class EquipmentViewSet(viewsets.ModelViewSet):
    """
    Equipment Inventory CRUD, search, filter, and QR code lookup.
    """
    queryset = Equipment.objects.select_related('category').all()
    serializer_class = EquipmentSerializer
    search_fields = ['asset_code', 'name', 'serial_number', 'location', 'item_type']
    filterset_fields = ['category', 'condition', 'status', 'is_active', 'access_level']
    ordering_fields = ['asset_code', 'name', 'created_at']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return Equipment.objects.none()
        user = self.request.user
        qs = Equipment.objects.select_related('category').all()
        # Student borrower restrictions: only see items allowed for all
        if user.role == User.Role.STUDENT:
            qs = qs.filter(access_level=Equipment.AccessLevel.ALL)
        # Category-scoped custodian: only see items in assigned categories
        if user.is_custodian and user.assigned_categories.exists():
            qs = qs.filter(category__in=user.assigned_categories.all())
        return qs

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy', 'toggle_active']:
            return [IsCustodianOrAdminUser()]
        return [IsAuthenticated()]

    def perform_destroy(self, instance):
        # Soft deactivation rather than permanent deletion
        instance.soft_deactivate()

    @extend_schema(
        parameters=[
            OpenApiParameter('code', OpenApiTypes.STR, description='Scanned QR asset code (e.g. UNIV-EQ-001)', required=True)
        ],
        responses={200: EquipmentSerializer}
    )
    @action(detail=False, methods=['get'], url_path='lookup-qr')
    def lookup_qr(self, request):
        code = request.query_params.get('code')
        if not code:
            return Response({'detail': 'Query parameter "code" is required.'}, status=status.HTTP_400_BAD_REQUEST)

        equipment = self.get_queryset().filter(asset_code__iexact=code.strip()).first()
        if not equipment:
            return Response({'detail': f'Equipment with asset code "{code}" not found.'}, status=status.HTTP_404_NOT_FOUND)

        return Response(self.get_serializer(equipment).data)

    @action(detail=True, methods=['post'], url_path='toggle-active', permission_classes=[IsCustodianOrAdminUser])
    def toggle_active(self, request, pk=None):
        equipment = self.get_object()
        if equipment.is_active:
            equipment.soft_deactivate()
            msg = f"Equipment '{equipment.asset_code}' soft-deactivated."
        else:
            equipment.reactivate()
            msg = f"Equipment '{equipment.asset_code}' reactivated."
        return Response({'detail': msg, 'is_active': equipment.is_active, 'status': equipment.status})


class ReservationViewSet(viewsets.ModelViewSet):
    """
    Equipment Reservation lifecycle management with conflict prevention and approval workflow.
    """
    queryset = Reservation.objects.all()
    serializer_class = ReservationSerializer
    search_fields = ['equipment__asset_code', 'equipment__name', 'borrower__username', 'purpose']
    filterset_fields = ['status', 'equipment']
    ordering_fields = ['requested_start_date', 'created_at']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return Reservation.objects.none()
        user = self.request.user
        qs = Reservation.objects.select_related('borrower', 'equipment', 'reviewed_by').all()
        if user.is_borrower:
            return qs.filter(borrower=user)
        if user.is_custodian and user.assigned_categories.exists():
            return qs.filter(equipment__category__in=user.assigned_categories.all())
        return qs

    def create(self, request, *args, **kwargs):
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        equipment = get_object_or_404(Equipment, pk=serializer.validated_data['equipment_id'])
        if equipment.access_level == Equipment.AccessLevel.FACULTY_ONLY and request.user.role == User.Role.STUDENT:
            return Response(
                {'detail': 'This equipment is restricted to Faculty only. Students cannot reserve this item.'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            reservation = create_reservation_with_lock(
                borrower=request.user,
                equipment_id=serializer.validated_data['equipment_id'],
                start_date=serializer.validated_data['requested_start_date'],
                end_date=serializer.validated_data['requested_end_date'],
                purpose=serializer.validated_data['purpose'],
            )
            return Response(
                ReservationSerializer(reservation, context={'request': request}).data,
                status=status.HTTP_201_CREATED
            )
        except ReservationConflictError as e:
            return Response({'detail': str(e), 'conflict': True}, status=status.HTTP_409_CONFLICT)
        except (DjangoValidationError, Exception) as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(request=ReservationReviewSerializer, responses={200: ReservationSerializer})
    @action(detail=True, methods=['post'], url_path='review', permission_classes=[IsCustodianOrAdminUser])
    def review(self, request, pk=None):
        reservation = self.get_object()
        serializer = ReservationReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data['action']
        review_notes = serializer.validated_data['review_notes']

        try:
            if action_type == 'approve':
                updated = approve_reservation_service(reservation.pk, request.user, review_notes)
            else:
                updated = reject_reservation_service(reservation.pk, request.user, review_notes)
            return Response(ReservationSerializer(updated, context={'request': request}).data)
        except (ReservationConflictError, DjangoValidationError) as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], url_path='cancel', permission_classes=[IsOwnerOrStaff])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        if reservation.status != Reservation.Status.PENDING:
            return Response(
                {'detail': f"Cannot cancel reservation in state '{reservation.status}'."},
                status=status.HTTP_400_BAD_REQUEST
            )
        reservation.status = Reservation.Status.CANCELLED
        reservation.save(update_fields=['status', 'updated_at'])
        return Response({'detail': 'Reservation cancelled successfully.'})


class BorrowingViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Equipment issuance, returns, and overdue tracking.
    """
    queryset = BorrowingRecord.objects.all()
    serializer_class = BorrowingRecordSerializer
    search_fields = ['equipment__asset_code', 'equipment__name', 'borrower__username']
    filterset_fields = ['status', 'condition_on_release', 'condition_on_return']
    ordering_fields = ['issued_at', 'expected_return_date']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return BorrowingRecord.objects.none()
        monitor_and_sync_overdue_borrowings()
        user = self.request.user
        qs = BorrowingRecord.objects.select_related(
            'equipment', 'borrower', 'issued_by', 'returned_by_custodian'
        ).all()
        if user.is_borrower:
            return qs.filter(borrower=user)
        if user.is_custodian and user.assigned_categories.exists():
            return qs.filter(equipment__category__in=user.assigned_categories.all())
        return qs

    @extend_schema(request=IssueEquipmentSerializer, responses={201: BorrowingRecordSerializer})
    @action(detail=False, methods=['post'], url_path='issue', permission_classes=[IsCustodianOrAdminUser])
    def issue(self, request):
        serializer = IssueEquipmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        borrower = get_object_or_404(User, pk=serializer.validated_data['borrower_id'])

        try:
            record = issue_equipment_service(
                equipment_id=serializer.validated_data['equipment_id'],
                borrower=borrower,
                issued_by=request.user,
                expected_return_date=serializer.validated_data['expected_return_date'],
                condition_on_release=serializer.validated_data['condition_on_release'],
                release_notes=serializer.validated_data.get('release_notes', ''),
                reservation_id=serializer.validated_data.get('reservation_id'),
            )
            return Response(BorrowingRecordSerializer(record, context={'request': request}).data, status=status.HTTP_201_CREATED)
        except DjangoValidationError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(request=ReturnEquipmentSerializer, responses={200: BorrowingRecordSerializer})
    @action(detail=True, methods=['post'], url_path='return', permission_classes=[IsCustodianOrAdminUser])
    def process_return(self, request, pk=None):
        record = self.get_object()
        serializer = ReturnEquipmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = return_equipment_service(
                borrowing_id=record.pk,
                returned_by_custodian=request.user,
                condition_on_return=serializer.validated_data['condition_on_return'],
                return_notes=serializer.validated_data.get('return_notes', ''),
            )
            return Response(BorrowingRecordSerializer(updated, context={'request': request}).data)
        except DjangoValidationError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='scan-return', permission_classes=[IsCustodianOrAdminUser])
    def scan_return(self, request):
        """
        Confirm an equipment return by scanning its per-borrowing Return QR code
        (accepts borrowing_id or a scanned qr_url containing /borrowings/<id>/return/).
        """
        import re
        borrowing_id = request.data.get('borrowing_id')
        qr_url = request.data.get('qr_url', '')
        if not borrowing_id and qr_url:
            match = re.search(r'/borrowings/(\d+)/return', str(qr_url))
            if match:
                borrowing_id = int(match.group(1))
        if not borrowing_id:
            return Response({'detail': 'borrowing_id or valid qr_url is required.'}, status=status.HTTP_400_BAD_REQUEST)

        condition_on_return = request.data.get('condition_on_return') or Equipment.Condition.GOOD
        return_notes = request.data.get('return_notes', '')
        try:
            updated = return_equipment_service(
                borrowing_id=int(borrowing_id),
                returned_by_custodian=request.user,
                condition_on_return=condition_on_return,
                return_notes=return_notes,
            )
            return Response(BorrowingRecordSerializer(updated, context={'request': request}).data)
        except DjangoValidationError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], url_path='overdue')
    def overdue(self, request):
        monitor_and_sync_overdue_borrowings()
        now = timezone.now()
        qs = self.get_queryset().filter(status=BorrowingRecord.Status.OVERDUE)
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


class NotificationViewSet(viewsets.ModelViewSet):
    """
    In-App Notifications for the authenticated user.
    """
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return Notification.objects.none()
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({'detail': 'All notifications marked as read.'})

    @action(detail=True, methods=['post'], url_path='mark-read')
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response({'detail': 'Notification marked as read.'})


class BorrowerHistoryAPIView(APIView):
    """
    Retrieves complete past & present borrowing activity and reservation history for a borrower.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: {'type': 'object', 'properties': {'borrower': {'type': 'object'}, 'reservations': {'type': 'array', 'items': {'type': 'object'}}, 'borrowings': {'type': 'array', 'items': {'type': 'object'}}}}})
    def get(self, request):
        user = request.user
        target_user = user
        user_id = request.query_params.get('user_id')
        if user_id and user.is_custodian_or_admin:
            target_user = get_object_or_404(User, pk=user_id)

        reservations = Reservation.objects.filter(borrower=target_user).select_related('equipment')[:20]
        borrowings = BorrowingRecord.objects.filter(borrower=target_user).select_related('equipment')[:20]

        return Response({
            'borrower': UserSerializer(target_user).data,
            'reservations': ReservationSerializer(reservations, many=True, context={'request': request}).data,
            'borrowings': BorrowingRecordSerializer(borrowings, many=True, context={'request': request}).data,
        })


class DashboardStatsAPIView(APIView):
    """
    Summary balances, utilization, and overdue metrics for mobile dashboards.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: {'type': 'object', 'properties': {'total_equipment': {'type': 'integer'}, 'active_equipment': {'type': 'integer'}, 'available': {'type': 'integer'}, 'borrowed': {'type': 'integer'}, 'reserved': {'type': 'integer'}, 'overdue': {'type': 'integer'}, 'utilization_rate_pct': {'type': 'number'}}}})
    def get(self, request):
        monitor_and_sync_overdue_borrowings()
        user = request.user
        eq_qs = Equipment.objects.all()
        borrow_qs = BorrowingRecord.objects.all()

        if user.is_authenticated and user.is_custodian and user.assigned_categories.exists():
            categories = user.assigned_categories.all()
            eq_qs = eq_qs.filter(category__in=categories)
            borrow_qs = borrow_qs.filter(equipment__category__in=categories)

        total_equipment = eq_qs.count()
        active_equipment = eq_qs.filter(is_active=True).count()
        available = eq_qs.filter(is_active=True, status=Equipment.Status.AVAILABLE).count()
        borrowed = eq_qs.filter(status=Equipment.Status.BORROWED).count()
        reserved = eq_qs.filter(status=Equipment.Status.RESERVED).count()
        overdue = borrow_qs.filter(status=BorrowingRecord.Status.OVERDUE).count()

        utilization_rate = 0.0
        if active_equipment > 0:
            utilization_rate = round(((borrowed + reserved) / active_equipment) * 100, 1)

        return Response({
            'total_equipment': total_equipment,
            'active_equipment': active_equipment,
            'available': available,
            'borrowed': borrowed,
            'reserved': reserved,
            'overdue': overdue,
            'utilization_rate_pct': utilization_rate,
        })
