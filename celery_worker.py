"""
Celery Worker for Distributed Meesho Scraping
Handles task distribution, retry logic, and fault tolerance
Each category is scraped as an independent task
"""

from celery import Celery, Task
from celery.signals import task_prerun, task_postrun, task_failure
import asyncio
import json
import os
from datetime import datetime
from typing import List, Dict

from auth_manager import AuthManager
from proxy_manager import ProxyManager
from meesho_scraper import MeeshoScraper
from database import DatabaseManager

# Celery configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_BROKER = REDIS_URL
CELERY_BACKEND = REDIS_URL

# Initialize Celery app
app = Celery('meesho_scraper', broker=CELERY_BROKER, backend=CELERY_BACKEND)

# Celery configuration
app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Kolkata',
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,  # Acknowledge task only after completion
    worker_prefetch_multiplier=1,  # Process one task at a time per worker
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks to prevent memory leaks
    task_time_limit=3600,  # 1 hour hard limit per task
    task_soft_time_limit=3000,  # 50 minutes soft limit
    broker_connection_retry_on_startup=True,
)


class ScraperTask(Task):
    """
    Custom task class with shared resources
    """
    _auth_manager = None
    _proxy_manager = None
    _db_manager = None

    @property
    def auth_manager(self):
        if self._auth_manager is None:
            self._auth_manager = AuthManager()
        return self._auth_manager

    @property
    def proxy_manager(self):
        if self._proxy_manager is None:
            self._proxy_manager = ProxyManager()
        return self._proxy_manager

    @property
    def db_manager(self):
        if self._db_manager is None:
            db_url = os.getenv('DATABASE_URL', 'sqlite:///meesho.db')
            self._db_manager = DatabaseManager(db_url)
        return self._db_manager


@app.task(base=ScraperTask, bind=True, max_retries=3, default_retry_delay=300)
def scrape_category_task(self, category_id: str, category_name: str, max_pages: int = None):
    """
    Celery task to scrape a single category

    Args:
        category_id (str): Category ID (e.g., '3s0')
        category_name (str): Category name (e.g., 'Sarees')
        max_pages (int): Optional limit on pages to scrape

    Returns:
        dict: Task result with stats
    """
    print(f"\n{'='*80}")
    print(f"TASK STARTED: {category_name} (ID: {category_id})")
    print(f"Task ID: {self.request.id}")
    print(f"{'='*80}")

    try:
        # Update category status to 'in_progress'
        self.db_manager.update_category_stats(category_id, category_name, 'in_progress')

        # Ensure we have a valid auth token
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        auth_data = loop.run_until_complete(self.auth_manager.get_valid_token())
        loop.close()

        if not auth_data:
            raise Exception("Failed to obtain authentication token")

        # Initialize scraper
        scraper = MeeshoScraper(self.auth_manager, self.proxy_manager)

        # Scrape the category
        products = scraper.scrape_category(category_id, category_name, max_pages)

        if products:
            # Save to database
            print(f"\n💾 Saving {len(products)} products to database...")
            inserted_count = self.db_manager.insert_products_bulk(products)

            # Update category stats
            self.db_manager.update_category_stats(category_id, category_name, 'completed')

            result = {
                'category_id': category_id,
                'category_name': category_name,
                'products_scraped': len(products),
                'products_saved': inserted_count,
                'status': 'success',
                'timestamp': datetime.now().isoformat()
            }

            print(f"\n{'='*80}")
            print(f"✅ TASK COMPLETED: {category_name}")
            print(f"   Products scraped: {len(products)}")
            print(f"   Products saved: {inserted_count}")
            print(f"{'='*80}")

            return result
        else:
            # No products found
            self.db_manager.update_category_stats(category_id, category_name, 'completed', 'No products found')
            return {
                'category_id': category_id,
                'category_name': category_name,
                'products_scraped': 0,
                'status': 'success',
                'message': 'No products found',
                'timestamp': datetime.now().isoformat()
            }

    except Exception as e:
        error_msg = f"Error scraping category: {str(e)}"
        print(f"\n❌ TASK FAILED: {category_name}")
        print(f"   Error: {error_msg}")

        # Update category stats with error
        try:
            self.db_manager.update_category_stats(category_id, category_name, 'failed', error_msg)
        except:
            pass

        # Retry the task
        try:
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            print(f"   Max retries exceeded for {category_name}")
            return {
                'category_id': category_id,
                'category_name': category_name,
                'status': 'failed',
                'error': error_msg,
                'timestamp': datetime.now().isoformat()
            }


@app.task(base=ScraperTask, bind=True)
def test_scraper_task(self, test_message: str = "Hello from Celery!"):
    """
    Simple test task to verify Celery is working

    Args:
        test_message (str): Test message

    Returns:
        dict: Test result
    """
    print(f"\n{'='*60}")
    print(f"TEST TASK RUNNING")
    print(f"Message: {test_message}")
    print(f"Task ID: {self.request.id}")
    print(f"{'='*60}")

    return {
        'status': 'success',
        'message': test_message,
        'task_id': self.request.id,
        'timestamp': datetime.now().isoformat()
    }


@app.task
def refresh_auth_token_task():
    """
    Periodic task to refresh authentication token
    Should be run every 4 hours
    """
    print("\n🔄 Refreshing authentication token...")
    try:
        auth = AuthManager()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        auth_data = loop.run_until_complete(auth.generate_token())
        loop.close()

        if auth_data:
            auth.save_auth_data()
            print("✓ Token refreshed and saved")
            return {'status': 'success', 'expiry': auth_data['expiry'].isoformat()}
        else:
            print("❌ Token refresh failed")
            return {'status': 'failed'}
    except Exception as e:
        print(f"❌ Error refreshing token: {e}")
        return {'status': 'failed', 'error': str(e)}


def load_categories(category_file: str = 'categories.json') -> List[Dict]:
    """
    Load category mapping from JSON file

    Args:
        category_file (str): Path to categories JSON file

    Returns:
        list: List of category dictionaries
    """
    try:
        with open(category_file, 'r') as f:
            categories = json.load(f)
        print(f"✓ Loaded {len(categories)} categories from {category_file}")
        return categories
    except FileNotFoundError:
        print(f"⚠ Category file not found: {category_file}")
        return []
    except Exception as e:
        print(f"❌ Error loading categories: {e}")
        return []


def launch_full_scrape(category_file: str = 'categories.json', max_pages_per_category: int = None):
    """
    Launch full scraping operation across all categories

    Args:
        category_file (str): Path to categories JSON file
        max_pages_per_category (int): Optional limit on pages per category
    """
    print("\n" + "="*80)
    print("LAUNCHING FULL MEESHO SCRAPE")
    print("="*80)

    # Load categories
    categories = load_categories(category_file)

    if not categories:
        print("❌ No categories to scrape")
        return

    print(f"\n📋 Queuing {len(categories)} categories for scraping...")

    # Queue all categories as Celery tasks
    task_ids = []
    for category in categories:
        category_id = category.get('id')
        category_name = category.get('name')

        if not category_id or not category_name:
            print(f"⚠ Skipping invalid category: {category}")
            continue

        # Queue the task
        task = scrape_category_task.delay(category_id, category_name, max_pages_per_category)
        task_ids.append({
            'task_id': task.id,
            'category_id': category_id,
            'category_name': category_name
        })

        print(f"  ✓ Queued: {category_name} (Task ID: {task.id})")

    print(f"\n{'='*80}")
    print(f"✅ LAUNCH COMPLETE")
    print(f"   Total tasks queued: {len(task_ids)}")
    print(f"   Monitor progress at: http://localhost:5000")
    print(f"{'='*80}")

    # Save task IDs for monitoring
    with open('task_ids.json', 'w') as f:
        json.dump(task_ids, f, indent=2)
    print(f"\n✓ Task IDs saved to task_ids.json")

    return task_ids


def launch_selective_scrape(category_ids: List[str], categories_file: str = 'categories.json'):
    """
    Launch scraping for specific categories

    Args:
        category_ids (list): List of category IDs to scrape
        categories_file (str): Path to categories JSON file
    """
    print(f"\n{'='*80}")
    print(f"LAUNCHING SELECTIVE SCRAPE")
    print(f"{'='*80}")

    # Load all categories
    all_categories = load_categories(categories_file)
    category_map = {cat['id']: cat['name'] for cat in all_categories}

    # Queue selected categories
    task_ids = []
    for category_id in category_ids:
        category_name = category_map.get(category_id, 'Unknown')

        if category_name == 'Unknown':
            print(f"⚠ Category ID not found: {category_id}")
            continue

        task = scrape_category_task.delay(category_id, category_name)
        task_ids.append({
            'task_id': task.id,
            'category_id': category_id,
            'category_name': category_name
        })

        print(f"  ✓ Queued: {category_name} (Task ID: {task.id})")

    print(f"\n✅ Queued {len(task_ids)} categories")
    return task_ids


# Celery signals for monitoring
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra):
    """Handler called before task execution"""
    print(f"\n⏱️  Task starting: {task.name} (ID: {task_id})")


@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, **extra):
    """Handler called after task execution"""
    print(f"\n✅ Task completed: {task.name} (ID: {task_id})")


@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, args=None, kwargs=None, **extra):
    """Handler called on task failure"""
    print(f"\n❌ Task failed: {sender.name} (ID: {task_id})")
    print(f"   Exception: {exception}")


if __name__ == '__main__':
    """
    Main entry point for testing or launching scrapes
    """
    import sys

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'test':
            print("Running test task...")
            result = test_scraper_task.delay("Testing Celery worker!")
            print(f"Task submitted: {result.id}")

        elif command == 'scrape':
            print("Launching full scrape...")
            launch_full_scrape()

        elif command == 'worker':
            print("Starting Celery worker...")
            print("Run this command instead:")
            print("celery -A celery_worker worker --loglevel=info --concurrency=10")

        else:
            print("Unknown command. Available commands:")
            print("  test   - Submit a test task")
            print("  scrape - Launch full scrape")
            print("  worker - Show worker start command")
    else:
        print("Meesho Celery Worker")
        print("\nUsage:")
        print("  python celery_worker.py test     - Submit test task")
        print("  python celery_worker.py scrape   - Launch full scrape")
        print("  python celery_worker.py worker   - Show worker command")
        print("\nTo start worker:")
        print("  celery -A celery_worker worker --loglevel=info --concurrency=10")
