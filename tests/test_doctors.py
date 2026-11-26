import pytest
from rest_framework import status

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
def test_create_doctor_sets_creator(client, user):
    response = client.post(LIST, PAYLOAD, format="json")
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["created_by"] == user.id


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
