import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from clinic.models import Doctor, Patient

PASSWORD = "Str0ngPass!23"


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


def auth_client(user):
    client = APIClient()
    token = RefreshToken.for_user(user).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def anon_client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="owner@example.com", name="Owner", password=PASSWORD
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other@example.com", name="Other", password=PASSWORD
    )


@pytest.fixture
def client(user):
    return auth_client(user)


@pytest.fixture
def other_client(other_user):
    return auth_client(other_user)


@pytest.fixture
def patient(user):
    return Patient.objects.create(
        created_by=user, name="Asha", age=40, gender="F", phone="9876500000"
    )


@pytest.fixture
def other_patient(other_user):
    return Patient.objects.create(
        created_by=other_user, name="Vikram", age=52, gender="M", phone="9876500001"
    )


@pytest.fixture
def doctor(user):
    return Doctor.objects.create(
        created_by=user,
        name="Rao",
        specialization="Cardiology",
        email="rao@clinic.example.com",
        phone="9876511111",
        experience_years=10,
    )


@pytest.fixture
def other_doctor(other_user):
    return Doctor.objects.create(
        created_by=other_user,
        name="Sen",
        specialization="Neurology",
        email="sen@clinic.example.com",
        phone="9876511112",
        experience_years=7,
    )
