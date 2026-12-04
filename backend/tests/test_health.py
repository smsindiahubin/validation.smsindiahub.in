import pytest
from django.urls import reverse
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_liveness_endpoint():
    """Verify that /api/health/ returns HTTP 200 with healthy service metadata."""
    client = APIClient()
    url = reverse("health-liveness")
    response = client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "validation.smsindiahub.api"
    assert "version" in data
