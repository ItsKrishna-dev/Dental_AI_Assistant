"""
Initialize database tables
Creates all SQLAlchemy models in the database
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database.models import Base
from src.database.operations import engine
from src.config.settings import settings
from src.utils.logger import logger


def init_database():
    """Create all database tables"""
    
    print("=" * 60)
    print("🗄️  Database Initialization")
    print("=" * 60)
    
    print(f"\n📁 Database: {settings.DATABASE_URL}")
    
    try:
        # Create all tables
        print("\n🔨 Creating tables...")
        Base.metadata.create_all(bind=engine)
        
        print("✅ Database tables created successfully!")
        
        # List created tables
        print("\n📋 Created tables:")
        for table_name in Base.metadata.tables.keys():
            print(f"   ✓ {table_name}")
        
        print("\n" + "=" * 60)
        print("✅ Database initialization complete!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Error initializing database: {e}")
        logger.error(f"Database initialization failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    init_database()
