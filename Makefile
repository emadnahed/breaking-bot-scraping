.PHONY: help setup build up down restart logs clean test

# Colors
GREEN := \033[0;32m
YELLOW := \033[1;33m
NC := \033[0m

help:
	@echo "$(GREEN)Meesho Scraper - Available Commands$(NC)"
	@echo ""
	@echo "$(YELLOW)Setup:$(NC)"
	@echo "  make setup       - Run initial setup"
	@echo "  make build       - Build Docker images"
	@echo ""
	@echo "$(YELLOW)Service Management:$(NC)"
	@echo "  make up          - Start all services"
	@echo "  make down        - Stop all services"
	@echo "  make restart     - Restart all services"
	@echo "  make scale N=5   - Scale workers to N instances"
	@echo ""
	@echo "$(YELLOW)Scraping:$(NC)"
	@echo "  make scrape      - Launch full scraping"
	@echo "  make auth        - Generate auth token"
	@echo "  make test-task   - Submit a test Celery task"
	@echo ""
	@echo "$(YELLOW)Monitoring:$(NC)"
	@echo "  make logs        - View all logs"
	@echo "  make logs-worker - View worker logs only"
	@echo "  make status      - Check service status"
	@echo "  make stats       - Show scraping statistics"
	@echo ""
	@echo "$(YELLOW)Database:$(NC)"
	@echo "  make db-init     - Initialize database"
	@echo "  make db-shell    - Access PostgreSQL shell"
	@echo "  make db-backup   - Backup database"
	@echo ""
	@echo "$(YELLOW)Maintenance:$(NC)"
	@echo "  make clean       - Clean temporary files"
	@echo "  make clean-all   - Clean everything (including data)"
	@echo "  make reset       - Reset everything and start fresh"
	@echo ""
	@echo "$(YELLOW)Docker Swarm:$(NC)"
	@echo "  make swarm-init      - Initialize Docker Swarm"
	@echo "  make swarm-deploy    - Deploy stack to Swarm"
	@echo "  make swarm-scale N=5 - Scale workers in Swarm"
	@echo "  make swarm-down      - Remove stack from Swarm"
	@echo "  make swarm-logs      - View Swarm service logs"

setup:
	@echo "$(GREEN)Running setup...$(NC)"
	@chmod +x setup.sh
	@./setup.sh

build:
	@echo "$(GREEN)Building Docker images...$(NC)"
	@docker-compose build

up:
	@echo "$(GREEN)Starting all services...$(NC)"
	@docker-compose up -d
	@echo "$(GREEN)Services started!$(NC)"
	@echo "Dashboard: http://localhost:5000"
	@echo "Flower: http://localhost:5555"

down:
	@echo "$(YELLOW)Stopping all services...$(NC)"
	@docker-compose down

restart:
	@echo "$(YELLOW)Restarting services...$(NC)"
	@docker-compose restart

scale:
	@echo "$(GREEN)Scaling workers to $(N) instances...$(NC)"
	@docker-compose up -d --scale worker=$(N)

scrape:
	@echo "$(GREEN)Launching full scrape...$(NC)"
	@docker-compose exec worker python -c "from celery_worker import launch_full_scrape; launch_full_scrape()"

auth:
	@echo "$(GREEN)Generating authentication token...$(NC)"
	@docker-compose exec worker python auth_manager.py

test-task:
	@echo "$(GREEN)Submitting test task...$(NC)"
	@docker-compose exec worker python celery_worker.py test

logs:
	@docker-compose logs -f

logs-worker:
	@docker-compose logs -f worker

status:
	@echo "$(GREEN)Service Status:$(NC)"
	@docker-compose ps

stats:
	@echo "$(GREEN)Scraping Statistics:$(NC)"
	@docker-compose exec worker python -c "from database import DatabaseManager; db = DatabaseManager(); print(f'Total Products: {db.get_total_products()}')"

db-init:
	@echo "$(GREEN)Initializing database...$(NC)"
	@docker-compose exec worker python database.py

db-shell:
	@echo "$(GREEN)Accessing PostgreSQL shell...$(NC)"
	@docker-compose exec postgres psql -U meesho_user -d meesho_db

db-backup:
	@echo "$(GREEN)Backing up database...$(NC)"
	@mkdir -p backups
	@docker-compose exec postgres pg_dump -U meesho_user meesho_db > backups/backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)Backup created in backups/$(NC)"

clean:
	@echo "$(YELLOW)Cleaning temporary files...$(NC)"
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete
	@find . -type f -name "*.log" -delete
	@rm -f celerybeat-schedule celerybeat.pid
	@rm -f *.db
	@echo "$(GREEN)Clean complete$(NC)"

clean-all: clean
	@echo "$(YELLOW)Cleaning all data and volumes...$(NC)"
	@docker-compose down -v
	@rm -rf logs/* data/*
	@echo "$(GREEN)Everything cleaned$(NC)"

reset: clean-all
	@echo "$(YELLOW)Resetting everything...$(NC)"
	@docker-compose down -v
	@rm -rf logs/* data/* auth_data.json task_ids.json
	@echo "$(GREEN)Reset complete. Run 'make setup' to start fresh$(NC)"

# Docker Swarm commands
swarm-init:
	@echo "$(GREEN)Initializing Docker Swarm...$(NC)"
	@docker swarm init 2>/dev/null || echo "Swarm already initialized"
	@echo "$(GREEN)Swarm initialized. Use the join token on worker nodes.$(NC)"

swarm-deploy:
	@echo "$(GREEN)Deploying stack to Swarm...$(NC)"
	@docker stack deploy -c docker-compose.swarm.yml meesho
	@echo "$(GREEN)Stack deployed!$(NC)"
	@echo "View services: docker stack services meesho"

swarm-scale:
	@echo "$(GREEN)Scaling worker service to $(N) replicas...$(NC)"
	@docker service scale meesho_worker=$(N)

swarm-down:
	@echo "$(YELLOW)Removing stack from Swarm...$(NC)"
	@docker stack rm meesho

swarm-logs:
	@docker service logs -f meesho_worker

swarm-status:
	@echo "$(GREEN)Swarm Status:$(NC)"
	@docker node ls
	@echo ""
	@echo "$(GREEN)Stack Services:$(NC)"
	@docker stack services meesho
	@echo ""
	@echo "$(GREEN)Worker Tasks:$(NC)"
	@docker service ps meesho_worker

.DEFAULT_GOAL := help
