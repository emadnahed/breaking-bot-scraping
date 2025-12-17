"""
Monitoring Dashboard for Meesho Scraper
Flask-based real-time monitoring of scraping progress
Shows task status, category stats, and system health
"""

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
from celery import Celery
from celery.result import AsyncResult
import os
from datetime import datetime
import json

from database import DatabaseManager
from celery_worker import app as celery_app

# Initialize Flask app
flask_app = Flask(__name__)
CORS(flask_app)

# Initialize database
db_url = os.getenv('DATABASE_URL', 'sqlite:///meesho.db')
db = DatabaseManager(db_url)


# HTML Template for Dashboard
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Meesho Scraper Dashboard</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1400px;
            margin: 0 auto;
        }

        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 20px;
        }

        .header h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }

        .header p {
            color: #666;
            font-size: 1.1em;
        }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }

        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            transition: transform 0.3s ease;
        }

        .stat-card:hover {
            transform: translateY(-5px);
        }

        .stat-card h3 {
            color: #888;
            font-size: 0.9em;
            text-transform: uppercase;
            margin-bottom: 10px;
        }

        .stat-card .value {
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
        }

        .section {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }

        .section h2 {
            color: #333;
            margin-bottom: 20px;
            font-size: 1.5em;
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        table th {
            background: #667eea;
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }

        table td {
            padding: 15px;
            border-bottom: 1px solid #eee;
        }

        table tr:hover {
            background: #f8f9fa;
        }

        .status {
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
            display: inline-block;
        }

        .status.success { background: #d4edda; color: #155724; }
        .status.pending { background: #fff3cd; color: #856404; }
        .status.in-progress { background: #cce5ff; color: #004085; }
        .status.failed { background: #f8d7da; color: #721c24; }

        .refresh-btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 12px 30px;
            border-radius: 5px;
            font-size: 1em;
            cursor: pointer;
            transition: background 0.3s ease;
        }

        .refresh-btn:hover {
            background: #5568d3;
        }

        .loading {
            text-align: center;
            padding: 40px;
            color: #888;
        }

        .timestamp {
            text-align: right;
            color: #888;
            font-size: 0.9em;
            margin-top: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🛍️ Meesho Scraper Dashboard</h1>
            <p>Real-time monitoring of distributed scraping operations</p>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <h3>Total Products</h3>
                <div class="value" id="total-products">-</div>
            </div>
            <div class="stat-card">
                <h3>Active Tasks</h3>
                <div class="value" id="active-tasks">-</div>
            </div>
            <div class="stat-card">
                <h3>Completed Tasks</h3>
                <div class="value" id="completed-tasks">-</div>
            </div>
            <div class="stat-card">
                <h3>Failed Tasks</h3>
                <div class="value" id="failed-tasks">-</div>
            </div>
        </div>

        <div class="section">
            <h2>Category Progress</h2>
            <div id="categories-content">
                <div class="loading">Loading category data...</div>
            </div>
        </div>

        <div class="section">
            <h2>Active Tasks</h2>
            <div id="tasks-content">
                <div class="loading">Loading task data...</div>
            </div>
        </div>

        <div style="text-align: center; margin-top: 20px;">
            <button class="refresh-btn" onclick="refreshData()">🔄 Refresh Data</button>
        </div>

        <div class="timestamp" id="last-update">Last updated: -</div>
    </div>

    <script>
        async function fetchData() {
            try {
                const [stats, categories, tasks] = await Promise.all([
                    fetch('/api/stats').then(r => r.json()),
                    fetch('/api/categories').then(r => r.json()),
                    fetch('/api/tasks').then(r => r.json())
                ]);

                updateStats(stats);
                updateCategories(categories);
                updateTasks(tasks);

                document.getElementById('last-update').textContent =
                    'Last updated: ' + new Date().toLocaleString();
            } catch (error) {
                console.error('Error fetching data:', error);
            }
        }

        function updateStats(stats) {
            document.getElementById('total-products').textContent =
                stats.total_products.toLocaleString();
            document.getElementById('active-tasks').textContent =
                stats.active_tasks;
            document.getElementById('completed-tasks').textContent =
                stats.completed_tasks;
            document.getElementById('failed-tasks').textContent =
                stats.failed_tasks;
        }

        function updateCategories(data) {
            const container = document.getElementById('categories-content');

            if (data.categories.length === 0) {
                container.innerHTML = '<p style="text-align: center; color: #888;">No categories scraped yet</p>';
                return;
            }

            let html = '<table>';
            html += '<tr><th>Category</th><th>Products</th><th>Last Scraped</th><th>Status</th></tr>';

            data.categories.forEach(cat => {
                const status = cat.scraping_status || 'pending';
                const statusClass = status.replace('_', '-');
                html += `<tr>
                    <td><strong>${cat.category_name}</strong><br><small>${cat.category_id}</small></td>
                    <td>${cat.total_products.toLocaleString()}</td>
                    <td>${cat.last_scraped ? new Date(cat.last_scraped).toLocaleString() : 'Never'}</td>
                    <td><span class="status ${statusClass}">${status}</span></td>
                </tr>`;
            });

            html += '</table>';
            container.innerHTML = html;
        }

        function updateTasks(data) {
            const container = document.getElementById('tasks-content');

            if (data.tasks.length === 0) {
                container.innerHTML = '<p style="text-align: center; color: #888;">No active tasks</p>';
                return;
            }

            let html = '<table>';
            html += '<tr><th>Task ID</th><th>Category</th><th>State</th><th>Started</th></tr>';

            data.tasks.forEach(task => {
                const state = task.state || 'PENDING';
                const statusClass = state.toLowerCase().replace('_', '-');
                html += `<tr>
                    <td><code>${task.task_id.substring(0, 8)}...</code></td>
                    <td>${task.category_name || 'Unknown'}</td>
                    <td><span class="status ${statusClass}">${state}</span></td>
                    <td>${task.started ? new Date(task.started).toLocaleString() : 'Not started'}</td>
                </tr>`;
            });

            html += '</table>';
            container.innerHTML = html;
        }

        function refreshData() {
            fetchData();
        }

        // Initial load
        fetchData();

        // Auto-refresh every 10 seconds
        setInterval(fetchData, 10000);
    </script>
</body>
</html>
"""


@flask_app.route('/')
def index():
    """
    Render main dashboard
    """
    return render_template_string(DASHBOARD_HTML)


@flask_app.route('/api/stats')
def get_stats():
    """
    Get overall statistics

    Returns:
        JSON with total products, active tasks, etc.
    """
    try:
        # Get database stats
        total_products = db.get_total_products()

        # Get Celery task stats
        inspect = celery_app.control.inspect()
        active_tasks = inspect.active()
        scheduled_tasks = inspect.scheduled()
        reserved_tasks = inspect.reserved()

        # Count tasks
        active_count = sum(len(tasks) for tasks in (active_tasks or {}).values())
        scheduled_count = sum(len(tasks) for tasks in (scheduled_tasks or {}).values())
        reserved_count = sum(len(tasks) for tasks in (reserved_tasks or {}).values())

        # Get completed/failed from category stats
        category_stats = db.get_all_category_stats()
        completed_count = sum(1 for cat in category_stats if cat['scraping_status'] == 'completed')
        failed_count = sum(1 for cat in category_stats if cat['scraping_status'] == 'failed')

        return jsonify({
            'total_products': total_products,
            'active_tasks': active_count,
            'scheduled_tasks': scheduled_count,
            'reserved_tasks': reserved_count,
            'completed_tasks': completed_count,
            'failed_tasks': failed_count,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@flask_app.route('/api/categories')
def get_categories():
    """
    Get category statistics

    Returns:
        JSON with category-level stats
    """
    try:
        category_stats = db.get_all_category_stats()

        # Sort by last scraped (most recent first)
        category_stats.sort(
            key=lambda x: x['last_scraped'] if x['last_scraped'] else '',
            reverse=True
        )

        return jsonify({
            'categories': category_stats,
            'total_categories': len(category_stats),
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@flask_app.route('/api/tasks')
def get_tasks():
    """
    Get active Celery tasks

    Returns:
        JSON with active task information
    """
    try:
        inspect = celery_app.control.inspect()
        active_tasks = inspect.active() or {}

        task_list = []

        for worker, tasks in active_tasks.items():
            for task in tasks:
                # Try to get category name from args
                category_name = 'Unknown'
                if task.get('args') and len(task['args']) >= 2:
                    category_name = task['args'][1]

                task_list.append({
                    'task_id': task['id'],
                    'name': task['name'],
                    'category_name': category_name,
                    'worker': worker,
                    'state': 'RUNNING',
                    'started': task.get('time_start')
                })

        return jsonify({
            'tasks': task_list,
            'total_tasks': len(task_list),
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@flask_app.route('/api/task/<task_id>')
def get_task_status(task_id):
    """
    Get status of a specific task

    Args:
        task_id (str): Celery task ID

    Returns:
        JSON with task status
    """
    try:
        result = AsyncResult(task_id, app=celery_app)

        return jsonify({
            'task_id': task_id,
            'state': result.state,
            'info': result.info,
            'successful': result.successful(),
            'failed': result.failed(),
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@flask_app.route('/api/workers')
def get_workers():
    """
    Get information about active Celery workers

    Returns:
        JSON with worker information
    """
    try:
        inspect = celery_app.control.inspect()
        stats = inspect.stats()
        active = inspect.active()

        worker_info = []

        if stats:
            for worker, worker_stats in stats.items():
                active_tasks = len(active.get(worker, [])) if active else 0

                worker_info.append({
                    'name': worker,
                    'pool': worker_stats.get('pool', {}).get('implementation', 'Unknown'),
                    'max_concurrency': worker_stats.get('pool', {}).get('max-concurrency', 0),
                    'active_tasks': active_tasks
                })

        return jsonify({
            'workers': worker_info,
            'total_workers': len(worker_info),
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@flask_app.route('/api/health')
def health_check():
    """
    Health check endpoint

    Returns:
        JSON with system health status
    """
    try:
        # Check database connection
        db_healthy = True
        try:
            db.get_total_products()
        except:
            db_healthy = False

        # Check Redis/Celery connection
        celery_healthy = True
        try:
            inspect = celery_app.control.inspect()
            stats = inspect.stats()
            if not stats:
                celery_healthy = False
        except:
            celery_healthy = False

        overall_status = 'healthy' if (db_healthy and celery_healthy) else 'unhealthy'

        return jsonify({
            'status': overall_status,
            'database': 'healthy' if db_healthy else 'unhealthy',
            'celery': 'healthy' if celery_healthy else 'unhealthy',
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500


if __name__ == '__main__':
    print("="*60)
    print("MEESHO SCRAPER MONITORING DASHBOARD")
    print("="*60)
    print("\nStarting Flask server...")
    print("Dashboard URL: http://localhost:5000")
    print("\nAPI Endpoints:")
    print("  /api/stats      - Overall statistics")
    print("  /api/categories - Category progress")
    print("  /api/tasks      - Active tasks")
    print("  /api/workers    - Worker information")
    print("  /api/health     - System health check")
    print("\nPress Ctrl+C to stop")
    print("="*60)

    flask_app.run(host='0.0.0.0', port=5000, debug=True)
