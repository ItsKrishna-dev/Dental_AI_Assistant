"""
Validate complete setup before first run
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config.settings import settings
from src.utils.logger import logger


def check_environment_variables():
    """Check if all required environment variables are set"""
    logger.info("Checking environment variables...")
    
    required = {
        "DISCORD_BOT_TOKEN": settings.DISCORD_BOT_TOKEN,
        "GROQ_API_KEY": settings.GROQ_API_KEY,
    }
    
    missing = []
    for key, value in required.items():
        if not value:
            missing.append(key)
            logger.error(f"❌ Missing: {key}")
        else:
            logger.info(f"✅ Found: {key}")
    
    return len(missing) == 0


def check_directories():
    """Check if all required directories exist"""
    logger.info("Checking directories...")
    
    directories = [
        settings.CHROMA_PERSIST_DIR,
        settings.KNOWLEDGE_BASE_DIR,
        settings.LOGS_DIR,
        Path("data/database"),
    ]
    
    all_exist = True
    for directory in directories:
        if directory.exists():
            logger.info(f"✅ Directory exists: {directory}")
        else:
            logger.warning(f"⚠️ Creating directory: {directory}")
            directory.mkdir(parents=True, exist_ok=True)
            all_exist = False
    
    return True  # We create them if they don't exist


def check_dependencies() -> bool:
    """Check if required Python packages are installed"""
    logger.info("Checking Python dependencies...")
    
    required_packages = {
        "discord": "discord.py",
        "langchain": "langchain",
        "langchain_groq": "langchain-groq",
        "chromadb": "chromadb",
        "sentence_transformers": "sentence-transformers",
        "sqlalchemy": "sqlalchemy",
        "dotenv": "python-dotenv",
        "pypdf": "pypdf",
    }
    
    missing = []
    for module_name, package_name in required_packages.items():
        try:
            # Special handling for sentence_transformers
            if module_name == "sentence_transformers":
                try:
                    import sentence_transformers
                    logger.info(f"✅ {module_name} installed")
                except ImportError as e:
                    logger.error(f"❌ {module_name} NOT installed: {e}")
                    missing.append(package_name)
            else:
                __import__(module_name)
                logger.info(f"✅ {module_name} installed")
        except ImportError:
            logger.error(f"❌ {module_name} NOT installed")
            missing.append(package_name)
    
    if missing:
        logger.error(f"Missing packages: {', '.join(missing)}")
        logger.info("Run: pip install -r requirements.txt")
        return False
    
    return True



def main():
    """Run all validation checks"""
    logger.info("=" * 60)
    logger.info("SETUP VALIDATION")
    logger.info("=" * 60)
    
    checks = {
        "Environment Variables": check_environment_variables(),
        "Directories": check_directories(),
        "Dependencies": check_dependencies(),
    }
    
    logger.info("=" * 60)
    logger.info("VALIDATION RESULTS")
    logger.info("=" * 60)
    
    for check_name, passed in checks.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        logger.info(f"{check_name}: {status}")
    
    all_passed = all(checks.values())
    
    logger.info("=" * 60)
    if all_passed:
        logger.info("✅ Setup validation complete!")
        logger.info("\nNext steps:")
        logger.info("1. Run: python scripts/init_knowledge_base.py")
        logger.info("2. Run: python scripts/test_bot.py")
        logger.info("3. Start bot: python src/main.py")
    else:
        logger.error("❌ Setup validation failed!")
        logger.info("Please fix the issues above before continuing.")
    logger.info("=" * 60)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
    