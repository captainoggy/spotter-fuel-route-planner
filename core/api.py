from rest_framework.schemas import get_schema_view


schema_view = get_schema_view(
    title="Spotter API",
    description="Fuel-optimized route planning API for US road trips.",
    version="1.0.0",
)
