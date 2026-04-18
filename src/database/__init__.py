"""
Database package initialization
Automatically loads MongoDB or SQLite based on settings
"""

from src.config.settings import settings
from src.utils.logger import logger

# ============================================================================
# SMART DATABASE SELECTION
# ============================================================================

if settings.DATABASE_TYPE == "mongodb":
    logger.info("🔄 Loading MongoDB database operations...")
    
    from src.database.mongodb_operations import (
        get_db_session,
        init_database,
        patient_manager,
        conversation_manager,
        diagnosis_manager,
        file_manager,
        feedback_manager,
        PatientManager,
        ConversationManager,
        DiagnosisManager,
        FileManager,
        FeedbackManager,
        mongo_connection
    )
    
    # MongoDB doesn't use these, but export for compatibility
    engine = None
    SessionLocal = None
    Base = None
    
    logger.info("✅ MongoDB operations loaded")

else:  # SQLite (legacy/fallback)
    logger.info("🔄 Loading SQLite database operations...")
    
    from src.database.models import Base
    from src.database.operations import (
        engine,
        SessionLocal,
        get_db_session,
        init_database,
        patient_manager,
        conversation_manager,
        diagnosis_manager,
        file_manager,
        PatientManager,
        ConversationManager,
        DiagnosisManager,
        FileManager
    )
    
    logger.info("✅ SQLite operations loaded")


# Initialize database on import
def initialize():
    """Initialize database tables/collections"""
    try:
        if settings.DATABASE_TYPE == "mongodb":
            mongo_connection.connect()
            logger.info("✅ MongoDB initialized")
        else:
            Base.metadata.create_all(bind=engine)
            logger.info("✅ SQLite tables initialized")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")


__all__ = [
    'Base',
    'engine',
    'SessionLocal',
    'get_db_session',
    'init_database',
    'initialize',
    'patient_manager',
    'conversation_manager',
    'diagnosis_manager',
    'file_manager',
    'PatientManager',
    'PatientManager',
    'ConversationManager',
    'DiagnosisManager',
    'FileManager',
    'FeedbackManager'
]
