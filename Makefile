# One-command developer entrypoints. All services bind to loopback (127.0.0.1).

.PHONY: setup dev backend frontend test lint seed compose-up

PYTHON ?= python3

setup:
	$(PYTHON) -m venv backend/.venv
	backend/.venv/bin/pip install --upgrade pip
	backend/.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm install
	@test -f .env || cp .env.example .env
	@echo "Setup complete. Edit .env (set APP_PASSWORD and SESSION_SECRET)."

# Run backend and frontend concurrently on loopback.
dev:
	@echo "Starting backend (127.0.0.1:9100) and frontend (127.0.0.1:5173)…"
	@( cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 9100 --reload ) & \
	 ( cd frontend && npm run dev ) & \
	 wait

backend:
	cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 9100 --reload

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/pytest -q

lint:
	cd backend && .venv/bin/ruff check app tests scripts
	cd frontend && npm run lint

seed:
	cd backend && .venv/bin/python -m scripts.seed --mock-embeddings

compose-up:
	docker compose up --build
