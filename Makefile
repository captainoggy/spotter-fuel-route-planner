.PHONY: test check migrate import-fuel enqueue-geocodes geocode-batch runserver

check:
	python3 manage.py check

test:
	python3 manage.py test

migrate:
	python3 manage.py migrate

import-fuel:
	python3 manage.py import_fuel_prices /Users/dev/Downloads/fuel-prices-for-be-assessment.csv

enqueue-geocodes:
	python3 manage.py enqueue_station_geocoding --limit 500

geocode-batch:
	python3 manage.py run_geocode_worker --batch-size 100 --once

runserver:
	python3 manage.py runserver

