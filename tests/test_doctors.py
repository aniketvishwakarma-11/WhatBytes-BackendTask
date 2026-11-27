import pytest
from unittest.mock import patch
from rest_framework import status
from rest_framework.validators import UniqueValidator

from clinic.models import PatientDoctorMapping
from clinic.serializers import DoctorSerializer

LIST = "/api/doctors/"
PAYLOAD = {
    "name": "Meera Iyer",
    "specialization": "Cardiology",
    "email": "meera.iyer@clinic.example.com",
    "phone": "9876522222",
    "experience_years": 12,
}


def detail(doctor_id):
    return f"/api/doctors/{doctor_id}/"


@pytest.mark.django_db
def test_create_doctor_reports_owner_flag(client):
    response = client.post(LIST, PAYLOAD, format="json")
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["is_owner"] is True
    assert "created_by" not in response.json()


@pytest.mark.django_db
def test_doctor_list_is_global(client, other_doctor):
    response = client.get(LIST)
    assert response.status_code == status.HTTP_200_OK
    assert other_doctor.id in [d["id"] for d in response.json()["results"]]


@pytest.mark.django_db
def test_retrieve_foreign_doctor_is_allowed(client, other_doctor):
    response = client.get(detail(other_doctor.id))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["email"] == other_doctor.email


@pytest.mark.django_db
def test_update_foreign_doctor_forbidden(client, other_doctor):
    response = client.put(
        detail(other_doctor.id),
        {
            "name": "Hijack",
            "specialization": "Neurology",
            "email": other_doctor.email,
            "phone": "9876511112",
            "experience_years": 7,
        },
        format="json",
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_delete_foreign_doctor_forbidden(client, other_doctor):
    assert client.delete(detail(other_doctor.id)).status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_duplicate_email_is_case_insensitive(client, doctor):
    response = client.post(
        LIST, {**PAYLOAD, "email": doctor.email.upper()}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.json()


@pytest.mark.django_db
def test_experience_out_of_range_rejected(client):
    response = client.post(
        LIST, {**PAYLOAD, "experience_years": 99}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "experience_years" in response.json()


@pytest.mark.django_db
def test_delete_own_doctor(client, doctor):
    assert client.delete(detail(doctor.id)).status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
def test_unauthenticated_returns_401(anon_client):
    assert anon_client.get(LIST).status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_other_users_doctor_is_not_owner(client, other_doctor):
    response = client.get(detail(other_doctor.id))
    assert response.json()["is_owner"] is False


@pytest.mark.django_db
def test_delete_doctor_with_assignments_conflicts(client, patient, doctor):
    mapping = PatientDoctorMapping.objects.create(patient=patient, doctor=doctor)
    response = client.delete(detail(doctor.id))
    assert response.status_code == status.HTTP_409_CONFLICT
    assert PatientDoctorMapping.objects.filter(pk=mapping.id).exists()
    mapping.delete()
    assert client.delete(detail(doctor.id)).status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
def test_doctor_duplicate_race_returns_400(client, doctor):
    # Bypass both validation layers so the DB constraint is what fires,
    # mimicking two concurrent requests that pass validation.
    with (
        patch.object(DoctorSerializer, "validate_email", lambda self, value: value),
        patch.object(UniqueValidator, "__call__", return_value=None),
    ):
        response = client.post(
            LIST, {**PAYLOAD, "email": doctor.email}, format="json"
        )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.json()


@pytest.mark.django_db
def test_doctor_update_duplicate_race_returns_400(client, doctor, other_doctor):
    with (
        patch.object(DoctorSerializer, "validate_email", lambda self, value: value),
        patch.object(UniqueValidator, "__call__", return_value=None),
    ):
        response = client.put(
            detail(doctor.id),
            {
                "name": doctor.name,
                "specialization": doctor.specialization,
                "email": other_doctor.email,
                "phone": doctor.phone,
                "experience_years": doctor.experience_years,
            },
            format="json",
        )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.json()
