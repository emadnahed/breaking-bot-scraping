# Meesho Scraper - Production Deployment Guide

This guide covers deploying the Meesho scraper to production environments with optimal performance and scalability.

## Table of Contents

1. [Cloud Platform Options](#cloud-platform-options)
2. [AWS Deployment](#aws-deployment)
3. [Google Cloud Deployment](#google-cloud-deployment)
4. [DigitalOcean Deployment](#digitalocean-deployment)
5. [Performance Optimization](#performance-optimization)
6. [Security Best Practices](#security-best-practices)
7. [Monitoring & Alerting](#monitoring--alerting)
8. [Cost Optimization](#cost-optimization)

---

## Cloud Platform Options

### Recommended: AWS (Best for Scale)
- **Pros**: Mature services, auto-scaling, global reach
- **Cost**: ~$800-1500/month (optimized)
- **Best for**: Large-scale, enterprise deployments

### Alternative: Google Cloud Platform
- **Pros**: Excellent pricing, modern stack, good performance
- **Cost**: ~$600-1200/month
- **Best for**: Cost-conscious, high-performance needs

### Budget Option: DigitalOcean
- **Pros**: Simple, predictable pricing, easy setup
- **Cost**: ~$400-800/month
- **Best for**: Small to medium scale, budget-conscious

---

## AWS Deployment

### Architecture

```
Application Load Balancer (ALB)
           ↓
    ┌──────────────────────────┐
    │   ECS Fargate Cluster    │
    ├──────────────────────────┤
    │ - Monitor Service (1x)   │
    │ - Worker Service (3-10x) │
    │ - Flower Service (1x)    │
    └──────────────────────────┘
           ↓            ↓
    ┌──────────┐  ┌──────────┐
    │ RDS      │  │ ElastiCache
    │PostgreSQL│  │   Redis   │
    └──────────┘  └──────────┘
```

### Step 1: Setup Infrastructure

```bash
# Install AWS CLI
brew install awscli
aws configure

# Create VPC and subnets (use CloudFormation or Terraform)
# See infrastructure/aws/vpc.yaml
```

### Step 2: Database Setup (RDS)

```bash
# Create PostgreSQL RDS instance
aws rds create-db-instance \
  --db-instance-identifier meesho-db \
  --db-instance-class db.t3.medium \
  --engine postgres \
  --engine-version 15.3 \
  --master-username meesho_admin \
  --master-user-password YOUR_SECURE_PASSWORD \
  --allocated-storage 100 \
  --storage-type gp3 \
  --vpc-security-group-ids sg-xxxxx \
  --db-subnet-group-name meesho-subnet-group \
  --backup-retention-period 7 \
  --multi-az \
  --storage-encrypted
```

**Recommended Instance**: `db.t3.medium` or `db.r6g.large` for production

### Step 3: Redis Setup (ElastiCache)

```bash
# Create ElastiCache Redis cluster
aws elasticache create-cache-cluster \
  --cache-cluster-id meesho-redis \
  --cache-node-type cache.t3.medium \
  --engine redis \
  --engine-version 7.0 \
  --num-cache-nodes 1 \
  --cache-subnet-group-name meesho-subnet-group \
  --security-group-ids sg-xxxxx
```

**Recommended Instance**: `cache.t3.medium` or `cache.r6g.large`

### Step 4: Container Registry (ECR)

```bash
# Create ECR repository
aws ecr create-repository --repository-name meesho-scraper

# Build and push image
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com

docker build -t meesho-scraper .
docker tag meesho-scraper:latest YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/meesho-scraper:latest
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/meesho-scraper:latest
```

### Step 5: ECS Fargate Deployment

Create `ecs-task-definition.json`:

```json
{
  "family": "meesho-worker",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "2048",
  "memory": "4096",
  "containerDefinitions": [
    {
      "name": "worker",
      "image": "YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/meesho-scraper:latest",
      "command": ["celery", "-A", "celery_worker", "worker", "--loglevel=info", "--concurrency=10"],
      "environment": [
        {"name": "ENVIRONMENT", "value": "production"},
        {"name": "CELERY_WORKER_CONCURRENCY", "value": "10"}
      ],
      "secrets": [
        {"name": "DATABASE_URL", "valueFrom": "arn:aws:secretsmanager:..."},
        {"name": "REDIS_URL", "valueFrom": "arn:aws:secretsmanager:..."}
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/meesho-scraper",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "worker"
        }
      }
    }
  ]
}
```

Deploy:

```bash
# Register task definition
aws ecs register-task-definition --cli-input-json file://ecs-task-definition.json

# Create ECS service
aws ecs create-service \
  --cluster meesho-cluster \
  --service-name meesho-workers \
  --task-definition meesho-worker \
  --desired-count 3 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxx],securityGroups=[sg-xxx],assignPublicIp=ENABLED}"
```

### Cost Estimate (AWS)

| Service | Instance Type | Monthly Cost |
|---------|---------------|--------------|
| ECS Fargate (3 workers) | 2vCPU, 4GB each | ~$180 |
| RDS PostgreSQL | db.t3.medium | ~$80 |
| ElastiCache Redis | cache.t3.medium | ~$60 |
| ALB | - | ~$25 |
| Data Transfer | 1TB | ~$90 |
| CloudWatch Logs | 50GB | ~$25 |
| **Proxies** | BrightData/Oxylabs | ~$500-1000 |
| **Total** | | **~$960-1460/month** |

---

## Google Cloud Deployment

### Architecture

```
Cloud Load Balancer
        ↓
  Cloud Run Services
  ├─ Monitor
  ├─ Workers (auto-scale)
  └─ Flower
        ↓
  Cloud SQL (PostgreSQL)
  Memorystore (Redis)
```

### Step 1: Setup GCloud CLI

```bash
# Install gcloud
curl https://sdk.cloud.google.com | bash
gcloud init
gcloud config set project YOUR_PROJECT_ID
```

### Step 2: Database Setup (Cloud SQL)

```bash
# Create Cloud SQL PostgreSQL instance
gcloud sql instances create meesho-db \
  --database-version=POSTGRES_15 \
  --tier=db-custom-2-8192 \
  --region=us-central1 \
  --backup \
  --enable-bin-log \
  --storage-type=SSD \
  --storage-size=100GB

# Create database
gcloud sql databases create meesho_db --instance=meesho-db

# Create user
gcloud sql users create meesho_user \
  --instance=meesho-db \
  --password=YOUR_SECURE_PASSWORD
```

### Step 3: Redis Setup (Memorystore)

```bash
# Create Memorystore Redis instance
gcloud redis instances create meesho-redis \
  --size=5 \
  --region=us-central1 \
  --redis-version=redis_7_0
```

### Step 4: Container Registry (GCR)

```bash
# Build and push to GCR
docker build -t gcr.io/YOUR_PROJECT_ID/meesho-scraper .
docker push gcr.io/YOUR_PROJECT_ID/meesho-scraper
```

### Step 5: Cloud Run Deployment

```bash
# Deploy worker service
gcloud run deploy meesho-worker \
  --image gcr.io/YOUR_PROJECT_ID/meesho-scraper \
  --platform managed \
  --region us-central1 \
  --min-instances 3 \
  --max-instances 10 \
  --cpu 2 \
  --memory 4Gi \
  --timeout 3600 \
  --set-env-vars ENVIRONMENT=production \
  --set-cloudsql-instances YOUR_PROJECT_ID:us-central1:meesho-db

# Deploy monitor dashboard
gcloud run deploy meesho-monitor \
  --image gcr.io/YOUR_PROJECT_ID/meesho-scraper \
  --platform managed \
  --region us-central1 \
  --min-instances 1 \
  --max-instances 2 \
  --cpu 1 \
  --memory 2Gi \
  --allow-unauthenticated
```

### Cost Estimate (GCP)

| Service | Configuration | Monthly Cost |
|---------|---------------|--------------|
| Cloud Run (workers) | 3-10 instances | ~$150-400 |
| Cloud SQL | db-custom-2-8192 | ~$120 |
| Memorystore Redis | 5GB | ~$45 |
| Load Balancer | - | ~$20 |
| Network Egress | 1TB | ~$120 |
| **Proxies** | - | ~$500-1000 |
| **Total** | | **~$955-1705/month** |

---

## DigitalOcean Deployment

### Architecture (Kubernetes)

```bash
# Install doctl
brew install doctl
doctl auth init

# Create Kubernetes cluster
doctl kubernetes cluster create meesho-cluster \
  --region nyc1 \
  --node-pool "name=worker-pool;size=s-4vcpu-8gb;count=3"

# Create managed database
doctl databases create meesho-db \
  --engine pg \
  --region nyc1 \
  --size db-s-2vcpu-4gb

# Create managed Redis
doctl databases create meesho-redis \
  --engine redis \
  --region nyc1 \
  --size db-s-1vcpu-2gb
```

### Deploy with Kubernetes

```bash
# Build and push to DigitalOcean Container Registry
doctl registry create meesho-registry
doctl registry login

docker build -t registry.digitalocean.com/meesho-registry/scraper .
docker push registry.digitalocean.com/meesho-registry/scraper

# Apply Kubernetes manifests
kubectl apply -f kubernetes/
```

### Cost Estimate (DigitalOcean)

| Service | Configuration | Monthly Cost |
|---------|---------------|--------------|
| Kubernetes Nodes (3x) | s-4vcpu-8gb | ~$360 |
| Managed PostgreSQL | db-s-2vcpu-4gb | ~$60 |
| Managed Redis | db-s-1vcpu-2gb | ~$30 |
| Load Balancer | - | ~$12 |
| **Proxies** | - | ~$500-1000 |
| **Total** | | **~$962-1462/month** |

---

## Performance Optimization

### 1. Database Optimization

```sql
-- Create indexes for common queries
CREATE INDEX idx_category_id ON meesho_products(category_id);
CREATE INDEX idx_price ON meesho_products(current_price);
CREATE INDEX idx_scraped_at ON meesho_products(scraped_at);
CREATE INDEX idx_brand_name ON meesho_products(brand_name);

-- Enable connection pooling
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET shared_buffers = '2GB';
ALTER SYSTEM SET effective_cache_size = '6GB';
```

### 2. Redis Optimization

```bash
# Set Redis maxmemory policy
CONFIG SET maxmemory 4gb
CONFIG SET maxmemory-policy allkeys-lru

# Enable AOF persistence
CONFIG SET appendonly yes
CONFIG SET appendfsync everysec
```

### 3. Worker Optimization

```python
# celery_worker.py
app.conf.update(
    worker_prefetch_multiplier=1,  # Fetch one task at a time
    worker_max_tasks_per_child=100,  # Restart worker after 100 tasks
    task_acks_late=True,  # Acknowledge task after completion
    task_reject_on_worker_lost=True,  # Re-queue task if worker dies
)
```

### 4. Proxy Rotation

- Use residential proxies (not datacenter)
- Rotate proxies every 50-100 requests
- Monitor proxy health and remove dead proxies
- Use sticky sessions for auth token

---

## Security Best Practices

### 1. Environment Variables & Secrets

```bash
# AWS Secrets Manager
aws secretsmanager create-secret \
  --name meesho/database-url \
  --secret-string "postgresql://user:pass@host:5432/db"

# GCP Secret Manager
echo -n "postgresql://user:pass@host:5432/db" | \
  gcloud secrets create database-url --data-file=-
```

### 2. Network Security

- Use VPC/private networks
- Enable SSL/TLS for database connections
- Whitelist IP addresses for database access
- Use security groups/firewall rules

### 3. Container Security

```dockerfile
# Use non-root user
USER scraper

# Read-only filesystem
RUN chmod -R 555 /app

# No shell in production
CMD ["python", "-u", "monitor.py"]
```

### 4. Authentication & Authorization

- Change default passwords
- Use strong passwords (20+ chars)
- Enable 2FA for cloud console
- Use IAM roles instead of access keys

---

## Monitoring & Alerting

### 1. CloudWatch (AWS)

```bash
# Create CloudWatch alarms
aws cloudwatch put-metric-alarm \
  --alarm-name meesho-high-error-rate \
  --alarm-description "Alert when error rate > 10%" \
  --metric-name ErrorRate \
  --namespace Meesho \
  --statistic Average \
  --period 300 \
  --threshold 10 \
  --comparison-operator GreaterThanThreshold
```

### 2. Application Monitoring

- Use Datadog/New Relic for APM
- Monitor Celery worker health
- Track scraping success rate
- Alert on auth token expiry

### 3. Custom Metrics

```python
import boto3

cloudwatch = boto3.client('cloudwatch')

cloudwatch.put_metric_data(
    Namespace='Meesho',
    MetricData=[
        {
            'MetricName': 'ProductsScraped',
            'Value': products_count,
            'Unit': 'Count'
        }
    ]
)
```

---

## Cost Optimization

### 1. Use Spot/Preemptible Instances

```bash
# AWS Spot Instances
aws ecs create-service \
  --capacity-provider-strategy capacityProvider=FARGATE_SPOT,weight=1

# GCP Preemptible VMs (80% cheaper)
gcloud compute instances create worker \
  --preemptible
```

### 2. Auto-scaling

```bash
# Scale based on queue depth
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --scalable-dimension ecs:service:DesiredCount \
  --resource-id service/meesho-cluster/meesho-workers \
  --min-capacity 1 \
  --max-capacity 10
```

### 3. Storage Optimization

- Archive old data to S3/GCS
- Use compression for logs
- Clean up completed tasks

---

## Deployment Checklist

- [ ] Cloud account setup
- [ ] VPC/network configuration
- [ ] Database provisioned (PostgreSQL)
- [ ] Cache provisioned (Redis)
- [ ] Container registry setup
- [ ] Secrets configured
- [ ] Proxies purchased and configured
- [ ] Docker images built and pushed
- [ ] Services deployed
- [ ] Load balancer configured
- [ ] SSL certificates installed
- [ ] Monitoring enabled
- [ ] Alerting configured
- [ ] Backup strategy implemented
- [ ] Security audit completed
- [ ] Cost monitoring enabled

---

## Support

For deployment assistance:
1. Review cloud provider documentation
2. Check service health dashboards
3. Review CloudWatch/Stackdriver logs
4. Contact cloud support if needed
