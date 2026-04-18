"""
Clear all data from database (keep structure)
Useful for fresh testing without recreating tables
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.operations import engine, get_db_session
from src.utils.logger import logger


def clear_all_data():
    """Delete all data from all tables (keep table structure)"""
    
    print("=" * 60)
    print("🧹 Clear All Data (Keep Database Structure)")
    print("=" * 60)
    print("\n⚠️  WARNING: This will DELETE all data!")
    print("   • All patients")
    print("   • All conversations")
    print("   • All messages")
    print("   • All diagnoses")
    print("   • All uploaded file records")
    print("   • Database structure will remain")
    
    response = input("\nContinue? (yes/no): ")
    if response.lower() != 'yes':
        print("Operation cancelled.")
        return
    
    try:
        with get_db_session() as db:
            print("\n🗑️  Clearing all data...")
            
            # Delete in correct order (respecting foreign keys)
            tables_to_clear = [
                "messages",
                "diagnoses", 
                "uploaded_files",
                "conversations",
                "patients"
            ]
            
            total_deleted = 0
            for table in tables_to_clear:
                result = db.execute(text(f"DELETE FROM {table}"))
                count = result.rowcount
                total_deleted += count
                print(f"   ✅ Cleared {table}: {count} rows deleted")
            
            # Reset auto-increment counters (only if table exists)
            try:
                # Check if sqlite_sequence exists
                check_result = db.execute(text(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
                ))
                if check_result.fetchone():
                    db.execute(text("DELETE FROM sqlite_sequence"))
                    print("   ✅ Reset auto-increment counters")
                else:
                    print("   ℹ️  No auto-increment counters to reset")
            except Exception as e:
                print(f"   ⚠️  Could not reset auto-increment: {e}")
            
            db.commit()
        
        print("\n" + "=" * 60)
        print("✅ All data cleared successfully!")
        print("=" * 60)
        print(f"\n📊 Result:")
        print(f"   • Total rows deleted: {total_deleted}")
        print(f"   • All tables empty")
        print(f"   • Database structure intact")
        print(f"   • Ready for fresh testing")
        print("\n🚀 Start bot: python src/telegram_main.py")
        
    except Exception as e:
        print(f"\n❌ Failed to clear data: {e}")
        logger.error(f"Clear data error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    clear_all_data()
