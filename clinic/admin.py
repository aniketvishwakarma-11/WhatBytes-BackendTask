from django.contrib import admin

from .models import Doctor, Patient, PatientDoctorMapping


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ["name", "age", "gender", "phone", "created_by", "created_at"]
    list_filter = ["gender", "created_at"]
    search_fields = ["name", "phone"]
    raw_id_fields = ["created_by"]


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ["name", "specialization", "email", "experience_years", "created_by"]
    list_filter = ["specialization"]
    search_fields = ["name", "specialization", "email"]
    raw_id_fields = ["created_by"]


@admin.register(PatientDoctorMapping)
class PatientDoctorMappingAdmin(admin.ModelAdmin):
    list_display = ["patient", "doctor", "assigned_by", "created_at"]
    raw_id_fields = ["patient", "doctor", "assigned_by"]
