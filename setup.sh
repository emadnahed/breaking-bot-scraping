#!/bin/bash

# Meesho Scraper Setup Script
# Automated setup for development and production environments

set -e  # Exit on error

echo "=========================================="
echo "Meesho Scraper - Setup Script"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_info() {
    echo -e "ℹ $1"
}

# Check if running on supported OS
print_info "Checking operating system..."
OS="$(uname -s)"
case "${OS}" in
    Linux*)     MACHINE=Linux;;
    Darwin*)    MACHINE=Mac;;
    *)          MACHINE="UNKNOWN";;
esac

if [ "$MACHINE" = "UNKNOWN" ]; then
    print_error "Unsupported operating system: ${OS}"
    exit 1
fi
print_success "Operating system: ${MACHINE}"

# Check Docker installation
print_info "Checking Docker installation..."
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version)
    print_success "Docker found: ${DOCKER_VERSION}"
else
    print_error "Docker not found. Please install Docker Desktop."
    echo "Download from: https://www.docker.com/products/docker-desktop"
    exit 1
fi

# Check Docker Compose installation
print_info "Checking Docker Compose installation..."
if command -v docker-compose &> /dev/null; then
    COMPOSE_VERSION=$(docker-compose --version)
    print_success "Docker Compose found: ${COMPOSE_VERSION}"
else
    print_error "Docker Compose not found. Please install Docker Compose."
    exit 1
fi

# Check if .env exists
print_info "Checking environment configuration..."
if [ ! -f .env ]; then
    print_warning ".env file not found. Creating from template..."
    cp .env.example .env
    print_success ".env file created from template"
    print_warning "Please edit .env file with your configuration before proceeding!"

    read -p "Would you like to edit .env now? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        ${EDITOR:-nano} .env
    else
        print_warning "Remember to edit .env before running the scraper!"
    fi
else
    print_success ".env file found"
fi

# Check proxy file
print_info "Checking proxy configuration..."
if [ ! -f indian_proxies.txt ]; then
    print_warning "Proxy file not found. A template has been created."
    print_warning "Please add your Indian residential proxies to indian_proxies.txt"
else
    # Count non-empty, non-comment lines
    PROXY_COUNT=$(grep -v '^#' indian_proxies.txt | grep -v '^$' | wc -l | tr -d ' ')
    if [ "$PROXY_COUNT" -eq 0 ]; then
        print_warning "No proxies configured in indian_proxies.txt"
        print_warning "Add proxies for optimal performance"
    else
        print_success "Found ${PROXY_COUNT} proxies configured"
    fi
fi

# Check categories file
print_info "Checking category configuration..."
if [ ! -f categories.json ]; then
    print_error "categories.json not found!"
    exit 1
else
    print_success "categories.json found"
fi

# Create necessary directories
print_info "Creating necessary directories..."
mkdir -p logs data
print_success "Directories created"

# Build Docker images
print_info "Building Docker images..."
docker-compose build
print_success "Docker images built successfully"

# Initialize database
print_info "Starting database services..."
docker-compose up -d postgres redis
print_success "Database services started"

# Wait for database to be ready
print_info "Waiting for PostgreSQL to be ready..."
sleep 5

# Create database tables
print_info "Creating database tables..."
docker-compose run --rm worker python database.py
print_success "Database tables created"

# Generate authentication token
print_info "Generating authentication token..."
print_warning "This may take 1-2 minutes..."
docker-compose run --rm worker python -c "
import asyncio
from auth_manager import AuthManager

async def setup():
    auth = AuthManager()
    auth_data = await auth.generate_token()
    if auth_data:
        auth.save_auth_data()
        print('✓ Authentication token generated and saved')
        return True
    return False

if not asyncio.run(setup()):
    print('✗ Failed to generate authentication token')
    exit(1)
" || print_warning "Failed to generate auth token. You can do this later."

# Setup complete
echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
print_success "All services are configured and ready"
echo ""
echo "Next steps:"
echo ""
echo "1. Edit configuration (if not done):"
echo "   - .env file with database credentials"
echo "   - indian_proxies.txt with your proxies"
echo "   - categories.json with target categories"
echo ""
echo "2. Start all services:"
echo "   ${GREEN}docker-compose up -d${NC}"
echo ""
echo "3. Launch scraping:"
echo "   ${GREEN}docker-compose exec worker python -c 'from celery_worker import launch_full_scrape; launch_full_scrape()'${NC}"
echo ""
echo "4. Access monitoring:"
echo "   - Dashboard: ${GREEN}http://localhost:5000${NC}"
echo "   - Flower: ${GREEN}http://localhost:5555${NC}"
echo ""
echo "5. View logs:"
echo "   ${GREEN}docker-compose logs -f${NC}"
echo ""
echo "For more information, see README.md"
echo ""
