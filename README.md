# Meesho Large-Scale Scraping Pipeline

A production-grade, distributed web scraping system for extracting product data from Meesho using authenticated API emulation, stealth browser automation, and distributed task processing.

**🚀 Vendor Independent**: Deploy on **ANY** platform - AWS, GCP, Azure, DigitalOcean, Hetzner, or even your laptop. No cloud lock-in.

## Features

- **Distributed Processing**: Celery + Redis for horizontal scaling
- **Anti-Bot Resilience**: Playwright stealth browser, proxy rotation, human-like delays
- **High Throughput**: Process 650+ categories, 5M+ products
- **Fault Tolerance**: Automatic retries, task recovery, error handling
- **Real-time Monitoring**: Flask dashboard with live statistics
- **Production Ready**: Docker containerization, PostgreSQL database
- **Deterministic Scraping**: Price-based sorting ensures 100% coverage

## Architecture

```
┌──────────────────┐      ┌──────────────────┐      ┌──────────────┐
│  AUTH LAYER      │─────>│ TASK SCHEDULER   │─────>│   WORKERS    │
│ (Playwright)     │      │ (Celery+Redis)  │      │ (Scalable)   │
└──────────────────┘      └──────────────────┘      └──────────────┘
         │                         │                         │
    Bearer Token             650+ categories           API emulation
    + Cookies               queued as tasks          (price_asc)
         │                         │                         │
         └──────────────┬──────────┴──────────┬─────────────┘
                        ▼                     ▼
               Distributed Queue         Raw JSON Data
                        │                     │
                        └──────────────┬──────┘
                                       ▼
                            PostgreSQL Database
                                       │
                                       ▼
                            Monitoring Dashboard
```

## Quick Start

### TL;DR
```bash
cp .env.example .env
nano indian_proxies.txt  # Add proxies
docker-compose up -d
# Access http://localhost:5000
```

See [QUICKSTART.md](QUICKSTART.md) for detailed quick start.

## Deployment Options

### 1. Local Development
```bash
docker-compose up -d
```

### 2. Single Server (Any Cloud)
```bash
# Works on AWS, GCP, Azure, DigitalOcean, etc.
docker-compose up -d --scale worker=5
```

### 3. Multi-Server (Docker Swarm)
```bash
docker swarm init
docker stack deploy -c docker-compose.swarm.yml meesho
```

### 4. External Databases
```bash
# Use managed PostgreSQL/Redis
# Just update DATABASE_URL and REDIS_URL in .env
```

See [GENERIC-DEPLOYMENT.md](GENERIC-DEPLOYMENT.md) for platform-agnostic deployment.

## Full Setup with Docker (Recommended)

### 1. Prerequisites

- Docker Desktop or Docker Engine 20.10+
- Docker Compose 2.0+
- 8GB+ RAM recommended
- Indian residential proxies (required)

### 2. Setup

```bash
# Clone or navigate to project directory
cd meesho-data

# Copy environment template
cp .env.example .env

# Edit .env with your configuration
nano .env

# Add your Indian proxies to the file
nano indian_proxies.txt

# Update category IDs if needed
nano categories.json
```

### 3. Launch

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Check service status
docker-compose ps
```

### 4. Access

- **Monitoring Dashboard**: http://localhost:5000
- **Flower (Celery Monitor)**: http://localhost:5555
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379

### 5. Start Scraping

```bash
# Method 1: Using Python (inside container)
docker-compose exec worker python -c "from celery_worker import launch_full_scrape; launch_full_scrape()"

# Method 2: Using celery command
docker-compose exec worker python celery_worker.py scrape
```

## Manual Installation (Without Docker)

### 1. Install Dependencies

```bash
# Python 3.10+
pip install -r requirements.txt

# Playwright browsers
playwright install chromium

# Redis (macOS)
brew install redis
brew services start redis

# PostgreSQL (macOS)
brew install postgresql
brew services start postgresql
```

### 2. Configure Database

```bash
# Create database
createdb meesho_db

# Update DATABASE_URL in .env
DATABASE_URL=postgresql://user:pass@localhost:5432/meesho_db
```

### 3. Initialize

```bash
# Create database tables
python database.py

# Generate auth token
python auth_manager.py

# Test scraper
python meesho_scraper.py
```

### 4. Start Services

```bash
# Terminal 1: Start Celery worker
celery -A celery_worker worker --loglevel=info --concurrency=10

# Terminal 2: Start monitoring dashboard
python monitor.py

# Terminal 3: Launch scraping
python -c "from celery_worker import launch_full_scrape; launch_full_scrape()"
```

## Configuration

### Environment Variables (.env)

| Variable | Description | Default |
|----------|-------------|---------|
| `ENVIRONMENT` | Environment mode | `production` |
| `DATABASE_URL` | PostgreSQL connection string | See .env.example |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `PROXY_FILE` | Path to proxy list | `indian_proxies.txt` |
| `CATEGORY_FILE` | Path to categories JSON | `categories.json` |
| `CELERY_WORKER_CONCURRENCY` | Worker concurrency | `10` |
| `REQUEST_DELAY_MIN` | Min delay between requests (sec) | `2` |
| `REQUEST_DELAY_MAX` | Max delay between requests (sec) | `5` |

### Proxy Configuration

Edit `indian_proxies.txt`:

```
# Format: username:password@host:port
proxy_user:proxy_pass@in-proxy1.provider.com:8000
proxy_user:proxy_pass@in-proxy2.provider.com:8000
```

**Required**: Indian residential proxies
**Recommended Providers**: BrightData, Oxylabs, Smartproxy

### Category Configuration

Edit `categories.json`:

```json
[
  {
    "id": "3s0",
    "name": "Sarees",
    "priority": 1,
    "enabled": true
  }
]
```

## Scaling

### Horizontal Scaling (Docker)

```bash
# Scale workers to 5 instances
docker-compose up -d --scale worker=5

# Scale workers to 10 instances
docker-compose up -d --scale worker=10
```

### Performance Tuning

```yaml
# docker-compose.yml
worker:
  deploy:
    replicas: 5
    resources:
      limits:
        cpus: '2'
        memory: 4G
```

## Monitoring

### Dashboard (http://localhost:5000)

- Total products scraped
- Active/completed/failed tasks
- Category-wise progress
- Real-time task monitoring

### Flower (http://localhost:5555)

- Worker status and health
- Task details and history
- Performance metrics

### Database Queries

```python
from database import DatabaseManager

db = DatabaseManager()

# Total products
print(db.get_total_products())

# Category stats
stats = db.get_all_category_stats()

# Search products
products = db.search_products('saree')

# Export to CSV
db.export_to_csv('products.csv')
```

## Production Deployment

### Cloud Platforms

#### AWS
```bash
# Use ECS/Fargate for containers
# RDS for PostgreSQL
# ElastiCache for Redis
```

#### Google Cloud
```bash
# Use Cloud Run for containers
# Cloud SQL for PostgreSQL
# Memorystore for Redis
```

#### DigitalOcean
```bash
# Use App Platform or Kubernetes
# Managed PostgreSQL
# Managed Redis
```

### Environment Setup

1. **Database**: Use managed PostgreSQL (RDS, Cloud SQL, etc.)
2. **Cache**: Use managed Redis (ElastiCache, Memorystore, etc.)
3. **Storage**: Mount persistent volumes for logs
4. **Secrets**: Use secret management (AWS Secrets Manager, etc.)
5. **Monitoring**: Use cloud monitoring (CloudWatch, Stackdriver, etc.)

### Security Best Practices

- Change default passwords in `.env`
- Use secrets management for sensitive data
- Enable SSL/TLS for database connections
- Use VPC/private networks
- Implement rate limiting
- Regular security updates

## Troubleshooting

### Common Issues

**1. Authentication fails**
```bash
# Regenerate token
docker-compose exec worker python auth_manager.py
```

**2. No proxies available**
```bash
# Check proxy file
cat indian_proxies.txt

# Test proxy connection
curl --proxy http://user:pass@proxy:port https://www.meesho.com
```

**3. Database connection error**
```bash
# Check database status
docker-compose ps postgres

# View database logs
docker-compose logs postgres
```

**4. Workers not picking tasks**
```bash
# Restart workers
docker-compose restart worker

# Check Celery connection
docker-compose exec worker celery -A celery_worker inspect active
```

### Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f worker

# Application logs
tail -f logs/meesho_scraper.log
```

## Data Schema

### Product Fields (23+)

- `product_id` - Unique product identifier
- `product_name` - Product name
- `product_url` - Full product URL
- `category_l1` / `category_l2` - Category hierarchy
- `brand_name` - Brand name
- `current_price` / `mrp` - Pricing
- `discount_percentage` - Discount %
- `rating` / `review_count` - Reviews
- `seller_name` / `seller_id` - Seller info
- `images` - Product images (JSON)
- `variants` - Size/color variants (JSON)
- `in_stock` - Stock status
- `free_delivery` - Delivery info
- `scraped_at` - Timestamp

## Performance Metrics

| Metric | Expected Value |
|--------|----------------|
| Products scraped | 5M+ |
| Categories | 650+ |
| Success rate | 95%+ |
| Data freshness | Real-time |
| Cost (monthly) | $1000-2000 |
| Timeline | 4-6 weeks |

## API Endpoints

### Monitoring API

- `GET /` - Dashboard UI
- `GET /api/stats` - Overall statistics
- `GET /api/categories` - Category progress
- `GET /api/tasks` - Active tasks
- `GET /api/workers` - Worker information
- `GET /api/health` - Health check

## License

This project is for educational and research purposes only.

## Support

For issues and questions:
- Check troubleshooting section
- Review logs
- Verify configuration
- Test individual components

## Credits

Built with:
- Python 3.10+
- Playwright
- Celery
- Redis
- PostgreSQL
- Flask
- Docker
