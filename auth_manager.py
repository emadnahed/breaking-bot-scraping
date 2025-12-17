"""
Authentication Manager for Meesho Scraper
Generates Bearer tokens and session cookies using Playwright stealth browser
Token lifetime: 4-6 hours
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from playwright.async_api import async_playwright
from fake_useragent import UserAgent
import random


class AuthManager:
    def __init__(self, proxy=None):
        """
        Initialize Authentication Manager

        Args:
            proxy (dict): Optional proxy configuration {'server': 'host:port', 'username': 'user', 'password': 'pass'}
        """
        self.proxy = proxy
        self.bearer_token = None
        self.cookies = None
        self.token_expiry = None
        self.user_agent = UserAgent()

    async def _human_like_delay(self, min_sec=1, max_sec=3):
        """Simulate human-like delays"""
        await asyncio.sleep(random.uniform(min_sec, max_sec))

    async def _setup_browser(self, playwright):
        """
        Setup stealth browser with anti-detection measures
        """
        browser_args = [
            '--disable-blink-features=AutomationControlled',
            '--disable-dev-shm-usage',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-web-security',
            '--disable-features=IsolateOrigins,site-per-process'
        ]

        launch_options = {
            'headless': True,
            'args': browser_args
        }

        if self.proxy:
            launch_options['proxy'] = self.proxy

        browser = await playwright.chromium.launch(**launch_options)

        # Create context with realistic viewport and user agent
        context_options = {
            'viewport': {'width': 1920, 'height': 1080},
            'user_agent': self.user_agent.random,
            'locale': 'en-IN',
            'timezone_id': 'Asia/Kolkata',
            'permissions': ['geolocation'],
            'geolocation': {'latitude': 28.7041, 'longitude': 77.1025},  # Delhi coordinates
        }

        context = await browser.new_context(**context_options)

        # Add stealth scripts
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });

            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });

            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-IN', 'en-US', 'en']
            });

            window.chrome = {
                runtime: {}
            };
        """)

        return browser, context

    async def _intercept_auth_requests(self, page):
        """
        Intercept network requests to capture Bearer token
        """
        captured_token = None
        captured_cookies = None

        async def handle_request(request):
            nonlocal captured_token
            headers = request.headers

            # Look for Authorization header with Bearer token
            if 'authorization' in headers:
                auth_header = headers['authorization']
                if auth_header.startswith('Bearer '):
                    captured_token = auth_header.replace('Bearer ', '')
                    print(f"✓ Bearer token captured: {captured_token[:50]}...")

        page.on('request', handle_request)

        return lambda: (captured_token, captured_cookies)

    async def generate_token(self):
        """
        Main method to generate Bearer token and cookies

        Returns:
            dict: {'bearer_token': str, 'cookies': list, 'expiry': datetime}
        """
        print("🔐 Starting authentication process...")

        async with async_playwright() as playwright:
            browser, context = await self._setup_browser(playwright)
            page = await context.new_page()

            # Setup request interception
            get_captured_data = await self._intercept_auth_requests(page)

            try:
                # Navigate to Meesho homepage
                print("📡 Navigating to Meesho...")
                await page.goto('https://www.meesho.com/', wait_until='networkidle', timeout=60000)
                await self._human_like_delay(2, 4)

                # Simulate human behavior - scroll down
                print("🖱️  Simulating human behavior...")
                for _ in range(3):
                    await page.evaluate('window.scrollBy(0, window.innerHeight / 3)')
                    await self._human_like_delay(1, 2)

                # Navigate to a category page to trigger API calls
                print("📂 Navigating to category page...")
                await page.goto('https://www.meesho.com/sarees/pl/3s0', wait_until='networkidle', timeout=60000)
                await self._human_like_delay(3, 5)

                # Scroll to trigger more API calls
                for _ in range(2):
                    await page.evaluate('window.scrollBy(0, window.innerHeight / 2)')
                    await self._human_like_delay(1, 2)

                # Get captured data
                captured_token, _ = get_captured_data()
                captured_cookies = await context.cookies()

                if captured_token:
                    self.bearer_token = captured_token
                    self.cookies = captured_cookies
                    self.token_expiry = datetime.now() + timedelta(hours=5)

                    print(f"✅ Authentication successful!")
                    print(f"   Token expiry: {self.token_expiry}")
                    print(f"   Cookies captured: {len(captured_cookies)}")

                    return {
                        'bearer_token': self.bearer_token,
                        'cookies': self.cookies,
                        'expiry': self.token_expiry,
                        'user_agent': context._options['user_agent']
                    }
                else:
                    print("❌ Failed to capture Bearer token")
                    return None

            except Exception as e:
                print(f"❌ Authentication error: {e}")
                return None

            finally:
                await browser.close()

    def is_token_valid(self):
        """
        Check if current token is still valid

        Returns:
            bool: True if token exists and not expired
        """
        if not self.bearer_token or not self.token_expiry:
            return False

        return datetime.now() < self.token_expiry

    async def get_valid_token(self):
        """
        Get valid token, refresh if necessary

        Returns:
            dict: Authentication data with token and cookies
        """
        if self.is_token_valid():
            print("✓ Using cached token")
            return {
                'bearer_token': self.bearer_token,
                'cookies': self.cookies,
                'expiry': self.token_expiry
            }

        print("⟳ Token expired or missing, generating new token...")
        return await self.generate_token()

    def get_auth_headers(self):
        """
        Get headers dictionary for API requests

        Returns:
            dict: Headers with Bearer token
        """
        if not self.bearer_token:
            raise ValueError("No bearer token available. Call generate_token() first.")

        return {
            'Authorization': f'Bearer {self.bearer_token}',
            'Accept': 'application/json',
            'Accept-Language': 'en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7',
            'Origin': 'https://www.meesho.com',
            'Referer': 'https://www.meesho.com/',
            'User-Agent': self.user_agent.random
        }

    def save_auth_data(self, filepath='auth_data.json'):
        """
        Save authentication data to file

        Args:
            filepath (str): Path to save file
        """
        if not self.bearer_token:
            print("No authentication data to save")
            return

        data = {
            'bearer_token': self.bearer_token,
            'cookies': self.cookies,
            'expiry': self.token_expiry.isoformat() if self.token_expiry else None
        }

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)

        print(f"✓ Auth data saved to {filepath}")

    def load_auth_data(self, filepath='auth_data.json'):
        """
        Load authentication data from file

        Args:
            filepath (str): Path to load file

        Returns:
            bool: True if data loaded and valid
        """
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            self.bearer_token = data['bearer_token']
            self.cookies = data['cookies']
            self.token_expiry = datetime.fromisoformat(data['expiry']) if data['expiry'] else None

            if self.is_token_valid():
                print(f"✓ Auth data loaded from {filepath}")
                return True
            else:
                print("⚠ Loaded token is expired")
                return False

        except FileNotFoundError:
            print(f"Auth data file not found: {filepath}")
            return False
        except Exception as e:
            print(f"Error loading auth data: {e}")
            return False


async def main():
    """
    Test the authentication manager
    """
    print("=" * 60)
    print("MEESHO AUTHENTICATION MANAGER - TEST")
    print("=" * 60)

    # Initialize auth manager (optionally with proxy)
    auth = AuthManager()

    # Generate token
    auth_data = await auth.generate_token()

    if auth_data:
        print("\n" + "=" * 60)
        print("AUTHENTICATION DATA:")
        print("=" * 60)
        print(f"Bearer Token: {auth_data['bearer_token'][:100]}...")
        print(f"Expiry: {auth_data['expiry']}")
        print(f"Cookies: {len(auth_data['cookies'])} captured")

        # Save for later use
        auth.save_auth_data()

        # Test headers
        print("\n" + "=" * 60)
        print("SAMPLE REQUEST HEADERS:")
        print("=" * 60)
        headers = auth.get_auth_headers()
        for key, value in headers.items():
            print(f"{key}: {value[:80]}...")
    else:
        print("\n❌ Authentication failed")


if __name__ == '__main__':
    asyncio.run(main())
