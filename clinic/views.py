from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Doctor, Patient, PatientDoctorMapping
from .permissions import IsCreatorOrReadOnly
from .serializers import DoctorSerializer, MappingSerializer, PatientSerializer


class PatientViewSet(viewsets.ModelViewSet):
    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "phone"]
    ordering_fields = ["name", "age", "created_at", "updated_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Patient.objects.filter(created_by=self.request.user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class DoctorViewSet(viewsets.ModelViewSet):
    queryset = Doctor.objects.all()
    serializer_class = DoctorSerializer
    permission_classes = [IsAuthenticated, IsCreatorOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "specialization", "email"]
    ordering_fields = ["name", "experience_years", "created_at"]
    ordering = ["name"]

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(created_by=self.request.user)
        except IntegrityError:
            raise ValidationError(
                {"email": ["A doctor with this email already exists."]}
            )

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError(
                {"email": ["A doctor with this email already exists."]}
            )

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "This doctor still has patient assignments. "
                        "Remove the mappings first."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )


class MappingListCreateView(generics.ListCreateAPIView):
    serializer_class = MappingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return PatientDoctorMapping.objects.filter(
            patient__created_by=self.request.user
        ).select_related("patient", "doctor")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(assigned_by=self.request.user)
        except IntegrityError:
            raise ValidationError(
                {"detail": "This doctor is already assigned to this patient."}
            )


class MappingDetailView(APIView):
    """GET <pk> reads by patient id; DELETE <pk> removes by mapping id.

    Both meanings share one URL shape because the assignment specifies
    /api/mappings/<patient_id>/ for reads and /api/mappings/<id>/ for
    deletions. Ownership is checked against the request user either way.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk, created_by=request.user)
        mappings = PatientDoctorMapping.objects.filter(patient=patient).select_related(
            "doctor"
        )
        doctors = []
        for mapping in mappings:
            doctor = DoctorSerializer(
                mapping.doctor, context={"request": request}
            ).data
            doctor["mapping_id"] = mapping.id
            doctors.append(doctor)
        return Response({"patient": PatientSerializer(patient).data, "doctors": doctors})

    def delete(self, request, pk):
        mapping = get_object_or_404(
            PatientDoctorMapping, pk=pk, patient__created_by=request.user
        )
        mapping.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
