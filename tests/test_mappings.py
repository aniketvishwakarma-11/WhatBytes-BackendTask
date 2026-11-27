import json
import pytest
from unittest.mock import patch
from rest_framework import status

from clinic.models import PatientDoctorMapping
from clinic.serializers import MappingSerializer

LIST = "/api/mappings/"


def detail(pk):
    return f"/api/mappings/{pk}/"


@pytest.mark.django_db
def test_assign_doctor_to_patient(client, patient, doctor):
    response = client.post(
        LIST, {"patient": patient.id, "doctor": doctor.id}, format="json"
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["patient_name"] == patient.name
    assert body["doctor_name"] == doctor.name


@pytest.mark.django_db
def test_duplicate_assignment_rejected(client, patient, doctor):
    client.post(LIST, {"patient": patient.id, "doctor": doctor.id}, format="json")
    response = client.post(
        LIST, {"patient": patient.id, "doctor": doctor.id}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "already assigned" in json.dumps(response.json())


@pytest.mark.django_db
def test_foreign_patient_cannot_be_assigned(client, other_patient, doctor):
    response = client.post(
        LIST, {"patient": other_patient.id, "doctor": doctor.id}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "patient" in response.json()


@pytest.mark.django_db
def test_foreign_patient_probe_reveals_nothing(client, other_patient, doctor):
    PatientDoctorMapping.objects.create(patient=other_patient, doctor=doctor)
    response = client.post(
        LIST, {"patient": other_patient.id, "doctor": doctor.id}, format="json"
    )
    body = response.json()
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "patient" in body
    assert "already assigned" not in json.dumps(body)


@pytest.mark.django_db
def test_nonexistent_patient_fails_like_foreign_patient(client, other_patient, doctor):
    foreign = client.post(
        LIST, {"patient": other_patient.id, "doctor": doctor.id}, format="json"
    )
    missing = client.post(
        LIST, {"patient": 999999, "doctor": doctor.id}, format="json"
    )
    assert foreign.status_code == missing.status_code == status.HTTP_400_BAD_REQUEST
    assert list(foreign.json()) == list(missing.json()) == ["patient"]


@pytest.mark.django_db
def test_unknown_doctor_rejected(client, patient):
    response = client.post(LIST, {"patient": patient.id, "doctor": 99999}, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "doctor" in response.json()


@pytest.mark.django_db
def test_list_is_scoped_to_own_patients(client, patient, doctor, other_patient, other_doctor):
    PatientDoctorMapping.objects.create(patient=patient, doctor=doctor)
    PatientDoctorMapping.objects.create(patient=other_patient, doctor=other_doctor)
    response = client.get(LIST)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["count"] == 1


@pytest.mark.django_db
def test_get_by_patient_id_returns_doctors_with_mapping_id(client, patient, doctor):
    mapping = PatientDoctorMapping.objects.create(patient=patient, doctor=doctor)
    response = client.get(detail(patient.id))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["patient"]["id"] == patient.id
    assert body["doctors"][0]["mapping_id"] == mapping.id


@pytest.mark.django_db
def test_get_by_foreign_patient_id_returns_404(client, other_patient):
    assert client.get(detail(other_patient.id)).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_delete_by_mapping_id(client, patient, doctor):
    mapping = PatientDoctorMapping.objects.create(patient=patient, doctor=doctor)
    assert client.delete(detail(mapping.id)).status_code == status.HTTP_204_NO_CONTENT
    assert not PatientDoctorMapping.objects.filter(pk=mapping.id).exists()


@pytest.mark.django_db
def test_delete_foreign_mapping_returns_404(client, other_patient, other_doctor):
    mapping = PatientDoctorMapping.objects.create(
        patient=other_patient, doctor=other_doctor
    )
    assert client.delete(detail(mapping.id)).status_code == status.HTTP_404_NOT_FOUND
    assert PatientDoctorMapping.objects.filter(pk=mapping.id).exists()


@pytest.mark.django_db
def test_unauthenticated_returns_401(anon_client):
    assert anon_client.get(LIST).status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_duplicate_race_returns_400(client, patient, doctor):
    client.post(LIST, {"patient": patient.id, "doctor": doctor.id}, format="json")
    with patch.object(MappingSerializer, "validate", lambda self, attrs: attrs):
        response = client.post(
            LIST, {"patient": patient.id, "doctor": doctor.id}, format="json"
        )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "already assigned" in json.dumps(response.json())
