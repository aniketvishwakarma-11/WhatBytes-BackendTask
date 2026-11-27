from rest_framework import serializers

from .models import Doctor, Patient, PatientDoctorMapping


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = [
            "id",
            "name",
            "age",
            "gender",
            "phone",
            "address",
            "medical_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class DoctorSerializer(serializers.ModelSerializer):
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = [
            "id",
            "name",
            "specialization",
            "email",
            "phone",
            "experience_years",
            "is_owner",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "is_owner", "created_at", "updated_at"]

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(
            request
            and request.user.is_authenticated
            and obj.created_by_id == request.user.id
        )

    def validate_email(self, value):
        value = value.strip().lower()
        existing = Doctor.objects.filter(email__iexact=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("A doctor with this email already exists.")
        return value


class MappingSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)

    class Meta:
        model = PatientDoctorMapping
        fields = [
            "id",
            "patient",
            "patient_name",
            "doctor",
            "doctor_name",
            "created_at",
        ]
        read_only_fields = ["id", "patient_name", "doctor_name", "created_at"]
        validators = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Scope the FK so foreign patient ids fail the same way as unknown
        # ones; otherwise validation leaks which foreign patients exist and
        # whether they are already assigned to a given doctor.
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["patient"].queryset = Patient.objects.filter(
                created_by=request.user
            )

    def validate(self, attrs):
        already_assigned = PatientDoctorMapping.objects.filter(
            patient=attrs["patient"], doctor=attrs["doctor"]
        ).exists()
        if already_assigned:
            raise serializers.ValidationError(
                {"detail": "This doctor is already assigned to this patient."}
            )
        return attrs
