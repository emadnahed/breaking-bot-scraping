"""
Proxy Manager for Meesho Scraper
Handles proxy rotation and load distribution
Supports authenticated and unauthenticated proxies
"""

import random
import time
from typing import Optional, Dict, List
from datetime import datetime, timedelta


class ProxyManager:
    def __init__(self, proxy_file='indian_proxies.txt', rotation_strategy='round_robin'):
        """
        Initialize Proxy Manager

        Args:
            proxy_file (str): Path to file containing proxy list
            rotation_strategy (str): 'round_robin' or 'random'
        """
        self.proxy_file = proxy_file
        self.rotation_strategy = rotation_strategy
        self.proxies = []
        self.current_index = 0
        self.proxy_stats = {}  # Track performance of each proxy
        self.failed_proxies = set()

        self._load_proxies()

    def _load_proxies(self):
        """
        Load proxies from file
        Format support:
        - host:port
        - username:password@host:port
        - http://host:port
        - http://username:password@host:port
        """
        try:
            with open(self.proxy_file, 'r') as f:
                lines = f.readlines()

            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                proxy = self._parse_proxy(line)
                if proxy:
                    self.proxies.append(proxy)
                    self.proxy_stats[proxy['server']] = {
                        'requests': 0,
                        'failures': 0,
                        'last_used': None,
                        'avg_response_time': 0
                    }

            print(f"✓ Loaded {len(self.proxies)} proxies from {self.proxy_file}")

        except FileNotFoundError:
            print(f"⚠ Proxy file not found: {self.proxy_file}")
            print("  Creating template file...")
            self._create_template()
        except Exception as e:
            print(f"❌ Error loading proxies: {e}")

    def _parse_proxy(self, proxy_string):
        """
        Parse proxy string into structured format

        Args:
            proxy_string (str): Proxy in various formats

        Returns:
            dict: Standardized proxy configuration
        """
        try:
            # Remove protocol if present
            proxy_string = proxy_string.replace('http://', '').replace('https://', '')

            proxy_config = {}

            # Check if authentication is present
            if '@' in proxy_string:
                auth_part, server_part = proxy_string.split('@')
                username, password = auth_part.split(':')

                proxy_config = {
                    'server': f'http://{server_part}',
                    'username': username,
                    'password': password
                }
            else:
                proxy_config = {
                    'server': f'http://{proxy_string}'
                }

            return proxy_config

        except Exception as e:
            print(f"⚠ Failed to parse proxy: {proxy_string} - {e}")
            return None

    def _create_template(self):
        """
        Create template proxy file with examples
        """
        template = """# Meesho Proxy List
# Format options:
# 1. host:port
# 2. username:password@host:port
# 3. http://host:port
# 4. http://username:password@host:port

# Example Indian Residential Proxies (Replace with actual proxies)
# username:password@in-proxy1.example.com:8000
# username:password@in-proxy2.example.com:8000
# username:password@in-proxy3.example.com:8000

# Add your proxies below:

"""
        with open(self.proxy_file, 'w') as f:
            f.write(template)
        print(f"✓ Template created: {self.proxy_file}")

    def get_proxy(self) -> Optional[Dict]:
        """
        Get next proxy based on rotation strategy

        Returns:
            dict: Proxy configuration or None if no proxies available
        """
        if not self.proxies:
            return None

        # Filter out failed proxies
        available_proxies = [p for p in self.proxies if p['server'] not in self.failed_proxies]

        if not available_proxies:
            print("⚠ All proxies have failed, resetting failure list")
            self.failed_proxies.clear()
            available_proxies = self.proxies

        if self.rotation_strategy == 'round_robin':
            proxy = available_proxies[self.current_index % len(available_proxies)]
            self.current_index += 1
        else:  # random
            proxy = random.choice(available_proxies)

        # Update stats
        self.proxy_stats[proxy['server']]['requests'] += 1
        self.proxy_stats[proxy['server']]['last_used'] = datetime.now()

        return proxy

    def mark_proxy_failed(self, proxy_server: str):
        """
        Mark a proxy as failed

        Args:
            proxy_server (str): Proxy server URL to mark as failed
        """
        self.failed_proxies.add(proxy_server)
        if proxy_server in self.proxy_stats:
            self.proxy_stats[proxy_server]['failures'] += 1
        print(f"⚠ Proxy marked as failed: {proxy_server}")

    def mark_proxy_success(self, proxy_server: str, response_time: float):
        """
        Mark a proxy as successful and update metrics

        Args:
            proxy_server (str): Proxy server URL
            response_time (float): Response time in seconds
        """
        if proxy_server in self.failed_proxies:
            self.failed_proxies.remove(proxy_server)

        if proxy_server in self.proxy_stats:
            stats = self.proxy_stats[proxy_server]
            # Calculate moving average of response time
            current_avg = stats['avg_response_time']
            request_count = stats['requests']

            if current_avg == 0:
                stats['avg_response_time'] = response_time
            else:
                stats['avg_response_time'] = (current_avg * (request_count - 1) + response_time) / request_count

    def get_requests_proxy_dict(self, proxy_config: Dict) -> Dict:
        """
        Convert proxy config to requests library format

        Args:
            proxy_config (dict): Proxy configuration

        Returns:
            dict: Proxy dict for requests library
        """
        if not proxy_config:
            return {}

        if 'username' in proxy_config:
            # Authenticated proxy
            server = proxy_config['server'].replace('http://', '')
            proxy_url = f"http://{proxy_config['username']}:{proxy_config['password']}@{server}"
        else:
            proxy_url = proxy_config['server']

        return {
            'http': proxy_url,
            'https': proxy_url
        }

    def get_playwright_proxy_dict(self, proxy_config: Dict) -> Dict:
        """
        Convert proxy config to Playwright format

        Args:
            proxy_config (dict): Proxy configuration

        Returns:
            dict: Proxy dict for Playwright
        """
        if not proxy_config:
            return {}

        playwright_proxy = {
            'server': proxy_config['server']
        }

        if 'username' in proxy_config:
            playwright_proxy['username'] = proxy_config['username']
            playwright_proxy['password'] = proxy_config['password']

        return playwright_proxy

    def get_proxy_stats(self) -> Dict:
        """
        Get statistics for all proxies

        Returns:
            dict: Proxy statistics
        """
        return {
            'total_proxies': len(self.proxies),
            'failed_proxies': len(self.failed_proxies),
            'available_proxies': len(self.proxies) - len(self.failed_proxies),
            'detailed_stats': self.proxy_stats
        }

    def reset_failed_proxies(self):
        """
        Reset the failed proxies set (useful for periodic retry)
        """
        count = len(self.failed_proxies)
        self.failed_proxies.clear()
        print(f"✓ Reset {count} failed proxies")

    def get_best_proxy(self) -> Optional[Dict]:
        """
        Get the proxy with best performance (lowest avg response time)

        Returns:
            dict: Best performing proxy or None
        """
        if not self.proxies:
            return None

        # Filter available proxies
        available = [p for p in self.proxies if p['server'] not in self.failed_proxies]

        if not available:
            return self.get_proxy()

        # Find proxy with lowest average response time
        best_proxy = None
        best_time = float('inf')

        for proxy in available:
            server = proxy['server']
            if server in self.proxy_stats:
                avg_time = self.proxy_stats[server]['avg_response_time']
                if avg_time > 0 and avg_time < best_time:
                    best_time = avg_time
                    best_proxy = proxy

        return best_proxy if best_proxy else available[0]

    def reload_proxies(self):
        """
        Reload proxies from file (useful for adding new proxies without restart)
        """
        self.proxies.clear()
        self.proxy_stats.clear()
        self.failed_proxies.clear()
        self.current_index = 0
        self._load_proxies()
        print("✓ Proxies reloaded")


def main():
    """
    Test the proxy manager
    """
    print("=" * 60)
    print("MEESHO PROXY MANAGER - TEST")
    print("=" * 60)

    # Initialize proxy manager
    proxy_manager = ProxyManager(rotation_strategy='round_robin')

    # Get some proxies
    print("\n--- Testing Proxy Rotation (Round Robin) ---")
    for i in range(5):
        proxy = proxy_manager.get_proxy()
        if proxy:
            print(f"Proxy {i+1}: {proxy['server']}")
            # Convert to requests format
            requests_proxy = proxy_manager.get_requests_proxy_dict(proxy)
            print(f"  Requests format: {list(requests_proxy.values())[0] if requests_proxy else 'No proxy'}")
        else:
            print("No proxies available")

    # Test random strategy
    print("\n--- Testing Proxy Rotation (Random) ---")
    proxy_manager.rotation_strategy = 'random'
    for i in range(5):
        proxy = proxy_manager.get_proxy()
        if proxy:
            print(f"Proxy {i+1}: {proxy['server']}")

    # Test stats
    print("\n--- Proxy Statistics ---")
    stats = proxy_manager.get_proxy_stats()
    print(f"Total proxies: {stats['total_proxies']}")
    print(f"Available proxies: {stats['available_proxies']}")
    print(f"Failed proxies: {stats['failed_proxies']}")

    # Test marking failures
    if proxy_manager.proxies:
        print("\n--- Testing Failure Marking ---")
        test_proxy = proxy_manager.proxies[0]
        proxy_manager.mark_proxy_failed(test_proxy['server'])
        print(f"Marked {test_proxy['server']} as failed")

        stats = proxy_manager.get_proxy_stats()
        print(f"Failed proxies: {stats['failed_proxies']}")


if __name__ == '__main__':
    main()
