import pytest
from unittest.mock import patch
from rest_framework import status

from accounts.serializers import RegisterSerializer

REGISTER = "/api/auth/register/"
LOGIN = "/api/auth/login/"
ME = "/api/auth/me/"
REFRESH = "/api/auth/token/refresh/"
PASSWORD = "Str0ngPass!23"


@pytest.mark.django_db
def test_register_returns_user_and_tokens(anon_client):
    response = anon_client.post(
        REGISTER,
        {"name": "Alice", "email": "Alice@Example.com", "password": PASSWORD},
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["name"] == "Alice"
    assert body["access"]
    assert body["refresh"]


@pytest.mark.django_db
def test_register_rejects_duplicate_email_case_insensitively(anon_client, user):
    response = anon_client.post(
        REGISTER,
        {"name": "Copy", "email": "OWNER@example.com", "password": PASSWORD},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.json()


@pytest.mark.django_db
def test_register_rejects_weak_password(anon_client):
    response = anon_client.post(
        REGISTER,
        {"name": "Weak", "email": "weak@example.com", "password": "123"},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.json()


@pytest.mark.django_db
def test_register_requires_name(anon_client):
    response = anon_client.post(
        REGISTER, {"email": "noname@example.com", "password": PASSWORD}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in response.json()


@pytest.mark.django_db
def test_login_returns_tokens(anon_client, user):
    response = anon_client.post(
        LOGIN, {"email": user.email, "password": PASSWORD}, format="json"
    )
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["access"]
    assert body["refresh"]
    assert body["user"]["email"] == user.email


@pytest.mark.django_db
def test_login_rejects_wrong_password(anon_client, user):
    response = anon_client.post(
        LOGIN, {"email": user.email, "password": "WrongPass!23"}, format="json"
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_me_requires_token(anon_client):
    assert anon_client.get(ME).status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_me_returns_profile(client, user):
    response = client.get(ME)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["email"] == user.email


@pytest.mark.django_db
def test_refresh_returns_new_access(anon_client, user):
    login = anon_client.post(
        LOGIN, {"email": user.email, "password": PASSWORD}, format="json"
    ).json()
    response = anon_client.post(REFRESH, {"refresh": login["refresh"]}, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["access"]


@pytest.mark.django_db
def test_refresh_rejects_garbage_token(anon_client):
    response = anon_client.post(REFRESH, {"refresh": "not-a-token"}, format="json")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_login_accepts_mixed_case_email(anon_client):
    anon_client.post(
        REGISTER,
        {"name": "Case", "email": "Case.User@Example.com", "password": PASSWORD},
        format="json",
    )
    for email in ("Case.User@Example.com", "case.user@example.com"):
        response = anon_client.post(
            LOGIN, {"email": email, "password": PASSWORD}, format="json"
        )
        assert response.status_code == status.HTTP_200_OK, email


@pytest.mark.django_db
def test_register_rejects_password_similar_to_email(anon_client):
    response = anon_client.post(
        REGISTER,
        {
            "name": "Test User",
            "email": "similaritytest@example.com",
            "password": "SimilarityTest1",
        },
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.json()


@pytest.mark.django_db
def test_register_duplicate_race_returns_400(anon_client, user):
    with patch.object(
        RegisterSerializer,
        "validate_email",
        lambda self, value: value.strip().lower(),
    ):
        response = anon_client.post(
            REGISTER,
            {"name": "Race", "email": user.email, "password": PASSWORD},
            format="json",
        )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.json()
