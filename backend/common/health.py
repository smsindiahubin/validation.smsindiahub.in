import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny

logger = logging.getLogger(__name__)


@api_view(["GET"])
@permission_classes([AllowAny])
def health_liveness(request):
    """
    Kubernetes / Docker liveness probe.
    Returns 200 if the web process is running.
    """
    return JsonResponse(
        {
            "status": "healthy",
            "service": "validation.smsindiahub.api",
            "version": "1.0.0",
        },
        status=200,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def health_readiness(request):
    """
    Readiness probe checking database and cache health.
    """
    checks = {
        "database": "unknown",
        "cache": "unknown",
    }
    all_healthy = True

    # Database check
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
            if row and row[0] == 1:
                checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
        all_healthy = False

    # Cache check
    try:
        cache.set("_health_check", "1", timeout=5)
        if cache.get("_health_check") == "1":
            checks["cache"] = "healthy"
        else:
            checks["cache"] = "degraded"
    except Exception as e:
        checks["cache"] = f"unhealthy: {str(e)}"
        all_healthy = False

    status_code = 200 if all_healthy else 503
    return JsonResponse(
        {
            "status": "ready" if all_healthy else "degraded",
            "checks": checks,
        },
        status=status_code,
    )
