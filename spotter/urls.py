from django.contrib import admin
from django.urls import include, path

from core.api import schema_view

urlpatterns = [
    path('', include('core.urls')),
    path('api/v1/trips/', include('trips.urls')),
    path('api/schema/', schema_view, name='api-schema'),
    path('admin/', admin.site.urls),
]
