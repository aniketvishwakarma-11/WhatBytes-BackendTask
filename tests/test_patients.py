import pytest
from rest_framework import status

from clinic.models import Patient

LIST = "/api/patients/"
PAYLOAD = {"name": "Ramesh", "age": 45, "gender": "M", "phone": "9876543210"}


def detail(patient_id):
    return f"/api/patients/{patient_id}/"


@pytest.mark.django_db
def test_create_patient_ignores_created_by_in_body(client, user, other_user):
    response = client.post(
        LIST, {**PAYLOAD, "created_by": other_user.id}, format="json"
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert Patient.objects.get(pk=response.json()["id"]).created_by == user


@pytest.mark.django_db
def test_list_returns_only_own_patients(client, patient, other_patient):
    response = client.get(LIST)
    assert response.status_code == status.HTTP_200_OK
    ids = [p["id"] for p in response.json()["results"]]
    assert ids == [patient.id]


@pytest.mark.django_db
def test_retrieve_own_patient(client, patient):
    response = client.get(detail(patient.id))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["name"] == patient.name


@pytest.mark.django_db
def test_retrieve_foreign_patient_returns_404(client, other_patient):
    assert client.get(detail(other_patient.id)).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_update_own_patient(client, patient):
    response = client.put(
        detail(patient.id),
        {"name": "Asha Patil", "age": 41, "gender": "F", "phone": "9876500000"},
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["name"] == "Asha Patil"


@pytest.mark.django_db
def test_update_foreign_patient_returns_404(client, other_patient):
    response = client.put(
        detail(other_patient.id),
        {"name": "Hijack", "age": 30, "gender": "M", "phone": "9876500000"},
        format="json",
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_delete_own_patient(client, patient):
    assert client.delete(detail(patient.id)).status_code == status.HTTP_204_NO_CONTENT
    assert not Patient.objects.filter(pk=patient.id).exists()


@pytest.mark.django_db
def test_delete_foreign_patient_returns_404(client, other_patient):
    assert (
        client.delete(detail(other_patient.id)).status_code == status.HTTP_404_NOT_FOUND
    )
    assert Patient.objects.filter(pk=other_patient.id).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload, field",
    [
        ({**PAYLOAD, "age": 200}, "age"),
        ({**PAYLOAD, "phone": "abc"}, "phone"),
        ({"age": 30, "gender": "M", "phone": "9876543210"}, "name"),
        ({**PAYLOAD, "gender": "X"}, "gender"),
    ],
)
def test_patient_validation_errors(client, payload, field):
    response = client.post(LIST, payload, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.json()


@pytest.mark.django_db
def test_search_filters_own_patients(client, user):
    Patient.objects.create(
        created_by=user, name="Bina", age=30, gender="F", phone="9876500002"
    )
    Patient.objects.create(
        created_by=user, name="Asha", age=40, gender="F", phone="9876500000"
    )
    response = client.get(LIST, {"search": "Bin"})
    assert [p["name"] for p in response.json()["results"]] == ["Bina"]


@pytest.mark.django_db
def test_unauthenticated_returns_401(anon_client):
    assert anon_client.get(LIST).status_code == status.HTTP_401_UNAUTHORIZED
