"""
Meesho Core API Scraper
Handles API emulation, pagination, and product extraction
Critical: Always uses price_asc sorting for deterministic traversal
"""

import requests
import time
import random
from typing import List, Dict, Optional
from datetime import datetime
from tenacity import retry, stop_after_attempt, wait_exponential
import json


class MeeshoScraper:
    def __init__(self, auth_manager, proxy_manager=None):
        """
        Initialize Meesho Scraper

        Args:
            auth_manager: AuthManager instance with valid token
            proxy_manager: Optional ProxyManager instance
        """
        self.auth_manager = auth_manager
        self.proxy_manager = proxy_manager
        self.base_url = 'https://www.meesho.com'
        self.api_base = 'https://www.meesho.com/api/v1'
        self.session = requests.Session()
        self.scraped_product_ids = set()

    def _get_headers(self) -> Dict:
        """
        Get request headers with auth token

        Returns:
            dict: Headers for API requests
        """
        headers = self.auth_manager.get_auth_headers()
        headers.update({
            'Accept': 'application/json, text/plain, */*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Accept-Language': 'en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7',
            'Connection': 'keep-alive',
            'DNT': '1',
            'Host': 'www.meesho.com',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
        })
        return headers

    def _get_proxy(self) -> Optional[Dict]:
        """
        Get proxy for request

        Returns:
            dict: Proxy configuration for requests library
        """
        if not self.proxy_manager:
            return None

        proxy_config = self.proxy_manager.get_proxy()
        if proxy_config:
            return self.proxy_manager.get_requests_proxy_dict(proxy_config)
        return None

    def _human_delay(self, min_sec=2, max_sec=5):
        """
        Simulate human-like delays between requests

        Args:
            min_sec (int): Minimum delay in seconds
            max_sec (int): Maximum delay in seconds
        """
        time.sleep(random.uniform(min_sec, max_sec))

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def _make_request(self, url: str, params: Dict = None) -> Optional[Dict]:
        """
        Make API request with retry logic

        Args:
            url (str): API endpoint URL
            params (dict): Query parameters

        Returns:
            dict: JSON response or None on failure
        """
        try:
            proxy = self._get_proxy()
            headers = self._get_headers()

            start_time = time.time()
            response = self.session.get(
                url,
                headers=headers,
                params=params,
                proxies=proxy,
                timeout=30
            )
            response_time = time.time() - start_time

            # Update proxy stats if using proxy
            if proxy and self.proxy_manager and 'http' in proxy:
                proxy_server = proxy['http']
                if response.status_code == 200:
                    self.proxy_manager.mark_proxy_success(proxy_server, response_time)

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 401:
                print("⚠ Authentication failed, token may be expired")
                return None
            elif response.status_code == 429:
                print("⚠ Rate limited, backing off...")
                self._human_delay(10, 20)
                raise Exception("Rate limited")
            else:
                print(f"⚠ Request failed with status {response.status_code}")
                return None

        except requests.exceptions.Timeout:
            print("⚠ Request timeout")
            if proxy and self.proxy_manager:
                self.proxy_manager.mark_proxy_failed(proxy['http'])
            raise
        except requests.exceptions.RequestException as e:
            print(f"⚠ Request error: {e}")
            if proxy and self.proxy_manager:
                self.proxy_manager.mark_proxy_failed(proxy['http'])
            raise
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            raise

    def _extract_product_data(self, product_raw: Dict) -> Dict:
        """
        Extract structured product data from raw API response

        Args:
            product_raw (dict): Raw product data from API

        Returns:
            dict: Structured product data with 23+ fields
        """
        try:
            # Basic fields
            product_data = {
                'product_id': product_raw.get('id', ''),
                'product_name': product_raw.get('name', ''),
                'product_url': f"{self.base_url}/{product_raw.get('slug', '')}",

                # Category fields
                'category_l1': product_raw.get('category', {}).get('name', ''),
                'category_l2': product_raw.get('subcategory', {}).get('name', ''),
                'category_id': product_raw.get('category', {}).get('id', ''),

                # Brand
                'brand_name': product_raw.get('brand', {}).get('name', ''),

                # Pricing
                'current_price': product_raw.get('price', {}).get('discounted_price', 0),
                'mrp': product_raw.get('price', {}).get('mrp', 0),
                'discount_percentage': product_raw.get('price', {}).get('discount_percent', 0),

                # Ratings & Reviews
                'rating': product_raw.get('rating', 0),
                'review_count': product_raw.get('review_count', 0),
                'rating_count': product_raw.get('rating_count', 0),

                # Seller information
                'seller_name': product_raw.get('supplier', {}).get('name', ''),
                'seller_id': product_raw.get('supplier', {}).get('id', ''),
                'supplier_rating': product_raw.get('supplier', {}).get('rating', 0),

                # Images
                'image_url': product_raw.get('images', [{}])[0].get('url', '') if product_raw.get('images') else '',
                'images': json.dumps([img.get('url', '') for img in product_raw.get('images', [])]),

                # Shipping
                'free_delivery': product_raw.get('free_delivery', False),
                'shipping_charges': product_raw.get('shipping', {}).get('charges', 0),
                'delivery_time': product_raw.get('delivery', {}).get('time', ''),

                # Stock & Availability
                'in_stock': product_raw.get('in_stock', True),
                'stock_count': product_raw.get('stock_count', 0),

                # Variants (colors, sizes, etc.)
                'variants': json.dumps(product_raw.get('variants', [])),
                'variant_count': len(product_raw.get('variants', [])),

                # Additional metadata
                'product_code': product_raw.get('product_code', ''),
                'is_codavailable': product_raw.get('cod_available', False),
                'return_policy': product_raw.get('return_policy', ''),

                # Scraping metadata
                'scraped_at': datetime.now().isoformat(),
                'raw_data': json.dumps(product_raw)  # Keep full raw data for reference
            }

            return product_data

        except Exception as e:
            print(f"⚠ Error extracting product data: {e}")
            return None

    def scrape_category(self, category_id: str, category_name: str, max_pages: Optional[int] = None) -> List[Dict]:
        """
        Scrape all products from a category using API emulation

        Args:
            category_id (str): Category ID (e.g., '3s0' for Sarees)
            category_name (str): Category name for logging
            max_pages (int): Optional limit on number of pages to scrape

        Returns:
            list: List of structured product dictionaries
        """
        print(f"\n{'='*60}")
        print(f"Scraping Category: {category_name} (ID: {category_id})")
        print(f"{'='*60}")

        products = []
        page = 0
        has_more = True

        # API endpoint pattern (may need adjustment based on actual Meesho API)
        # This is a generic pattern - you'll need to verify the actual endpoint
        api_endpoint = f"{self.base_url}/api/v1/products"

        while has_more:
            if max_pages and page >= max_pages:
                print(f"✓ Reached max pages limit: {max_pages}")
                break

            page += 1
            print(f"\n--- Page {page} ---")

            # Critical: Use price_asc for deterministic sorting
            params = {
                'category': category_id,
                'page': page,
                'sort': 'price_asc',  # Mandatory for deterministic traversal
                'limit': 50  # Adjust based on API limits
            }

            try:
                response_data = self._make_request(api_endpoint, params)

                if not response_data:
                    print(f"⚠ No response data for page {page}")
                    break

                # Extract products from response
                # Note: The exact response structure may vary - adjust as needed
                page_products = response_data.get('products', [])

                if not page_products:
                    print(f"✓ No more products found, category complete")
                    has_more = False
                    break

                # Process each product
                new_products = 0
                for product_raw in page_products:
                    product_id = product_raw.get('id', '')

                    # Deduplication check
                    if product_id in self.scraped_product_ids:
                        continue

                    # Extract structured data
                    product_data = self._extract_product_data(product_raw)

                    if product_data:
                        products.append(product_data)
                        self.scraped_product_ids.add(product_id)
                        new_products += 1

                print(f"✓ Extracted {new_products} new products (Total: {len(products)})")

                # Check if more pages available
                total_products = response_data.get('total', 0)
                if len(products) >= total_products:
                    print(f"✓ Reached total products: {total_products}")
                    has_more = False

                # Human-like delay between pages
                self._human_delay(2, 5)

            except Exception as e:
                print(f"❌ Error on page {page}: {e}")
                # Continue to next page or break based on error type
                if "Rate limited" in str(e):
                    print("⚠ Rate limited, pausing scraping...")
                    self._human_delay(30, 60)
                else:
                    break

        print(f"\n{'='*60}")
        print(f"Category Complete: {category_name}")
        print(f"Total Products: {len(products)}")
        print(f"{'='*60}")

        return products

    def scrape_product_details(self, product_id: str) -> Optional[Dict]:
        """
        Scrape detailed information for a specific product

        Args:
            product_id (str): Product ID

        Returns:
            dict: Detailed product information
        """
        print(f"Fetching details for product: {product_id}")

        api_endpoint = f"{self.api_base}/product/{product_id}"

        try:
            response_data = self._make_request(api_endpoint)

            if response_data:
                product_data = self._extract_product_data(response_data)
                return product_data
            else:
                return None

        except Exception as e:
            print(f"❌ Error fetching product details: {e}")
            return None

    def get_category_stats(self, category_id: str) -> Optional[Dict]:
        """
        Get statistics for a category (total products, price range, etc.)

        Args:
            category_id (str): Category ID

        Returns:
            dict: Category statistics
        """
        api_endpoint = f"{self.base_url}/api/v1/category/{category_id}/stats"

        try:
            response_data = self._make_request(api_endpoint)
            return response_data
        except Exception as e:
            print(f"⚠ Error fetching category stats: {e}")
            return None

    def save_products_to_json(self, products: List[Dict], filename: str):
        """
        Save scraped products to JSON file

        Args:
            products (list): List of product dictionaries
            filename (str): Output filename
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(products, f, indent=2, ensure_ascii=False)
            print(f"✓ Saved {len(products)} products to {filename}")
        except Exception as e:
            print(f"❌ Error saving to JSON: {e}")

    def reset_scraped_ids(self):
        """
        Reset the set of scraped product IDs
        """
        self.scraped_product_ids.clear()
        print("✓ Reset scraped product IDs")


def main():
    """
    Test the scraper
    """
    import asyncio
    from auth_manager import AuthManager
    from proxy_manager import ProxyManager

    print("=" * 60)
    print("MEESHO SCRAPER - TEST")
    print("=" * 60)

    async def run_test():
        # Initialize auth manager
        print("\n1. Initializing authentication...")
        auth = AuthManager()
        auth_data = await auth.generate_token()

        if not auth_data:
            print("❌ Authentication failed")
            return

        # Initialize proxy manager (optional)
        print("\n2. Initializing proxy manager...")
        proxy_mgr = ProxyManager()

        # Initialize scraper
        print("\n3. Initializing scraper...")
        scraper = MeeshoScraper(auth, proxy_mgr)

        # Test scraping a category (Sarees as example)
        print("\n4. Testing category scraping...")
        products = scraper.scrape_category('3s0', 'Sarees', max_pages=2)

        # Save results
        if products:
            scraper.save_products_to_json(products, 'test_products.json')
            print(f"\n✅ Test complete! Scraped {len(products)} products")

            # Show sample product
            print("\n--- Sample Product ---")
            sample = products[0]
            print(f"Name: {sample['product_name']}")
            print(f"Price: ₹{sample['current_price']}")
            print(f"Category: {sample['category_l1']}")
            print(f"Rating: {sample['rating']}")
        else:
            print("\n⚠ No products scraped")

    asyncio.run(run_test())


if __name__ == '__main__':
    main()
