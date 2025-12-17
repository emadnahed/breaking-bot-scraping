# Generic Deployment Guide - Vendor Independent

Deploy Meesho scraper on **ANY** platform with Docker support - no vendor lock-in.

## Table of Contents

1. [Single Server Deployment](#single-server-deployment)
2. [Multi-Server with Docker Swarm](#multi-server-with-docker-swarm)
3. [Using External Databases](#using-external-databases)
4. [Cloud Provider Agnostic Setup](#cloud-provider-agnostic-setup)
5. [Scaling Strategies](#scaling-strategies)
6. [Backup & Migration](#backup--migration)

---

## Single Server Deployment

Deploy everything on one server (VM, bare metal, or cloud instance).

### Requirements

- **OS**: Ubuntu 20.04+, Debian 11+, CentOS 8+, or any Linux with Docker
- **RAM**: 16GB minimum, 32GB recommended
- **CPU**: 4 cores minimum, 8 cores recommended
- **Disk**: 100GB minimum (SSD recommended)
- **Docker**: 20.10+
- **Docker Compose**: 2.0+

### Step 1: Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Logout and login for group changes to take effect
exit
```

### Step 2: Deploy Application

```bash
# Clone or upload project
git clone <your-repo> meesho-scraper
# OR
scp -r meesho-data/* user@server:/home/user/meesho-scraper/

cd meesho-scraper

# Configure environment
cp .env.example .env
nano .env  # Edit configuration

# Add proxies
nano indian_proxies.txt

# Build and start
docker-compose build
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f
```

### Step 3: Verify Deployment

```bash
# Check health
curl http://localhost:5000/api/health

# Access dashboard
open http://YOUR_SERVER_IP:5000

# Check Flower
open http://YOUR_SERVER_IP:5555
```

### Step 4: Scale Workers

```bash
# Scale to 5 workers
docker-compose up -d --scale worker=5

# Scale to 10 workers
docker-compose up -d --scale worker=10
```

---

## Multi-Server with Docker Swarm

Scale across multiple servers without Kubernetes complexity.

### Architecture

```
Manager Node (1)           Worker Nodes (2+)
├─ Postgres               ├─ Worker containers
├─ Redis                  ├─ Worker containers
├─ Monitor                └─ Worker containers
└─ Swarm orchestration
```

### Step 1: Initialize Swarm

On **Manager Node**:

```bash
# Initialize swarm
docker swarm init --advertise-addr <MANAGER_IP>

# This outputs a join command like:
# docker swarm join --token SWMTKN-xxx <MANAGER_IP>:2377
```

On **Worker Nodes**:

```bash
# Join the swarm (use command from manager output)
docker swarm join --token SWMTKN-xxx <MANAGER_IP>:2377
```

### Step 2: Prepare Configuration

On **Manager Node**:

```bash
cd meesho-scraper

# Create .env file
cp .env.example .env
nano .env

# Build image (on manager or push to registry)
docker-compose build
docker tag meesho-scraper:latest localhost:5000/meesho-scraper:latest

# Optional: Run local registry for image distribution
docker service create --name registry --publish 5000:5000 registry:2
docker push localhost:5000/meesho-scraper:latest
```

### Step 3: Deploy Stack

```bash
# Deploy with swarm config
docker stack deploy -c docker-compose.swarm.yml meesho

# Check services
docker stack services meesho

# Check which nodes are running what
docker service ps meesho_worker
```

### Step 4: Scale Services

```bash
# Scale workers to 20 instances across all nodes
docker service scale meesho_worker=20

# Update configuration
docker service update --env-add NEW_VAR=value meesho_worker

# Rolling update
docker service update --image meesho-scraper:latest meesho_worker
```

### Step 5: Monitor Swarm

```bash
# View nodes
docker node ls

# View services
docker stack services meesho

# View logs
docker service logs -f meesho_worker

# Check resource usage
docker stats
```

---

## Using External Databases

Use managed database services (RDS, Cloud SQL, etc.) or separate database servers.

### Option 1: Managed Database Service

**Example with any managed PostgreSQL:**

```bash
# In .env file
DATABASE_URL=postgresql://username:password@your-db.provider.com:5432/meesho_db
REDIS_URL=redis://your-redis.provider.com:6379/0

# Remove postgres and redis from docker-compose.yml or set scale to 0
docker-compose up -d --scale postgres=0 --scale redis=0
```

### Option 2: Separate Database Server

**Setup Database Server:**

```bash
# On database server
docker run -d \
  --name postgres \
  -p 5432:5432 \
  -e POSTGRES_USER=meesho_user \
  -e POSTGRES_PASSWORD=secure_password \
  -e POSTGRES_DB=meesho_db \
  -v /data/postgres:/var/lib/postgresql/data \
  postgres:15-alpine

# Allow remote connections
# Edit postgresql.conf: listen_addresses = '*'
# Edit pg_hba.conf: host all all 0.0.0.0/0 md5
```

**On Application Server:**

```bash
# In .env
DATABASE_URL=postgresql://meesho_user:secure_password@DB_SERVER_IP:5432/meesho_db

# Deploy without local database
docker-compose up -d --scale postgres=0
```

---

## Cloud Provider Agnostic Setup

Works on **ANY** cloud provider with VMs.

### Step 1: Provision VM(s)

**Specifications (per VM):**
- **Small Setup**: 1 VM with 16GB RAM, 4 CPUs
- **Medium Setup**: 3 VMs (1 for DB, 2 for workers) with 8GB RAM, 2 CPUs each
- **Large Setup**: 5+ VMs in swarm mode

**Cloud Providers:**
- AWS: EC2 instances
- GCP: Compute Engine
- Azure: Virtual Machines
- DigitalOcean: Droplets
- Linode: Instances
- Vultr: Cloud Compute
- Hetzner: Cloud Servers
- OVH: Public Cloud

### Step 2: Network Configuration

**Firewall Rules (Security Groups):**

```
Inbound:
- 22 (SSH) - Your IP only
- 5000 (Monitor) - Your IP or 0.0.0.0/0
- 5555 (Flower) - Your IP only
- 2377 (Swarm) - Swarm nodes only (if using swarm)
- 7946 (Swarm) - Swarm nodes only (if using swarm)

Outbound:
- All traffic
```

### Step 3: Install Docker

```bash
# Universal script (works on all Linux distros)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

### Step 4: Deploy

Follow [Single Server](#single-server-deployment) or [Docker Swarm](#multi-server-with-docker-swarm) steps.

### Step 5: DNS & Load Balancing (Optional)

**Option 1: Simple - Point domain to server**
```
A record: scraper.yourdomain.com -> YOUR_SERVER_IP
```

**Option 2: Load Balancer**
```
Any HTTP load balancer (HAProxy, Nginx, cloud LB)
  → Monitor instances (port 5000)
```

---

## Scaling Strategies

### Vertical Scaling (Single Server)

```bash
# Increase worker concurrency
# In .env
CELERY_WORKER_CONCURRENCY=20

# Scale worker containers
docker-compose up -d --scale worker=8

# Upgrade server resources (more RAM/CPU)
# Restart containers
docker-compose restart
```

### Horizontal Scaling (Multiple Servers)

**Option 1: Docker Swarm (Recommended)**
```bash
# Add more worker nodes
docker swarm join-token worker  # Get join command
# On new server: docker swarm join --token TOKEN MANAGER_IP:2377

# Scale workers across cluster
docker service scale meesho_worker=50
```

**Option 2: Multiple Independent Servers**
```bash
# Setup shared database
# On Server 1:
DATABASE_URL=postgresql://user:pass@shared-db.com:5432/db
docker-compose up -d

# On Server 2 (same DATABASE_URL):
DATABASE_URL=postgresql://user:pass@shared-db.com:5432/db
docker-compose up -d

# Both servers share work via Redis queue
```

---

## Backup & Migration

### Database Backup

```bash
# Automated backup script
docker exec meesho-postgres pg_dump -U meesho_user meesho_db | gzip > backup_$(date +%Y%m%d).sql.gz

# Cron job (daily at 2 AM)
0 2 * * * cd /home/user/meesho-scraper && make db-backup

# Restore from backup
gunzip -c backup_20231215.sql.gz | docker exec -i meesho-postgres psql -U meesho_user meesho_db
```

### Volume Backup

```bash
# Backup volumes
docker run --rm \
  -v meesho-scraper_postgres_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/postgres_volume_$(date +%Y%m%d).tar.gz -C /data .

# Restore volume
docker run --rm \
  -v meesho-scraper_postgres_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar xzf /backup/postgres_volume_20231215.tar.gz -C /data
```

### Migration Between Servers

```bash
# On old server
docker exec meesho-postgres pg_dump -U meesho_user meesho_db > dump.sql
scp dump.sql user@new-server:/tmp/

# On new server
cat /tmp/dump.sql | docker exec -i meesho-postgres psql -U meesho_user meesho_db

# Or use DATABASE_URL to connect to old DB while migrating
```

---

## Monitoring & Maintenance

### Health Checks

```bash
# Create healthcheck script
cat > /usr/local/bin/meesho-health.sh << 'EOF'
#!/bin/bash
curl -f http://localhost:5000/api/health || exit 1
EOF

chmod +x /usr/local/bin/meesho-health.sh

# Add to cron for alerting
*/5 * * * * /usr/local/bin/meesho-health.sh || mail -s "Meesho Health Check Failed" admin@example.com
```

### Log Management

```bash
# Rotate logs
cat > /etc/logrotate.d/meesho << EOF
/home/user/meesho-scraper/logs/*.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    create 0640 user user
}
EOF

# View logs
docker-compose logs -f --tail=100
```

### Updates

```bash
# Pull latest code
git pull origin main

# Rebuild
docker-compose build

# Rolling update (minimal downtime)
docker-compose up -d --no-deps --build worker
docker-compose up -d --no-deps --build monitor
```

---

## Cost Comparison (Monthly)

### Single Server Setup
| Provider | Instance | RAM | CPU | Cost |
|----------|----------|-----|-----|------|
| AWS EC2 | t3.xlarge | 16GB | 4 | ~$120 |
| GCP | n1-standard-4 | 15GB | 4 | ~$130 |
| DigitalOcean | Premium 16GB | 16GB | 4 | $96 |
| Hetzner | CPX31 | 16GB | 4 | ~$28 |
| Linode | Dedicated 16GB | 16GB | 8 | $96 |

**+ Proxies: $500-1000/month**

### Multi-Server Setup (3 servers)
- Manager: 8GB RAM, 2 CPU (~$24-48/month)
- Workers (2x): 16GB RAM, 4 CPU each (~$48-96/month each)
- **Total: ~$120-240/month + proxies**

---

## Troubleshooting

### Container Won't Start
```bash
docker-compose logs <service_name>
docker inspect <container_name>
```

### Out of Memory
```bash
# Check memory
free -h
docker stats

# Reduce worker concurrency
# In .env: CELERY_WORKER_CONCURRENCY=5
```

### Network Issues
```bash
# Check network
docker network inspect meesho-network

# Recreate network
docker-compose down
docker network prune
docker-compose up -d
```

### Database Connection Failed
```bash
# Test connection
docker exec -it meesho-postgres psql -U meesho_user -d meesho_db

# Check DATABASE_URL
echo $DATABASE_URL
```

---

## Deployment Checklist

- [ ] Server provisioned with Docker installed
- [ ] Firewall configured
- [ ] .env file created and configured
- [ ] Proxies added to indian_proxies.txt
- [ ] Categories configured in categories.json
- [ ] Docker images built
- [ ] Services started
- [ ] Health check passed
- [ ] Dashboard accessible
- [ ] Workers processing tasks
- [ ] Backups configured
- [ ] Monitoring setup
- [ ] DNS configured (if applicable)

---

## Support & Resources

- Docker Documentation: https://docs.docker.com
- Docker Swarm: https://docs.docker.com/engine/swarm/
- PostgreSQL: https://www.postgresql.org/docs/
- Redis: https://redis.io/documentation
- Celery: https://docs.celeryproject.org/
