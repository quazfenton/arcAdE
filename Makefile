# arcAdE Makefile
# Build automation for development and production

.PHONY: help build test lint clean docker-build docker-run dev prod backup restore

# ==============================================================================
# Variables
# ==============================================================================
PYTHON := python3
PIP := pip3
DOCKER := docker
DOCKER_COMPOSE := docker-compose
PROJECT_NAME := arcade
BACKEND_DIR := backend

# ==============================================================================
# Help
# ==============================================================================
help: ## Show this help message
	@echo "Usage: make [target]"
	@echo ""
	@echo "Development targets:"
	@echo "  help              Show this help message"
	@echo "  dev               Start development environment"
	@echo "  prod              Start production environment"
	@echo "  stop              Stop all services"
	@echo "  clean             Clean all generated files"
	@echo ""
	@echo "Build targets:"
	@echo "  build             Build all Docker images"
	@echo "  docker-build      Alias for build"
	@echo "  install           Install Python dependencies"
	@echo ""
	@echo "Test targets:"
	@echo "  test              Run all tests"
	@echo "  test-cov          Run tests with coverage"
	@echo "  test-watch        Run tests in watch mode"
	@echo ""
	@echo "Code quality targets:"
	@echo "  lint              Run all linters"
	@echo "  flake8            Run flake8 linter"
	@echo "  black             Run black formatter"
	@echo "  mypy              Run type checker"
	@echo "  bandit            Run security scanner"
	@echo ""
	@echo "Docker targets:"
	@echo "  docker-up         Start Docker services"
	@echo "  docker-down       Stop Docker services"
	@echo "  docker-logs       Show Docker logs"
	@echo "  docker-ps         Show running containers"
	@echo "  docker-clean      Clean Docker resources"
	@echo ""
	@echo "Backup targets:"
	@echo "  backup            Create backup"
	@echo "  restore           Restore from backup"
	@echo ""
	@echo "Database targets:"
	@echo "  db-migrate        Run database migrations"
	@echo "  db-reset          Reset database"

# ==============================================================================
# Development
# ==============================================================================
dev: ## Start development environment
	@echo "Starting development environment..."
	DEBUG=true $(DOCKER_COMPOSE) -p $(PROJECT_NAME) up -d
	@echo "Development environment started!"
	@echo "  Frontend: http://localhost:3000"
	@echo "  Backend:  http://localhost:8000"
	@echo "  API Docs: http://localhost:8000/docs"

prod: ## Start production environment
	@echo "Starting production environment..."
	$(DOCKER_COMPOSE) -f docker-compose.prod.yml -p $(PROJECT_NAME) up -d
	@echo "Production environment started!"

stop: ## Stop all services
	@echo "Stopping all services..."
	$(DOCKER_COMPOSE) -p $(PROJECT_NAME) down
	@echo "Services stopped!"

# ==============================================================================
# Build
# ==============================================================================
build: ## Build all Docker images
	@echo "Building Docker images..."
	$(DOCKER_COMPOSE) -p $(PROJECT_NAME) build
	@echo "Build complete!"

docker-build: build ## Alias for build

install: ## Install Python dependencies
	@echo "Installing Python dependencies..."
	cd $(BACKEND_DIR) && $(PIP) install -r requirements.txt
	@echo "Dependencies installed!"

install-dev: ## Install development dependencies
	@echo "Installing development dependencies..."
	cd $(BACKEND_DIR) && $(PIP) install -r requirements-dev.txt
	@echo "Development dependencies installed!"

# ==============================================================================
# Tests
# ==============================================================================
test: ## Run all tests
	@echo "Running tests..."
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest
	@echo "Tests complete!"

test-cov: ## Run tests with coverage
	@echo "Running tests with coverage..."
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest --cov=. --cov-report=html --cov-report=term-missing
	@echo "Coverage report generated in $(BACKEND_DIR)/htmlcov/"

test-watch: ## Run tests in watch mode
	@echo "Running tests in watch mode..."
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest -w

# ==============================================================================
# Code Quality
# ==============================================================================
lint: flake8 black mypy bandit ## Run all linters

flake8: ## Run flake8 linter
	@echo "Running flake8..."
	cd $(BACKEND_DIR) && $(PYTHON) -m flake8 .

black: ## Run black formatter (check only)
	@echo "Running black..."
	cd $(BACKEND_DIR) && $(PYTHON) -m black --check .

black-fix: ## Run black formatter (fix files)
	@echo "Running black (fix mode)..."
	cd $(BACKEND_DIR) && $(PYTHON) -m black .

mypy: ## Run type checker
	@echo "Running mypy..."
	cd $(BACKEND_DIR) && $(PYTHON) -m mypy .

bandit: ## Run security scanner
	@echo "Running bandit security scan..."
	cd $(BACKEND_DIR) && $(PYTHON) -m bandit -r . -f json -o bandit-report.json
	@echo "Bandit report: $(BACKEND_DIR)/bandit-report.json"

# ==============================================================================
# Docker
# ==============================================================================
docker-up: ## Start Docker services
	$(DOCKER_COMPOSE) -p $(PROJECT_NAME) up -d

docker-down: ## Stop Docker services
	$(DOCKER_COMPOSE) -p $(PROJECT_NAME) down

docker-logs: ## Show Docker logs
	$(DOCKER_COMPOSE) -p $(PROJECT_NAME) logs -f

docker-ps: ## Show running containers
	$(DOCKER) ps --filter "name=arcade"

docker-clean: ## Clean Docker resources
	@echo "Cleaning Docker resources..."
	$(DOCKER) system prune -f
	$(DOCKER) volume prune -f
	@echo "Docker clean complete!"

# ==============================================================================
# Backup
# ==============================================================================
backup: ## Create backup
	@echo "Creating backup..."
	./scripts/backup.sh

restore: ## Restore from backup
	@echo "Restoring from backup..."
	./scripts/restore.sh

# ==============================================================================
# Database
# ==============================================================================
db-migrate: ## Run database migrations
	@echo "Running database migrations..."
	cd $(BACKEND_DIR) && $(PYTHON) -m alembic upgrade head

db-reset: ## Reset database (WARNING: deletes all data)
	@echo "WARNING: This will delete all data!"
	@echo "Are you sure? (yes/no)"
	read confirm && [ "$$confirm" = "yes" ]
	cd $(BACKEND_DIR) && $(PYTHON) -m alembic downgrade base
	cd $(BACKEND_DIR) && $(PYTHON) -m alembic upgrade head
	@echo "Database reset complete!"

# ==============================================================================
# Clean
# ==============================================================================
clean: ## Clean all generated files
	@echo "Cleaning generated files..."
	rm -rf $(BACKEND_DIR)/__pycache__
	rm -rf $(BACKEND_DIR)/**/*.pyc
	rm -rf $(BACKEND_DIR)/.pytest_cache
	rm -rf $(BACKEND_DIR)/htmlcov
	rm -rf $(BACKEND_DIR)/.coverage
	rm -rf $(BACKEND_DIR)/bandit-report.json
	rm -rf $(BACKEND_DIR)/.mypy_cache
	rm -rf .pytest_cache
	rm -rf vm_images/*.img
	rm -rf backups/*
	@echo "Clean complete!"

# ==============================================================================
# Health Check
# ==============================================================================
health: ## Check health of all services
	@echo "Checking service health..."
	@echo -n "Backend: "
	@curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health || echo "DOWN"
	@echo ""
	@echo -n "Frontend: "
	@curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/ || echo "DOWN"
	@echo ""

# ==============================================================================
# Setup
# ==============================================================================
setup: install-dev ## Full setup for development
	@echo "Setting up development environment..."
	@echo "Creating directories..."
	mkdir -p vm_images
	mkdir -p backups
	mkdir -p logs
	@echo "Setup complete!"
	@echo ""
	@echo "Next steps:"
	@echo "  1. Copy backend/.env.example to backend/.env"
	@echo "  2. Update backend/.env with your settings"
	@echo "  3. Run 'make dev' to start the environment"
