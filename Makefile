.PHONY: install fmt lint check test coverage-strict migrate seed run clean

install:
	pip install -r requirements/dev.txt
	pre-commit install

fmt:
	ruff check --fix .
	black .

lint:
	ruff check .
	black --check .

check: lint test coverage-strict

test:
	pytest

coverage-strict:
	coverage report \
		--include='*/services.py,*/selectors.py,*/validators.py' \
		--fail-under=90 --show-missing

migrate:
	python manage.py makemigrations
	python manage.py migrate

seed:
	python manage.py seed_demo

run:
	python manage.py runserver

clean:
	rm -rf htmlcov .coverage .pytest_cache .ruff_cache logs/*.log
