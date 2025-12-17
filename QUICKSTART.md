# Meesho Scraper - Quick Start Guide

Get up and running in 5 minutes on **any** platform with Docker.

## Prerequisites

- Docker 20.10+ and Docker Compose 2.0+
- 16GB RAM, 4 CPU cores (minimum)
- 100GB disk space
- Indian residential proxies

## Option 1: Local/Development (Fastest)

```bash
# Clone project
cd meesho-data

# Setup environment
cp .env.example .env

# Add proxies (required)
nano indian_proxies.txt
# Add at least one proxy: username:password@host:port

# Start everything
docker-compose up -d

# View logs
docker-compose logs -f

# Access dashboard
open http://localhost:5000

# Launch scraping
docker-compose exec worker python -c "from celery_worker import launch_full_scrape; launch_full_scrape()"
```

## Option 2: Single Production Server

```bash
# SSH into your server (any cloud provider)
ssh user@your-server-ip

# Install Docker (one-time)
curl -fsSL https://get.docker.com | sh

# Clone/upload project
git clone <repo> meesho-scraper && cd meesho-scraper

# Configure
cp .env.example .env
nano .env  # Update passwords
nano indian_proxies.txt  # Add proxies

# Deploy
docker-compose build
docker-compose up -d

# Scale workers
docker-compose up -d --scale worker=5

# Monitor
curl http://your-server-ip:5000/api/health
```

## Option 3: Multi-Server (Docker Swarm)

```bash
# On manager server
docker swarm init --advertise-addr <MANAGER_IP>

# On worker servers (use token from above)
docker swarm join --token SWMTKN-xxx <MANAGER_IP>:2377

# Back on manager
cd meesho-scraper
docker-compose build

# Deploy stack
docker stack deploy -c docker-compose.swarm.yml meesho

# Scale to 20 workers across all nodes
docker service scale meesho_worker=20

# Monitor
docker service ls
docker service logs -f meesho_worker
```

## Common Commands

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# Scale workers to 10
docker-compose up -d --scale worker=10

# Restart workers
docker-compose restart worker

# Check status
docker-compose ps

# View stats
docker stats

# Backup database
make db-backup

# Health check
curl http://localhost:5000/api/health
```

## Environment Variables (Minimum Required)

```bash
# .env file
POSTGRES_PASSWORD=your_secure_password_here
CELERY_WORKER_CONCURRENCY=10
```

## Scaling Guide

| Setup | Workers | Expected Products/Day | Server Cost/Month |
|-------|---------|----------------------|-------------------|
| Small | 3 | ~100K | $30-50 |
| Medium | 10 | ~500K | $100-150 |
| Large | 20+ | 1M+ | $200-400 |

**Note**: Add $500-1000/month for proxies

## Troubleshooting

**Services won't start:**
```bash
docker-compose down
docker-compose up -d
docker-compose logs
```

**Out of memory:**
```bash
# Reduce worker concurrency in .env
CELERY_WORKER_CONCURRENCY=5
docker-compose restart worker
```

**Can't connect to database:**
```bash
# Check if postgres is running
docker-compose ps postgres
# View postgres logs
docker-compose logs postgres
```

**No proxies:**
```bash
# Verify proxies file
cat indian_proxies.txt
# Should have at least: username:password@host:port
```

## Next Steps

1. **Configure Proxies**: Add Indian residential proxies to `indian_proxies.txt`
2. **Update Categories**: Edit `categories.json` with actual Meesho category IDs
3. **Monitor Progress**: Access dashboard at `http://your-server:5000`
4. **Scale Up**: Add more workers with `docker-compose up -d --scale worker=N`
5. **Backup**: Setup automated backups with `make db-backup`

## Documentation

- **Full Setup Guide**: [README.md](README.md)
- **Deployment Guide**: [GENERIC-DEPLOYMENT.md](GENERIC-DEPLOYMENT.md)
- **Cloud Specific**: [DEPLOYMENT.md](DEPLOYMENT.md)

## Support

Check logs first:
```bash
docker-compose logs -f
```

Then review:
- `README.md` for detailed documentation
- `GENERIC-DEPLOYMENT.md` for deployment options
- Issues in individual service logs
