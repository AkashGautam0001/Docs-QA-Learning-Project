# Makefile — common development commands
.PHONY: help install dev test eval lint docker-up docker-down deploy seed

help:
	@echo "Document Q&A — Available commands:"
	@echo "  make install       Install all dependencies"
	@echo "  make dev           Start backend + frontend locally"
	@echo "  make test          Run all tests"
	@echo "  make eval          Run RAGAS evaluation suite"
	@echo "  make seed          Seed database with sample document"
	@echo "  make docker-up     Start all services with Docker Compose"
	@echo "  make docker-down   Stop all services"
	@echo "  make deploy        Deploy to Railway"
	@echo "  make lint          Run code linting"

install:
	pip install -r backend/requirements.txt
	pip install -r frontend/requirements.txt
	pip install pytest pytest-asyncio httpx rich

dev:
	@echo "Starting backend on :8000 and frontend on :8501..."
	@trap 'kill %1 %2' SIGINT; \
	uvicorn backend.main:app --reload --port 8000 & \
	streamlit run frontend/app.py --server.port 8501 & \
	wait

test:
	pytest tests/unit/ -v
	pytest tests/integration/ -v

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v

eval:
	python -m scripts.run_eval

seed:
	python -m scripts.seed_db

docker-up:
	docker compose up -d
	@echo "API:      http://localhost:8000/docs"
	@echo "Frontend: http://localhost:8501"

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

deploy:
	railway up

lint:
	python -m py_compile backend/main.py
	python -m py_compile backend/core/config.py
	python -m py_compile backend/services/ingestion/chunker.py
	@echo "Syntax check passed"
