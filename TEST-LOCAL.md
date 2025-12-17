# Local Testing Guide

This guide walks you through testing the Meesho scraper locally on your machine.

## Prerequisites

✅ Docker Desktop installed and running
✅ At least 8GB RAM available
✅ 10GB free disk space

## Step 1: Environment Setup (DONE!)

The `.env` file has been created with local development defaults:

```bash
# Database: PostgreSQL in Docker container
POSTGRES_USER=meesho_user
POSTGRES_PASSWORD=local_dev_password_123
POSTGRES_DB=meesho_db

# Redis: Redis in Docker container
REDIS_PORT=6379
REDIS_MAXMEMORY=2gb

# Workers: 5 concurrent workers (good for local testing)
CELERY_WORKER_CONCURRENCY=5

# Testing: Only scrape 2 pages per category (for quick tests)
MAX_PAGES_PER_CATEGORY=2
```

## Step 2: Add Proxies (REQUIRED)

You need at least one proxy for testing. Edit `indian_proxies.txt`:

### Option A: If you have proxies
```bash
# Add your proxies (one per line):
username:password@proxy-host.com:8000
username:password@proxy-host2.com:8000
```

### Option B: Testing without proxies (limited functionality)
```bash
# Leave file empty or add:
# No proxies configured - scraping will be limited
```

**Note**: Without proxies, authentication and scraping may fail due to rate limiting.

## Step 3: Start Services

```bash
# Create necessary directories
mkdir -p logs data backups

# Build and start all services
docker-compose build
docker-compose up -d

# Check status
docker-compose ps
```

You should see:
```
meesho-postgres   Running
meesho-redis      Running
meesho-monitor    Running
meesho-worker     Running (multiple instances)
meesho-beat       Running
meesho-flower     Running
```

## Step 4: View Logs

```bash
# Watch all logs
docker-compose logs -f

# Or specific services
docker-compose logs -f monitor
docker-compose logs -f worker
docker-compose logs -f postgres
```

## Step 5: Access Dashboards

Open in your browser:

- **Main Dashboard**: http://localhost:5000
- **Flower (Celery)**: http://localhost:5555
  - Username: `admin`
  - Password: `admin123`

## Step 6: Test Database Connection

```bash
# Test PostgreSQL connection
docker-compose exec postgres psql -U meesho_user -d meesho_db -c "\dt"

# Should show empty tables (first run) or existing tables
```

## Step 7: Test Authentication (Optional)

Generate an authentication token:

```bash
# This will open Playwright browser and capture auth token
docker-compose exec worker python auth_manager.py

# Check if token was saved
ls -lh auth_data.json
```

**Note**: This may take 1-2 minutes and requires proxies.

## Step 8: Test with a Simple Task

Test that Celery workers are functioning:

```bash
# Submit a test task
docker-compose exec worker python celery_worker.py test

# Check Flower dashboard to see the task
open http://localhost:5555
```

## Step 9: Initialize Database

```bash
# Create database tables
docker-compose exec worker python database.py

# Verify tables were created
docker-compose exec postgres psql -U meesho_user -d meesho_db -c "\dt"
```

You should see:
```
meesho_products
category_stats
```

## Step 10: Test Scraping (Small Test)

Let's test with a single category:

```bash
# Test scraping one category (Sarees - ID: 3s0)
docker-compose exec worker python -c "
from celery_worker import scrape_category_task
result = scrape_category_task.delay('3s0', 'Sarees', max_pages=1)
print(f'Task submitted: {result.id}')
"

# Watch the logs
docker-compose logs -f worker

# Check dashboard
open http://localhost:5000
```

## Step 11: Check Results

```bash
# Check database for scraped products
docker-compose exec worker python -c "
from database import DatabaseManager
db = DatabaseManager()
print(f'Total products: {db.get_total_products()}')
"

# Or check in database directly
docker-compose exec postgres psql -U meesho_user -d meesho_db -c "SELECT COUNT(*) FROM meesho_products;"
```

## Troubleshooting

### Issue: Services won't start

```bash
# Check if ports are already in use
lsof -i :5000  # Monitor dashboard
lsof -i :5432  # PostgreSQL
lsof -i :6379  # Redis
lsof -i :5555  # Flower

# Stop conflicting services or change ports in .env
```

### Issue: Out of memory

```bash
# Reduce worker concurrency
# Edit .env:
CELERY_WORKER_CONCURRENCY=2

# Restart workers
docker-compose restart worker
```

### Issue: Can't connect to database

```bash
# Check if PostgreSQL is running
docker-compose ps postgres

# Check logs
docker-compose logs postgres

# Restart PostgreSQL
docker-compose restart postgres
```

### Issue: Workers not processing tasks

```bash
# Check worker logs
docker-compose logs -f worker

# Check Redis connection
docker-compose exec redis redis-cli ping
# Should return: PONG

# Restart workers
docker-compose restart worker
```

### Issue: Authentication fails

This is expected without proper Indian residential proxies. Options:

1. Add real proxies to `indian_proxies.txt`
2. Skip auth for now and test other components
3. Use a pre-generated `auth_data.json` file

## Quick Test Commands

```bash
# Start everything
make up

# View logs
make logs

# Check status
make status

# Stop everything
make down

# Clean and restart
make reset
make up
```

## Health Check

```bash
# Check system health
curl http://localhost:5000/api/health

# Should return:
{
  "status": "healthy",
  "database": "healthy",
  "celery": "healthy",
  "timestamp": "..."
}
```

## Scaling Locally

```bash
# Scale workers to 3
docker-compose up -d --scale worker=3

# Scale workers to 10 (if you have RAM)
docker-compose up -d --scale worker=10

# Check worker count
docker-compose ps worker
```

## Stopping & Cleanup

```bash
# Stop all services (keeps data)
docker-compose down

# Stop and remove all data
docker-compose down -v

# Clean everything
make clean-all
```

## Expected Performance (Local)

With the local setup (2 pages per category for testing):

- **Workers**: 5
- **Products per test**: ~100-200
- **Time**: 2-5 minutes per category
- **RAM usage**: ~4-6GB
- **CPU usage**: Moderate

## Next Steps

Once local testing works:

1. ✅ Verified services start correctly
2. ✅ Database connection works
3. ✅ Workers are processing tasks
4. ✅ Dashboard is accessible

Then you can:

1. **Add real proxies** for full functionality
2. **Increase pages**: Change `MAX_PAGES_PER_CATEGORY=0` for unlimited
3. **Scale workers**: Increase `CELERY_WORKER_CONCURRENCY`
4. **Deploy to server**: Follow GENERIC-DEPLOYMENT.md

## Monitoring During Testing

Keep these open:

1. **Terminal**: `docker-compose logs -f`
2. **Browser Tab 1**: http://localhost:5000 (Dashboard)
3. **Browser Tab 2**: http://localhost:5555 (Flower)

You'll see real-time progress of scraping tasks!

## Test Checklist

- [ ] Docker Desktop is running
- [ ] `.env` file exists and configured
- [ ] Proxies added to `indian_proxies.txt` (or acknowledged limitation)
- [ ] `docker-compose up -d` runs without errors
- [ ] All 6 services are running (`docker-compose ps`)
- [ ] Dashboard accessible at http://localhost:5000
- [ ] Flower accessible at http://localhost:5555
- [ ] Database tables created
- [ ] Test task submitted successfully
- [ ] Workers processing tasks (check logs)
- [ ] Data appearing in database

## Success!

If you see products in the dashboard and database, everything is working! 🎉

You're now ready to:
- Configure real proxies
- Scrape more categories
- Deploy to production
