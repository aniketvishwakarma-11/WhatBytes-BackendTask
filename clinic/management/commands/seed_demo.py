from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from clinic.models import Doctor, Patient, PatientDoctorMapping

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "DemoPass!2026"


class Command(BaseCommand):
    help = "Create a demo user with a few patients, doctors and mappings."

    @transaction.atomic
    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            email=DEMO_EMAIL, defaults={"name": "Demo User"}
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])

        patients = []
        for name, age, gender in [("Asha Kulkarni", 34, "F"), ("Vikram Mehta", 52, "M")]:
            patient, _ = Patient.objects.get_or_create(
                created_by=user,
                name=name,
                defaults={"age": age, "gender": gender, "phone": "9876500000"},
            )
            patients.append(patient)

        doctors = []
        for name, specialization, email in [
            ("Meera Iyer", "Cardiology", "meera.iyer@demo-clinic.example.com"),
            ("Arjun Rao", "Neurology", "arjun.rao@demo-clinic.example.com"),
        ]:
            doctor, _ = Doctor.objects.get_or_create(
                email=email,
                defaults={
                    "created_by": user,
                    "name": name,
                    "specialization": specialization,
                    "phone": "9876511111",
                    "experience_years": 9,
                },
            )
            doctors.append(doctor)

        PatientDoctorMapping.objects.get_or_create(
            patient=patients[0], doctor=doctors[0]
        )
        PatientDoctorMapping.objects.get_or_create(
            patient=patients[1], doctor=doctors[1]
        )

        self.stdout.write(
            self.style.SUCCESS(f"Demo login: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        )
