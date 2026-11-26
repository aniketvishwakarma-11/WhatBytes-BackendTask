import pytest
from django.db.utils import OperationalError
from rest_framework import status
from unittest.mock import patch

from config.exceptions import api_exception_handler


@pytest.mark.django_db
def test_health_reports_database(anon_client):
    response = anon_client.get("/api/health/")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_503_when_database_is_down(anon_client):
    with patch("config.views.connection") as connection:
        connection.cursor.side_effect = OperationalError("down")
        response = anon_client.get("/api/health/")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json() == {"status": "error", "database": "unavailable"}


def test_unhandled_exception_becomes_json_500():
    response = api_exception_handler(ValueError("boom"), {})
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.data == {"detail": "Internal server error."}
