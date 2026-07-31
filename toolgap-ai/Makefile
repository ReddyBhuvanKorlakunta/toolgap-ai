.PHONY: install test cov lint typecheck run demo docker-up docker-down

install:
	pip install -e ".[dev]"

test:
	pytest

cov:
	pytest --cov=toolgap_ai

lint:
	ruff check .

typecheck:
	mypy src

run:
	uvicorn toolgap_ai.api.app:app --reload

demo:
	toolgap demo

docker-up:
	docker compose up --build

docker-down:
	docker compose down
