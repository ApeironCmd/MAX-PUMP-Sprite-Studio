.PHONY: install run check test build windows docker-test
UV ?= uv

install:
	$(UV) sync --locked

run:
	$(UV) run --locked python -m max_pump_sprite_studio

check:
	$(UV) lock --check
	$(UV) run --locked ruff check src tests scripts examples main.py
	$(UV) run --locked ruff format --check src tests scripts examples main.py

test:
	$(UV) run --locked pytest -q

build:
	$(UV) lock --check
	$(UV) build

windows:
	pwsh -NoProfile -File ./build.ps1

docker-test:
	docker compose run --build --rm tests
