from django.urls import path

from trips.views import TripPlanAPIView


urlpatterns = [
    path("plan/", TripPlanAPIView.as_view(), name="trip-plan"),
]

