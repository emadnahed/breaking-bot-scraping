"""
Configuration settings for Meesho Scraper
Environment-based configuration with production-ready defaults
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Base configuration"""

    # Application
    APP_NAME = "Meesho Scraper"
    APP_VERSION = "1.0.0"
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

    # Database
    DATABASE_URL = os.getenv(
        'DATABASE_URL',
        'postgresql://meesho_user:meesho_pass@localhost:5432/meesho_db'
    )

    # Redis
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')

    # Celery
    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', REDIS_URL)
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_TIMEZONE = 'Asia/Kolkata'
    CELERY_ENABLE_UTC = True
    CELERY_TASK_TRACK_STARTED = True
    CELERY_TASK_ACKS_LATE = True
    CELERY_WORKER_PREFETCH_MULTIPLIER = 1
    CELERY_WORKER_MAX_TASKS_PER_CHILD = 50
    CELERY_TASK_TIME_LIMIT = 3600  # 1 hour
    CELERY_TASK_SOFT_TIME_LIMIT = 3000  # 50 minutes

    # Scraping
    PROXY_FILE = os.getenv('PROXY_FILE', 'indian_proxies.txt')
    PROXY_ROTATION_STRATEGY = os.getenv('PROXY_ROTATION_STRATEGY', 'round_robin')
    CATEGORY_FILE = os.getenv('CATEGORY_FILE', 'categories.json')
    AUTH_TOKEN_FILE = os.getenv('AUTH_TOKEN_FILE', 'auth_data.json')

    # Rate limiting
    REQUEST_DELAY_MIN = int(os.getenv('REQUEST_DELAY_MIN', '2'))
    REQUEST_DELAY_MAX = int(os.getenv('REQUEST_DELAY_MAX', '5'))
    MAX_RETRIES = int(os.getenv('MAX_RETRIES', '3'))

    # Pagination
    MAX_PAGES_PER_CATEGORY = int(os.getenv('MAX_PAGES_PER_CATEGORY', '0'))  # 0 = unlimited
    PRODUCTS_PER_PAGE = int(os.getenv('PRODUCTS_PER_PAGE', '50'))

    # Monitoring
    MONITOR_HOST = os.getenv('MONITOR_HOST', '0.0.0.0')
    MONITOR_PORT = int(os.getenv('MONITOR_PORT', '5000'))

    # Worker configuration
    CELERY_WORKER_CONCURRENCY = int(os.getenv('CELERY_WORKER_CONCURRENCY', '10'))

    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = os.getenv('LOG_FILE', 'meesho_scraper.log')


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    DATABASE_URL = 'sqlite:///meesho_dev.db'


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False

    # Use environment variables for production
    DATABASE_URL = os.getenv('DATABASE_URL')
    REDIS_URL = os.getenv('REDIS_URL')

    # Production optimizations
    CELERY_WORKER_CONCURRENCY = int(os.getenv('CELERY_WORKER_CONCURRENCY', '20'))
    CELERY_WORKER_MAX_TASKS_PER_CHILD = 100


class TestConfig(Config):
    """Testing configuration"""
    TESTING = True
    DATABASE_URL = 'sqlite:///meesho_test.db'


# Configuration factory
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestConfig,
    'default': DevelopmentConfig
}


def get_config(env=None):
    """
    Get configuration based on environment

    Args:
        env (str): Environment name ('development', 'production', 'testing')

    Returns:
        Config: Configuration object
    """
    if env is None:
        env = os.getenv('ENVIRONMENT', 'development')

    return config.get(env, config['default'])
