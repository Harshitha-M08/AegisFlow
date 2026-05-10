.PHONY: setup run test eval lint clean docker-up docker-down

# Setup environment
setup:
	python -m venv venv
	. venv/bin/activate && pip install -r requirements.txt
	cp .env.example .env
	@echo "✓ Environment set up. Edit .env with your OPENAI_API_KEY"

# Run locally (requires services running)
run:
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Run tests
test:
	pytest tests/ -v --cov=app

# Run evaluation
eval:
	python -m pytest tests/test_evals.py -v

# Format and lint
lint:
	black app/ tests/
	isort app/ tests/
	mypy app/ --ignore-missing-imports

# Docker commands
docker-up:
	docker-compose up --build

docker-down:
	docker-compose down

docker-rebuild:
	docker-compose down -v
	docker-compose up --build

# Database
db-migrate:
	alembic upgrade head

db-reset:
	alembic downgrade base
	alembic upgrade head

# Clean
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache
	rm -rf .coverage
	rm -rf htmlcov

# Default
help:
	@echo "Available commands:"
	@echo "  make setup         - Setup Python environment"
	@echo "  make run           - Run API locally"
	@echo "  make test          - Run tests"
	@echo "  make eval          - Run evaluations"
	@echo "  make lint          - Format and lint code"
	@echo "  make docker-up     - Start Docker services"
	@echo "  make docker-down   - Stop Docker services"
	@echo "  make clean         - Clean build artifacts"
