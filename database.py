"""
Database Layer for Meesho Scraper
Supports PostgreSQL and MySQL with idempotent operations
Handles product storage, deduplication, and retrieval
"""

from sqlalchemy import create_engine, Column, String, Integer, Float, Boolean, DateTime, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.mysql import insert as mysql_insert
from datetime import datetime
import json
import os
from typing import List, Dict, Optional

Base = declarative_base()


class Product(Base):
    """
    Product model with 23+ fields
    """
    __tablename__ = 'meesho_products'

    # Primary key
    product_id = Column(String(100), primary_key=True, index=True)

    # Basic information
    product_name = Column(String(500), nullable=False)
    product_url = Column(Text)
    product_code = Column(String(100))

    # Category fields
    category_l1 = Column(String(200), index=True)
    category_l2 = Column(String(200), index=True)
    category_id = Column(String(50), index=True)

    # Brand
    brand_name = Column(String(200), index=True)

    # Pricing
    current_price = Column(Float, index=True)
    mrp = Column(Float)
    discount_percentage = Column(Float)

    # Ratings & Reviews
    rating = Column(Float, index=True)
    review_count = Column(Integer)
    rating_count = Column(Integer)

    # Seller information
    seller_name = Column(String(200), index=True)
    seller_id = Column(String(100), index=True)
    supplier_rating = Column(Float)

    # Images
    image_url = Column(Text)
    images = Column(JSON)  # Array of image URLs

    # Shipping
    free_delivery = Column(Boolean, default=False, index=True)
    shipping_charges = Column(Float)
    delivery_time = Column(String(100))

    # Stock & Availability
    in_stock = Column(Boolean, default=True, index=True)
    stock_count = Column(Integer)

    # Variants
    variants = Column(JSON)  # Structured variant data
    variant_count = Column(Integer)

    # Additional metadata
    is_codavailable = Column(Boolean, default=False)
    return_policy = Column(Text)

    # Scraping metadata
    scraped_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    raw_data = Column(JSON)  # Full raw API response


class CategoryStats(Base):
    """
    Category-level statistics
    """
    __tablename__ = 'category_stats'

    category_id = Column(String(50), primary_key=True)
    category_name = Column(String(200), nullable=False)
    total_products = Column(Integer, default=0)
    last_scraped = Column(DateTime)
    scraping_status = Column(String(50))  # 'pending', 'in_progress', 'completed', 'failed'
    error_message = Column(Text)


class DatabaseManager:
    def __init__(self, db_url: str = None):
        """
        Initialize Database Manager

        Args:
            db_url (str): SQLAlchemy database URL
                         PostgreSQL: postgresql://user:pass@host:port/dbname
                         MySQL: mysql+pymysql://user:pass@host:port/dbname
                         SQLite (testing): sqlite:///meesho.db
        """
        if db_url is None:
            # Default to environment variable or SQLite for testing
            db_url = os.getenv('DATABASE_URL', 'sqlite:///meesho.db')

        self.db_url = db_url
        self.engine = create_engine(db_url, echo=False, pool_pre_ping=True)
        self.Session = sessionmaker(bind=self.engine)
        self.db_type = self._detect_db_type()

        print(f"✓ Database connected: {self.db_type}")

    def _detect_db_type(self) -> str:
        """
        Detect database type from URL

        Returns:
            str: 'postgresql', 'mysql', or 'sqlite'
        """
        if 'postgresql' in self.db_url:
            return 'postgresql'
        elif 'mysql' in self.db_url:
            return 'mysql'
        else:
            return 'sqlite'

    def create_tables(self):
        """
        Create all tables if they don't exist
        """
        Base.metadata.create_all(self.engine)
        print("✓ Database tables created/verified")

    def drop_tables(self):
        """
        Drop all tables (use with caution!)
        """
        Base.metadata.drop_all(self.engine)
        print("⚠ All tables dropped")

    def insert_product(self, product_data: Dict) -> bool:
        """
        Insert a single product with conflict handling (upsert)

        Args:
            product_data (dict): Product data dictionary

        Returns:
            bool: True if successful
        """
        session = self.Session()
        try:
            # Convert string JSON fields back to dict/list if needed
            if isinstance(product_data.get('images'), str):
                try:
                    product_data['images'] = json.loads(product_data['images'])
                except:
                    pass

            if isinstance(product_data.get('variants'), str):
                try:
                    product_data['variants'] = json.loads(product_data['variants'])
                except:
                    pass

            if isinstance(product_data.get('raw_data'), str):
                try:
                    product_data['raw_data'] = json.loads(product_data['raw_data'])
                except:
                    pass

            # Create product instance
            product = Product(**product_data)

            # Upsert behavior (insert or update on conflict)
            session.merge(product)
            session.commit()
            return True

        except Exception as e:
            session.rollback()
            print(f"❌ Error inserting product: {e}")
            return False
        finally:
            session.close()

    def insert_products_bulk(self, products: List[Dict]) -> int:
        """
        Bulk insert products with conflict handling

        Args:
            products (list): List of product dictionaries

        Returns:
            int: Number of products inserted/updated
        """
        if not products:
            return 0

        session = self.Session()
        inserted_count = 0

        try:
            for product_data in products:
                # Convert string JSON fields
                if isinstance(product_data.get('images'), str):
                    try:
                        product_data['images'] = json.loads(product_data['images'])
                    except:
                        pass

                if isinstance(product_data.get('variants'), str):
                    try:
                        product_data['variants'] = json.loads(product_data['variants'])
                    except:
                        pass

                if isinstance(product_data.get('raw_data'), str):
                    try:
                        product_data['raw_data'] = json.loads(product_data['raw_data'])
                    except:
                        pass

                # Use merge for upsert behavior
                product = Product(**product_data)
                session.merge(product)
                inserted_count += 1

            session.commit()
            print(f"✓ Bulk inserted/updated {inserted_count} products")
            return inserted_count

        except Exception as e:
            session.rollback()
            print(f"❌ Error in bulk insert: {e}")
            return inserted_count
        finally:
            session.close()

    def get_product(self, product_id: str) -> Optional[Dict]:
        """
        Retrieve a product by ID

        Args:
            product_id (str): Product ID

        Returns:
            dict: Product data or None
        """
        session = self.Session()
        try:
            product = session.query(Product).filter(Product.product_id == product_id).first()
            if product:
                return self._product_to_dict(product)
            return None
        finally:
            session.close()

    def get_products_by_category(self, category_id: str, limit: int = 100) -> List[Dict]:
        """
        Get products by category

        Args:
            category_id (str): Category ID
            limit (int): Maximum number of products to return

        Returns:
            list: List of product dictionaries
        """
        session = self.Session()
        try:
            products = session.query(Product).filter(
                Product.category_id == category_id
            ).limit(limit).all()

            return [self._product_to_dict(p) for p in products]
        finally:
            session.close()

    def get_products_by_price_range(self, min_price: float, max_price: float, limit: int = 100) -> List[Dict]:
        """
        Get products within a price range

        Args:
            min_price (float): Minimum price
            max_price (float): Maximum price
            limit (int): Maximum number of products

        Returns:
            list: List of product dictionaries
        """
        session = self.Session()
        try:
            products = session.query(Product).filter(
                Product.current_price >= min_price,
                Product.current_price <= max_price
            ).limit(limit).all()

            return [self._product_to_dict(p) for p in products]
        finally:
            session.close()

    def search_products(self, search_term: str, limit: int = 100) -> List[Dict]:
        """
        Search products by name

        Args:
            search_term (str): Search term
            limit (int): Maximum results

        Returns:
            list: List of product dictionaries
        """
        session = self.Session()
        try:
            products = session.query(Product).filter(
                Product.product_name.ilike(f'%{search_term}%')
            ).limit(limit).all()

            return [self._product_to_dict(p) for p in products]
        finally:
            session.close()

    def get_total_products(self) -> int:
        """
        Get total number of products in database

        Returns:
            int: Total product count
        """
        session = self.Session()
        try:
            return session.query(Product).count()
        finally:
            session.close()

    def get_category_product_count(self, category_id: str) -> int:
        """
        Get product count for a specific category

        Args:
            category_id (str): Category ID

        Returns:
            int: Product count
        """
        session = self.Session()
        try:
            return session.query(Product).filter(Product.category_id == category_id).count()
        finally:
            session.close()

    def update_category_stats(self, category_id: str, category_name: str, status: str, error: str = None):
        """
        Update category statistics

        Args:
            category_id (str): Category ID
            category_name (str): Category name
            status (str): Scraping status
            error (str): Error message if any
        """
        session = self.Session()
        try:
            product_count = self.get_category_product_count(category_id)

            stats = CategoryStats(
                category_id=category_id,
                category_name=category_name,
                total_products=product_count,
                last_scraped=datetime.utcnow(),
                scraping_status=status,
                error_message=error
            )

            session.merge(stats)
            session.commit()
            print(f"✓ Updated stats for category: {category_name}")

        except Exception as e:
            session.rollback()
            print(f"❌ Error updating category stats: {e}")
        finally:
            session.close()

    def get_all_category_stats(self) -> List[Dict]:
        """
        Get statistics for all categories

        Returns:
            list: List of category statistics
        """
        session = self.Session()
        try:
            stats = session.query(CategoryStats).all()
            return [self._category_stats_to_dict(s) for s in stats]
        finally:
            session.close()

    def _product_to_dict(self, product: Product) -> Dict:
        """
        Convert Product object to dictionary

        Args:
            product (Product): Product instance

        Returns:
            dict: Product dictionary
        """
        return {
            'product_id': product.product_id,
            'product_name': product.product_name,
            'product_url': product.product_url,
            'category_l1': product.category_l1,
            'category_l2': product.category_l2,
            'brand_name': product.brand_name,
            'current_price': product.current_price,
            'mrp': product.mrp,
            'discount_percentage': product.discount_percentage,
            'rating': product.rating,
            'review_count': product.review_count,
            'seller_name': product.seller_name,
            'image_url': product.image_url,
            'in_stock': product.in_stock,
            'free_delivery': product.free_delivery,
            'scraped_at': product.scraped_at.isoformat() if product.scraped_at else None
        }

    def _category_stats_to_dict(self, stats: CategoryStats) -> Dict:
        """
        Convert CategoryStats to dictionary

        Args:
            stats (CategoryStats): CategoryStats instance

        Returns:
            dict: Stats dictionary
        """
        return {
            'category_id': stats.category_id,
            'category_name': stats.category_name,
            'total_products': stats.total_products,
            'last_scraped': stats.last_scraped.isoformat() if stats.last_scraped else None,
            'scraping_status': stats.scraping_status,
            'error_message': stats.error_message
        }

    def export_to_csv(self, output_file: str, category_id: str = None):
        """
        Export products to CSV

        Args:
            output_file (str): Output CSV file path
            category_id (str): Optional category filter
        """
        import csv

        session = self.Session()
        try:
            query = session.query(Product)
            if category_id:
                query = query.filter(Product.category_id == category_id)

            products = query.all()

            if not products:
                print("No products to export")
                return

            # Define fields to export
            fields = [
                'product_id', 'product_name', 'category_l1', 'category_l2',
                'brand_name', 'current_price', 'mrp', 'discount_percentage',
                'rating', 'review_count', 'seller_name', 'in_stock',
                'free_delivery', 'product_url'
            ]

            with open(output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()

                for product in products:
                    row = {field: getattr(product, field) for field in fields}
                    writer.writerow(row)

            print(f"✓ Exported {len(products)} products to {output_file}")

        except Exception as e:
            print(f"❌ Error exporting to CSV: {e}")
        finally:
            session.close()


def main():
    """
    Test the database manager
    """
    print("=" * 60)
    print("MEESHO DATABASE MANAGER - TEST")
    print("=" * 60)

    # Initialize database (SQLite for testing)
    db = DatabaseManager()

    # Create tables
    print("\n1. Creating tables...")
    db.create_tables()

    # Test product insertion
    print("\n2. Testing product insertion...")
    test_product = {
        'product_id': 'TEST001',
        'product_name': 'Test Saree',
        'product_url': 'https://www.meesho.com/test-saree',
        'category_l1': 'Sarees',
        'category_l2': 'Cotton Sarees',
        'category_id': '3s0',
        'brand_name': 'Test Brand',
        'current_price': 499.0,
        'mrp': 999.0,
        'discount_percentage': 50.0,
        'rating': 4.5,
        'review_count': 100,
        'seller_name': 'Test Seller',
        'seller_id': 'SELLER001',
        'image_url': 'https://example.com/image.jpg',
        'images': json.dumps(['https://example.com/image1.jpg', 'https://example.com/image2.jpg']),
        'in_stock': True,
        'free_delivery': True,
        'variants': json.dumps([{'color': 'Red', 'size': 'Free Size'}]),
        'raw_data': json.dumps({'test': 'data'})
    }

    success = db.insert_product(test_product)
    print(f"Insert result: {'✓ Success' if success else '❌ Failed'}")

    # Test retrieval
    print("\n3. Testing product retrieval...")
    retrieved = db.get_product('TEST001')
    if retrieved:
        print(f"✓ Retrieved: {retrieved['product_name']}")

    # Test stats
    print("\n4. Testing statistics...")
    total = db.get_total_products()
    print(f"Total products: {total}")

    # Update category stats
    print("\n5. Testing category stats...")
    db.update_category_stats('3s0', 'Sarees', 'completed')

    stats = db.get_all_category_stats()
    for stat in stats:
        print(f"  {stat['category_name']}: {stat['total_products']} products")

    print("\n✅ Database tests complete!")


if __name__ == '__main__':
    main()
