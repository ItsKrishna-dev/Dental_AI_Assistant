"""
Application settings and configuration
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Use Railway's persistent volume if available
if os.getenv("RAILWAY_VOLUME_MOUNT_PATH"):
    DATA_DIR = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH")) / "data"
else:
    DATA_DIR = BASE_DIR / "data"

LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)


class Settings:
    """Application settings"""
    
    # Base paths
    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = DATA_DIR
    LOGS_DIR: Path = LOGS_DIR
    UPLOADS_DIR: Path = DATA_DIR / "uploads"
    
    # Telegram Configuration
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    
    # ============================================================================
    # ADMIN ACCESS CONTROL
    # ============================================================================
    ADMIN_USER_IDS: list = [
        user_id.strip()
        for user_id in os.getenv("ADMIN_USER_IDS", "").split(",")
        if user_id.strip()
    ]
    REQUIRE_ADMIN_APPROVAL: bool = os.getenv("REQUIRE_ADMIN_APPROVAL", "true").lower() == "true"
    AUTO_APPROVE_ADMINS: bool = True
    
    # Groq API Configuration
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
    GROQ_VISION_MODEL: str = os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
    GROQ_TEMPERATURE: float = float(os.getenv("GROQ_TEMPERATURE", "0.3"))
    GROQ_MAX_TOKENS: int = int(os.getenv("GROQ_MAX_TOKENS", "2048"))
    
    # ============================================================================
    # DATABASE CONFIGURATION - NEW MONGODB SUPPORT
    # ============================================================================
    
    # Database type selection
    DATABASE_TYPE: str = os.getenv("DATABASE_TYPE", "mongodb")  # "sqlite" or "mongodb"
    
    # SQLite Configuration (legacy/fallback)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DATA_DIR}/database/dental_bot.db"
    )
    
    # MongoDB Configuration (NEW)
    MONGODB_URI: str = os.getenv(
        "MONGODB_URI",
        "mongodb://localhost:27017/"  # Default local
    )
    MONGODB_DATABASE: str = os.getenv("MONGODB_DATABASE", "dental_ai")
    
    # MongoDB Collections (same names as SQLAlchemy tables for consistency)
    MONGO_COLLECTION_PATIENTS: str = "patients"
    MONGO_COLLECTION_CONVERSATIONS: str = "conversations"
    MONGO_COLLECTION_MESSAGES: str = "messages"
    MONGO_COLLECTION_DIAGNOSES: str = "diagnoses"
    MONGO_COLLECTION_FILES: str = "uploaded_files"
    MONGO_COLLECTION_ACCESS: str = "user_access_requests"
    MONGO_COLLECTION_KNOWLEDGE: str = "knowledge_documents"
    
    # ============================================================================
    
    # Qdrant Cloud Configuration
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    QDRANT_COLLECTION_NAME: str = os.getenv("QDRANT_COLLECTION_NAME", "dental_knowledge")
    QDRANT_PREFER_GRPC: bool = os.getenv("QDRANT_PREFER_GRPC", "true").lower() == "true"
    
    # Knowledge Base
    KNOWLEDGE_BASE_DIR: Path = DATA_DIR / "knowledge_base"
    
    # Bot Configuration
    MAX_CONTEXT_LENGTH: int = int(os.getenv("MAX_CONTEXT_LENGTH", "10"))
    RESPONSE_TIMEOUT: int = int(os.getenv("RESPONSE_TIMEOUT", "30"))
    
    # File Upload
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: Path = LOGS_DIR / "bot.log"
    
    # Timezone
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")
    
    # Create necessary directories
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_BASE_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "database").mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def validate(cls) -> bool:
        """Validate required settings"""
        required = [
            "TELEGRAM_BOT_TOKEN",
            "GROQ_API_KEY",
            "QDRANT_URL",
            "QDRANT_API_KEY"
        ]
        
        missing = [key for key in required if not getattr(cls, key)]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
        # Validate MongoDB URI if using MongoDB
        if cls.DATABASE_TYPE == "mongodb" and not cls.MONGODB_URI:
            raise ValueError("DATABASE_TYPE is 'mongodb' but MONGODB_URI is not configured")
        
        # Validate admin configuration
        if cls.REQUIRE_ADMIN_APPROVAL and not cls.ADMIN_USER_IDS:
            raise ValueError(
                "REQUIRE_ADMIN_APPROVAL is enabled but no ADMIN_USER_IDS configured. "
                "Add ADMIN_USER_IDS to .env (comma-separated Telegram user IDs)"
            )
        
        return True


# Global settings instance
settings = Settings()
