"""
MongoDB database operations - SAME INTERFACE AS SQLite operations.py
Drop-in replacement with identical method signatures
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError
from contextlib import contextmanager
from bson import ObjectId

from src.config.settings import settings
from src.utils.logger import logger


# ============================================================================
# MongoDB Connection Setup
# ============================================================================

class MongoDBConnection:
    """MongoDB connection manager (singleton)"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize connection manager (DON'T connect yet)"""
        if not hasattr(self, '_initialized'):
            self._client = None
            self._db = None
            self._initialized = True
            # ❌ REMOVE THIS LINE:
            # self.connect()  # DON'T connect on import!
    
    def connect(self):
        """Connect to MongoDB (called when first needed)"""
        if self._client is not None:
            return  # Already connected
        
        try:
            from src.config.settings import settings
            
            self._client = MongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
                tls=True,
                tlsAllowInvalidCertificates=False,
                retryWrites=True,
                w='majority'
            )
            
            # Test connection
            self._client.admin.command('ping')
            
            self._db = self._client[settings.MONGODB_DATABASE]
            logger.info(f"✅ Connected to MongoDB: {settings.MONGODB_DATABASE}")
            
            # Create indexes
            self._create_indexes()
            
        except Exception as e:
            logger.error(f"❌ MongoDB connection failed: {e}")
            self._client = None
            self._db = None
            raise
    def _create_indexes(self):
        """Create MongoDB indexes for optimal query performance"""
        try:
            # Drop and recreate composite index with unique constraint
            try:
                self._db.patients.drop_index("dentist_user_id_1_mobile_number_1")
            except:
                pass  # Index doesn't exist, that's fine
            
            # Patients collection indexes
            self._db.patients.create_index([("dentist_user_id", 1)])
            self._db.patients.create_index([("mobile_number", 1)])
            self._db.patients.create_index(
                [("dentist_user_id", 1), ("mobile_number", 1)], 
                unique=True,
                name="dentist_user_id_1_mobile_number_1"
            )
            
            # Conversations collection indexes
            self._db.conversations.create_index([("user_id", 1)])
            self._db.conversations.create_index([("patient_id", 1)])
            self._db.conversations.create_index([("is_active", 1)])
            self._db.conversations.create_index([("user_id", 1), ("is_active", 1)])
            
            # Diagnoses collection indexes
            self._db.diagnoses.create_index([("conversation_id", 1)])
            self._db.diagnoses.create_index([("created_at", -1)])
            
            # Files collection indexes
            self._db.files.create_index([("conversation_id", 1)])
            self._db.files.create_index([("file_type", 1)])
            
            # User access requests collection indexes
            self._db.user_access_requests.create_index([("user_id", 1)], unique=True)
            self._db.user_access_requests.create_index([("status", 1)])
            
            # User states collection indexes
            self._db.user_states.create_index([("user_id", 1)], unique=True)
            
            logger.info("✅ MongoDB indexes created")
            
        except Exception as e:
            logger.warning(f"⚠️ Error creating indexes: {e}")


# Global connection instance
mongo_connection = MongoDBConnection()


@contextmanager
def get_db_session():
    """
    Context manager for MongoDB database access
    Auto-connects on first use (lazy loading)
    """
    # ✅ Connect on first use (not at import time)
    if mongo_connection._client is None:
        mongo_connection.connect()
    
    try:
        yield mongo_connection._db
    except Exception as e:
        logger.error(f"Database session error: {e}")
        raise



def init_database() -> bool:
    """Initialize database (create indexes)"""
    try:
        mongo_connection.connect()
        logger.info("✅ MongoDB database initialized")
        return True
    except Exception as e:
        logger.error(f"❌ Error initializing MongoDB: {e}")
        return False


# ============================================================================
# Helper Functions
# ============================================================================

def doc_to_patient(doc: dict):
    """Convert MongoDB document to Patient-like object"""
    if not doc:
        return None
    
    class Patient:
        def __init__(self, data):
            self.id = data.get('_id')
            self.dentist_user_id = data.get('dentist_user_id')
            self.mobile_number = data.get('mobile_number')
            self.name = data.get('name')
            self.age = data.get('age')
            self.gender = data.get('gender')
            self.email = data.get('email')
            self.created_at = data.get('created_at')
            self.last_visit = data.get('last_visit')
            self.medical_history = data.get('medical_history')
            self.notes = data.get('notes')
    
    return Patient(doc)


def doc_to_conversation(doc: dict):
    """Convert MongoDB document to Conversation-like object"""
    if not doc:
        return None
    
    class Conversation:
        def __init__(self, data):
            self.id = data.get('_id')
            self.patient_id = data.get('patient_id')
            self.discord_user_id = data.get('discord_user_id')
            self.discord_channel_id = data.get('discord_channel_id')
            self.started_at = data.get('started_at')
            self.ended_at = data.get('ended_at')
            self.status = data.get('status')
            self.session_type = data.get('session_type')
            self.summary = data.get('summary')
            self.summary_generated_at = data.get('summary_generated_at')
    
    return Conversation(doc)


def doc_to_diagnosis(doc: dict):
    """Convert MongoDB document to Diagnosis-like object"""
    if not doc:
        return None
    
    class Diagnosis:
        def __init__(self, data):
            self.id = data.get('_id')
            self.conversation_id = data.get('conversation_id')
            self.diagnosis_type = data.get('diagnosis_type')
            self.primary_diagnosis = data.get('primary_diagnosis')
            self.confidence_score = data.get('confidence_score')
            self.differential_diagnoses = data.get('differential_diagnoses', [])
            self.supporting_evidence = data.get('supporting_evidence', [])
            self.recommended_tests = data.get('recommended_tests', [])
            self.created_at = data.get('created_at')
            self.model_used = data.get('model_used')
    
    return Diagnosis(doc)


def doc_to_file(doc: dict):
    """Convert MongoDB document to UploadedFile-like object"""
    if not doc:
        return None
    
    class UploadedFile:
        def __init__(self, data):
            self.id = data.get('_id')
            self.conversation_id = data.get('conversation_id')
            self.filename = data.get('filename')
            self.file_path = data.get('file_path')
            self.file_type = data.get('file_type')
            self.file_format = data.get('file_format')
            self.file_size_bytes = data.get('file_size_bytes')
            self.uploaded_at = data.get('uploaded_at')
            self.analysis_result = data.get('analysis_result')
            self.processed = data.get('processed', False)
            self.caption = data.get('caption')
    
    return UploadedFile(doc)


# ============================================================================
# PatientManager - EXACT SAME INTERFACE AS SQLite
# ============================================================================

class PatientManager:
    """Manage patient records WITH DENTIST ISOLATION - MongoDB implementation"""
    
    @staticmethod
    def create_patient(
        dentist_user_id: str,
        mobile_number: str,
        name: str,
        age: Optional[int] = None,
        gender: Optional[str] = None,
        email: Optional[str] = None
    ) -> int:
        """Create new patient record for specific dentist"""
        with get_db_session() as db:
            # Normalize mobile number
            mobile_clean = mobile_number.replace(" ", "").replace("-", "")
            
            patient_doc = {
                "dentist_user_id": dentist_user_id,
                "mobile_number": mobile_clean,
                "name": name,
                "age": age,
                "gender": gender,
                "email": email,
                "created_at": datetime.utcnow(),
                "last_visit": datetime.utcnow(),
                "medical_history": None,
                "notes": None
            }
            
            result = db.patients.insert_one(patient_doc)
            patient_id = result.inserted_id
            
            logger.info(f"Created patient {patient_id}: {name} ({mobile_clean}) for dentist {dentist_user_id}")
            return patient_id
    
    @staticmethod
    def get_patient_by_mobile(
        dentist_user_id: str,
        mobile_number: str
    ) -> Optional[Any]:
        """Find patient by mobile number FOR SPECIFIC DENTIST"""
        with get_db_session() as db:
            mobile_clean = mobile_number.replace(" ", "").replace("-", "")
            
            doc = db.patients.find_one({
                "dentist_user_id": dentist_user_id,
                "mobile_number": mobile_clean
            })
            
            return doc_to_patient(doc)
    
    @staticmethod
    def get_patient_by_id(patient_id: Any, dentist_user_id: str) -> Optional[Any]:
        """Get patient by ID (with dentist verification)"""
        with get_db_session() as db:
            # Convert to ObjectId if it's a string
            if isinstance(patient_id, str):
                patient_id = ObjectId(patient_id)
            
            doc = db.patients.find_one({
                "_id": patient_id,
                "dentist_user_id": dentist_user_id
            })
            
            return doc_to_patient(doc)
    
    @staticmethod
    def update_patient(
        patient_id: Any,
        dentist_user_id: str,
        **kwargs
    ):
        """Update patient information (only if owned by dentist)"""
        with get_db_session() as db:
            if isinstance(patient_id, str):
                patient_id = ObjectId(patient_id)
            
            # Filter out None values
            update_data = {k: v for k, v in kwargs.items() if v is not None}
            update_data["last_visit"] = datetime.utcnow()
            
            db.patients.update_one(
                {
                    "_id": patient_id,
                    "dentist_user_id": dentist_user_id
                },
                {"$set": update_data}
            )
            
            logger.info(f"Updated patient {patient_id}")
    
    @staticmethod
    def get_patient_sessions(patient_id: Any, dentist_user_id: str) -> List[Any]:
        """Get all sessions for a patient (with dentist verification)"""
        with get_db_session() as db:
            if isinstance(patient_id, str):
                patient_id = ObjectId(patient_id)
            
            # Verify patient belongs to this dentist
            patient = db.patients.find_one({
                "_id": patient_id,
                "dentist_user_id": dentist_user_id
            })
            
            if not patient:
                return []
            
            conversations = list(db.conversations.find({
                "patient_id": patient_id
            }).sort("started_at", DESCENDING))
            
            return [doc_to_conversation(c) for c in conversations]
    
    @staticmethod
    def get_all_patients_for_dentist(dentist_user_id: str) -> List[Any]:
        """Get all patients for a specific dentist"""
        with get_db_session() as db:
            patients = list(db.patients.find({
                "dentist_user_id": dentist_user_id
            }).sort("last_visit", DESCENDING))
            
            return [doc_to_patient(p) for p in patients]


# ============================================================================
# ConversationManager - EXACT SAME INTERFACE AS SQLite
# ============================================================================

class ConversationManager:
    """Manage conversation database operations - MongoDB implementation"""
    
    @staticmethod
    def create_conversation(
        patient_id: Any,
        user_id: str,
        chat_id: str,
        session_type: str = "new"
    ) -> Any:
        """Create new conversation linked to patient"""
        with get_db_session() as db:
            if isinstance(patient_id, str):
                patient_id = ObjectId(patient_id)
            
            conversation_doc = {
                "patient_id": patient_id,
                "discord_user_id": user_id,
                "discord_channel_id": chat_id,
                "started_at": datetime.utcnow(),
                "ended_at": None,
                "status": "active",
                "session_type": session_type,
                "summary": None,
                "summary_generated_at": None
            }
            
            result = db.conversations.insert_one(conversation_doc)
            conv_id = result.inserted_id
            
            logger.info(f"Created {session_type} conversation {conv_id} for patient {patient_id}")
            return conv_id
    
    @staticmethod
    def get_active_conversation(
        user_id: str,
        chat_id: str
    ) -> Optional[Any]:
        """Get active conversation ID for user in channel"""
        with get_db_session() as db:
            conversation = db.conversations.find_one({
                "discord_user_id": user_id,
                "discord_channel_id": chat_id,
                "status": "active"
            })
            
            return conversation["_id"] if conversation else None
    
    @staticmethod
    def get_conversation_with_patient(conversation_id: Any) -> Optional[Dict]:
        """Get conversation with patient details"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            conversation = db.conversations.find_one({"_id": conversation_id})
            
            if not conversation:
                return None
            
            patient = db.patients.find_one({"_id": conversation["patient_id"]})
            
            result = {
                "conversation_id": conversation["_id"],
                "patient_id": conversation["patient_id"],
                "patient_name": patient["name"] if patient else "Unknown",
                "patient_mobile": patient["mobile_number"] if patient else "Unknown",
                "session_type": conversation["session_type"],
                "started_at": conversation["started_at"],
                "status": conversation["status"]
            }
            
            return result
    
    @staticmethod
    def end_all_active_conversations(
        user_id: str,
        chat_id: str
    ):
        """End all active conversations for a user"""
        with get_db_session() as db:
            result = db.conversations.update_many(
                {
                    "discord_user_id": user_id,
                    "discord_channel_id": chat_id,
                    "status": "active"
                },
                {
                    "$set": {
                        "status": "completed",
                        "ended_at": datetime.utcnow()
                    }
                }
            )
            
            logger.info(f"Ended {result.modified_count} active conversations for user {user_id}")
    
    @staticmethod
    def add_message(
        conversation_id: Any,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Add message to conversation"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            message_doc = {
                "conversation_id": conversation_id,
                "role": role,
                "content": content,
                "timestamp": datetime.utcnow(),
                "meta": metadata
            }
            
            result = db.messages.insert_one(message_doc)
            return result.inserted_id
    
    @staticmethod
    def get_conversation_history(
        conversation_id: Any,
        limit: int = 10
    ) -> List[Dict[str, str]]:
        """Get conversation message history"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            messages = list(db.messages.find({
                "conversation_id": conversation_id
            }).sort("timestamp", DESCENDING).limit(limit))
            
            # Reverse to chronological order
            messages = list(reversed(messages))
            
            return [
                {
                    "role": msg["role"],
                    "content": msg["content"]
                }
                for msg in messages
            ]
    
    @staticmethod
    def end_conversation(conversation_id: Any):
        """Mark conversation as completed"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            db.conversations.update_one(
                {"_id": conversation_id},
                {
                    "$set": {
                        "status": "completed",
                        "ended_at": datetime.utcnow()
                    }
                }
            )
            
            logger.info(f"Ended conversation {conversation_id}")
    
    @staticmethod
    def generate_and_save_summary(conversation_id: Any, summary_text: str):
        """Save generated summary for conversation"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            db.conversations.update_one(
                {"_id": conversation_id},
                {
                    "$set": {
                        "summary": summary_text,
                        "summary_generated_at": datetime.utcnow()
                    }
                }
            )
            
            logger.info(f"Saved summary for conversation {conversation_id}")


# ============================================================================
# DiagnosisManager - EXACT SAME INTERFACE AS SQLite
# ============================================================================

class DiagnosisManager:
    """Manage diagnosis database operations - MongoDB implementation"""
    
    @staticmethod
    def save_diagnosis(
        conversation_id: Any,
        diagnosis_type: str,
        primary_diagnosis: str,
        confidence_score: Optional[float] = None,
        differential_diagnoses: Optional[List[str]] = None,
        supporting_evidence: Optional[List[str]] = None,
        recommended_tests: Optional[List[str]] = None,
        model_used: Optional[str] = None
    ) -> Any:
        """Save diagnosis to database"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            diagnosis_doc = {
                "conversation_id": conversation_id,
                "diagnosis_type": diagnosis_type,
                "primary_diagnosis": primary_diagnosis,
                "confidence_score": confidence_score,
                "differential_diagnoses": differential_diagnoses or [],
                "supporting_evidence": supporting_evidence or [],
                "recommended_tests": recommended_tests or [],
                "created_at": datetime.utcnow(),
                "model_used": model_used
            }
            
            result = db.diagnoses.insert_one(diagnosis_doc)
            diagnosis_id = result.inserted_id
            
            logger.info(
                f"Saved {diagnosis_type} diagnosis {diagnosis_id}: "
                f"{primary_diagnosis}"
            )
            
            return diagnosis_id
    
    @staticmethod
    def get_conversation_diagnoses(
        conversation_id: Any
    ) -> List[Any]:
        """Get all diagnoses for a conversation"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            diagnoses = list(db.diagnoses.find({
                "conversation_id": conversation_id
            }).sort("created_at", ASCENDING))
            
            return [doc_to_diagnosis(d) for d in diagnoses]


# ============================================================================
# FileManager - EXACT SAME INTERFACE AS SQLite
# ============================================================================

class FileManager:
    """Manage uploaded files database operations - MongoDB implementation"""
    
    @staticmethod
    def save_uploaded_file(
        conversation_id: Any,
        filename: str,
        file_path: str,
        file_type: str,
        file_format: str,
        file_size_bytes: int,
        caption: Optional[str] = None
    ) -> Any:
        """Save uploaded file record"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            file_doc = {
                "conversation_id": conversation_id,
                "filename": filename,
                "file_path": file_path,
                "file_type": file_type,
                "file_format": file_format,
                "file_size_bytes": file_size_bytes,
                "uploaded_at": datetime.utcnow(),
                "analysis_result": None,
                "processed": False,
                "caption": caption
            }
            
            result = db.uploaded_files.insert_one(file_doc)
            file_id = result.inserted_id
            
            logger.info(f"Saved uploaded file record: {filename}")
            return file_id
    
    @staticmethod
    def update_file_analysis(file_id: Any, analysis_result: str):
        """Update file with analysis result"""
        with get_db_session() as db:
            if isinstance(file_id, str):
                file_id = ObjectId(file_id)
            
            db.uploaded_files.update_one(
                {"_id": file_id},
                {
                    "$set": {
                        "analysis_result": analysis_result,
                        "processed": True
                    }
                }
            )
            
            logger.info(f"Updated file analysis for file {file_id}")
    
    @staticmethod
    def get_conversation_files(
        conversation_id: Any,
        file_type: Optional[str] = None
    ) -> List[Any]:
        """Get all uploaded files for a conversation"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            query = {"conversation_id": conversation_id}
            if file_type:
                query["file_type"] = file_type
            
            files = list(db.uploaded_files.find(query).sort("uploaded_at", ASCENDING))
            
            return [doc_to_file(f) for f in files]

# ============================================================================
# FeedbackManager - User Feedback System
# ============================================================================

class FeedbackManager:
    """
    Manage user feedback for bot improvement
    Tracks session feedback, image analysis feedback, and specific issues
    """
    
    @staticmethod
    def save_session_feedback(
        conversation_id: Any,
        user_id: str,
        rating: str,  # "helpful", "poor", "1-5 stars"
        feedback_type: str = "session_end",
        specific_issue: Optional[str] = None,
        context_data: Optional[dict] = None
    ) -> Any:
        """
        Save feedback with context
        
        Args:
            conversation_id: The session this feedback is for
            user_id: Doctor's user ID
            rating: "helpful", "poor", or star rating
            feedback_type: "session_end", "image_analysis", "quick_response"
            specific_issue: "diagnosis", "images", "responses", "speed"
            context_data: Additional context (num_messages, images uploaded, etc.)
        """
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            feedback_doc = {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "rating": rating,
                "feedback_type": feedback_type,
                "specific_issue": specific_issue,
                "context": context_data or {},
                "created_at": datetime.utcnow(),
                "version": "v1.0"  # Track which bot version
            }
            
            result = db.feedback.insert_one(feedback_doc)
            feedback_id = result.inserted_id
            
            logger.info(
                f"💬 Feedback saved: {rating} ({feedback_type}) "
                f"from user {user_id}"
            )
            
            return feedback_id
    
    @staticmethod
    def get_feedback_stats(days: int = 7) -> Dict[str, Any]:
        """
        Get feedback analytics for the last N days
        
        Returns:
            {
                "total": 50,
                "helpful": 42,
                "poor": 8,
                "rating_breakdown": {...},
                "top_issues": {...}
            }
        """
        with get_db_session() as db:
            cutoff = datetime.utcnow() - timedelta(days=days)
            
            # Overall rating counts
            pipeline = [
                {"$match": {"created_at": {"$gte": cutoff}}},
                {"$group": {
                    "_id": "$rating",
                    "count": {"$sum": 1}
                }}
            ]
            
            rating_results = list(db.feedback.aggregate(pipeline))
            
            # Specific issue counts (for "poor" ratings)
            issue_pipeline = [
                {
                    "$match": {
                        "created_at": {"$gte": cutoff},
                        "specific_issue": {"$ne": None}
                    }
                },
                {"$group": {
                    "_id": "$specific_issue",
                    "count": {"$sum": 1}
                }}
            ]
            
            issue_results = list(db.feedback.aggregate(issue_pipeline))
            
            # Format results
            stats = {
                "total": sum(r["count"] for r in rating_results),
                "rating_breakdown": {
                    r["_id"]: r["count"] for r in rating_results
                },
                "top_issues": {
                    r["_id"]: r["count"] for r in issue_results
                },
                "period_days": days
            }
            
            return stats
    
    @staticmethod
    def get_feedback_by_conversation(conversation_id: Any) -> Optional[Dict]:
        """Get feedback for a specific conversation"""
        with get_db_session() as db:
            if isinstance(conversation_id, str):
                conversation_id = ObjectId(conversation_id)
            
            feedback = db.feedback.find_one({"conversation_id": conversation_id})
            return feedback



# ============================================================================
# Global Instances - SAME AS SQLite
# ============================================================================

patient_manager = PatientManager()
conversation_manager = ConversationManager()
diagnosis_manager = DiagnosisManager()
file_manager = FileManager()
feedback_manager = FeedbackManager()

# Export for compatibility
engine = None  # MongoDB doesn't use SQLAlchemy engine
SessionLocal = None  # MongoDB doesn't use sessions this way
