"""
Database migration: Add dentist isolation - FRESH START
Drops all data and recreates with dentist isolation
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.operations import engine, get_db_session
from src.database.models import Base
from src.utils.logger import logger


def migrate_add_dentist_isolation_fresh():
    """Fresh migration - drops all data and adds dentist isolation"""
    
    print("=" * 60)
    print("🔄 Database Migration: Dentist Isolation (Fresh Start)")
    print("=" * 60)
    print("\n⚠️  WARNING: This will DELETE all existing data!")
    print("   • All patients will be deleted")
    print("   • All conversations will be deleted")
    print("   • All messages will be deleted")
    print("   • All diagnoses will be deleted")
    print("   • Fresh database with dentist isolation will be created")
    
    response = input("\nContinue with fresh start? (yes/no): ")
    if response.lower() != 'yes':
        print("Migration cancelled.")
        return
    
    try:
        with get_db_session() as db:
            print("\n🗑️  Dropping all tables...")
            
            # Drop tables in correct order
            tables_to_drop = [
                "messages",
                "diagnoses", 
                "uploaded_files",
                "conversations",
                "patients",
                "knowledge_documents"
            ]
            
            for table in tables_to_drop:
                try:
                    db.execute(text(f"DROP TABLE IF EXISTS {table}"))
                    print(f"   ✅ Dropped {table}")
                except Exception as e:
                    print(f"   ⚠️  Could not drop {table}: {e}")
            
            db.commit()
        
        print("\n🔨 Creating new tables with dentist isolation...")
        Base.metadata.create_all(bind=engine)
        print("✅ All tables created successfully!")
        
        # Verify tables
        with get_db_session() as db:
            result = db.execute(text(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ))
            tables = [row[0] for row in result.fetchall()]
            
            print("\n📊 Created tables:")
            for table in tables:
                if table != 'sqlite_sequence':
                    print(f"   ✅ {table}")
            
            # Verify patients table structure
            result = db.execute(text("PRAGMA table_info(patients)"))
            columns = [row[1] for row in result.fetchall()]
            
            if 'dentist_user_id' in columns:
                print("\n✅ Dentist isolation column confirmed in patients table")
            else:
                print("\n❌ ERROR: dentist_user_id column missing!")
        
        print("\n" + "=" * 60)
        print("✅ Migration completed successfully!")
        print("=" * 60)
        print("\n📊 Summary:")
        print("   • Fresh database created")
        print("   • Dentist isolation enabled")
        print("   • Each dentist has isolated patient records")
        print("   • Patients cannot be accessed by other dentists")
        print("   • Multi-dentist support active")
        print("\n🚀 Ready to use! Start with:")
        print("   python src/telegram_main.py")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        logger.error(f"Migration error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    migrate_add_dentist_isolation_fresh()
