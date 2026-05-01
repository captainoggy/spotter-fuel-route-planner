from __future__ import annotations

import time
import uuid

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse

from core.logging import request_id_ctx


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        token = request_id_ctx.set(request_id)
        request.request_id = request_id
        try:
            response = self.get_response(request)
        finally:
            request_id_ctx.reset(token)
        response["X-Request-ID"] = request_id
        return response


class SimpleRateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith("/api/"):
            return self.get_response(request)

        identity = request.META.get("REMOTE_ADDR", "anonymous")
        window = settings.API_RATE_LIMIT_WINDOW_SECONDS
        bucket = int(time.time() // window)
        key = f"ratelimit:{identity}:{bucket}"
        try:
            count = cache.get(key, 0) + 1
            cache.set(key, count, timeout=window)
        except Exception:  # pragma: no cover - cache fallback
            count = 1

        if count > settings.API_RATE_LIMIT_REQUESTS:
            return JsonResponse(
                {"detail": "Rate limit exceeded. Please retry shortly."},
                status=429,
            )
        return self.get_response(request)

