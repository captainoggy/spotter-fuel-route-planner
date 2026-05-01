from __future__ import annotations

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


def healthcheck(_: object) -> JsonResponse:
    return JsonResponse({"status": "ok"})


def readiness(_: object) -> JsonResponse:
    payload = {"database": "ok", "cache": "ok"}
    status = 200

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # pragma: no cover - readiness plumbing
        payload["database"] = f"error: {exc}"
        status = 503

    try:
        cache.set("readiness", "ok", timeout=5)
        payload["cache"] = cache.get("readiness")
    except Exception as exc:  # pragma: no cover - readiness plumbing
        payload["cache"] = f"error: {exc}"
        status = 503

    payload["status"] = "ok" if status == 200 else "degraded"
    return JsonResponse(payload, status=status)
