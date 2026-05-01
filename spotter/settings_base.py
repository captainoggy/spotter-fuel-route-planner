import json
import logging
import os
from pathlib import Path
import importlib.util
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent

ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    for line in ENV_PATH.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    value = env(key)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def env_int(key: str, default: int) -> int:
    value = env(key)
    return int(value) if value is not None else default


def env_list(key: str, default: str = "") -> list[str]:
    value = env(key, default) or ""
    return [item.strip() for item in value.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "spotter-dev-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")


def database_config() -> dict:
    database_url = env("DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
    parsed = urlparse(database_url)
    if parsed.scheme in {"sqlite", "sqlite3"}:
        raw_path = parsed.path if parsed.path else str(BASE_DIR / "db.sqlite3")
        if raw_path in {"/db.sqlite3", "db.sqlite3"}:
            db_name = str(BASE_DIR / "db.sqlite3")
        else:
            db_name = raw_path
        if db_name.startswith("/") and db_name != "/db.sqlite3":
            return {"ENGINE": "django.db.backends.sqlite3", "NAME": db_name}
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": str(BASE_DIR / db_name)}
    if parsed.scheme in {"postgres", "postgresql"}:
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username or "",
            "PASSWORD": parsed.password or "",
            "HOST": parsed.hostname or "localhost",
            "PORT": parsed.port or 5432,
            "CONN_MAX_AGE": env_int("DATABASE_CONN_MAX_AGE", 60),
        }
    raise ValueError(f"Unsupported DATABASE_URL scheme: {parsed.scheme}")


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "fuel",
    "routing",
    "trips",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.RequestIDMiddleware",
    "core.middleware.SimpleRateLimitMiddleware",
]

ROOT_URLCONF = "spotter.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "spotter.wsgi.application"
ASGI_APPLICATION = "spotter.asgi.application"

DATABASES = {"default": database_config()}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = env("DJANGO_TIME_ZONE", "America/Chicago")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    "DEFAULT_THROTTLE_CLASSES": [],
}

cache_url = env("CACHE_URL", "locmem://spotter")
redis_available = importlib.util.find_spec("redis") is not None
if cache_url.startswith("redis://") and redis_available:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": cache_url,
            "TIMEOUT": env_int("CACHE_DEFAULT_TIMEOUT_SECONDS", 3600),
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "spotter-default",
            "TIMEOUT": env_int("CACHE_DEFAULT_TIMEOUT_SECONDS", 3600),
        }
    }

LOG_LEVEL = env("LOG_LEVEL", "INFO")
LOG_AS_JSON = env_bool("LOG_AS_JSON", False)


class JsonFormatter(logging.Formatter):
    def format(self, record):  # pragma: no cover - logging plumbing
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "request_id"):
            payload["request_id"] = record.request_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s",
        },
        "json": {
            "()": "spotter.settings_base.JsonFormatter",
        },
    },
    "filters": {
        "request_id": {
            "()": "core.logging.RequestIDFilter",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "json" if LOG_AS_JSON else "standard",
        }
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
}

OPENROUTESERVICE_API_KEY = env("OPENROUTESERVICE_API_KEY", "")
OPENROUTESERVICE_BASE_URL = env("OPENROUTESERVICE_BASE_URL", "https://api.openrouteservice.org").rstrip("/")
OSRM_BASE_URL = env("OSRM_BASE_URL", "").rstrip("/")
NOMINATIM_BASE_URL = env("NOMINATIM_BASE_URL", "").rstrip("/")
US_CENSUS_GEOCODER_BASE_URL = env("US_CENSUS_GEOCODER_BASE_URL", "https://geocoding.geo.census.gov").rstrip("/")
ROUTING_PROVIDER = env("ROUTING_PROVIDER", "osrm")
GEOCODING_PROVIDER = env("GEOCODING_PROVIDER", "census")
FUEL_ROUTE_CORRIDOR_MILES = env_int("FUEL_ROUTE_CORRIDOR_MILES", 6)
FUEL_MAX_DETOUR_MILES = env_int("FUEL_MAX_DETOUR_MILES", 10)
FUEL_DEFAULT_RANGE_MILES = env_int("FUEL_DEFAULT_RANGE_MILES", 500)
FUEL_DEFAULT_MPG = env_int("FUEL_DEFAULT_MPG", 10)
PROVIDER_TIMEOUT_SECONDS = env_int("PROVIDER_TIMEOUT_SECONDS", 20)
PROVIDER_MAX_RETRIES = env_int("PROVIDER_MAX_RETRIES", 3)
API_RATE_LIMIT_REQUESTS = env_int("API_RATE_LIMIT_REQUESTS", 30)
API_RATE_LIMIT_WINDOW_SECONDS = env_int("API_RATE_LIMIT_WINDOW_SECONDS", 60)
ENABLE_PROVIDER_FALLBACK = env_bool("ENABLE_PROVIDER_FALLBACK", True)

GEOCODE_QUEUE_BATCH_SIZE = env_int("GEOCODE_QUEUE_BATCH_SIZE", 250)
