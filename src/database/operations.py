"""
Database operations and session management
WITH PATIENT RECORDS MANAGEMENT
"""
from contextlib import contextmanager
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy import create_engine, or_
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from src.config.settings import settings
from src.database.models import (
    Base,
    Patient,  # NEW
    Conversation,
    Message,
    Diagnosis,
    KnowledgeDocument,
    UploadedFile
)
from src.utils.logger import logger

# Create engine
if settings.DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False
    )
else:
    engine = create_engine(settings.DATABASE_URL, echo=False)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_db_session() -> Session:
    """Context manager for database sessions"""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        db.close()


def init_database() -> bool:
    """Initialize database (create tables)"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
        return True
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
        return False


class PatientManager:
    """Manage patient records WITH DENTIST ISOLATION"""
    
    @staticmethod
    def create_patient(
        dentist_user_id: str,  # NEW: Required parameter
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
            
            patient = Patient(
                dentist_user_id=dentist_user_id,  # NEW
                mobile_number=mobile_clean,
                name=name,
                age=age,
                gender=gender,
                email=email
            )
            db.add(patient)
            db.flush()
            patient_id = patient.id
            
            logger.info(f"Created patient {patient_id}: {name} ({mobile_clean}) for dentist {dentist_user_id}")
            return patient_id
    
    @staticmethod
    def get_patient_by_mobile(
        dentist_user_id: str,  # NEW: Required parameter
        mobile_number: str
    ) -> Optional[Patient]:
        """Find patient by mobile number FOR SPECIFIC DENTIST"""
        with get_db_session() as db:
            mobile_clean = mobile_number.replace(" ", "").replace("-", "")
            
            patient = db.query(Patient).filter(
                Patient.dentist_user_id == dentist_user_id,  # NEW: Filter by dentist
                Patient.mobile_number == mobile_clean
            ).first()
            
            if patient:
                db.expunge(patient)
            
            return patient
    
    @staticmethod
    def get_patient_by_id(patient_id: int, dentist_user_id: str) -> Optional[Patient]:
        """Get patient by ID (with dentist verification)"""
        with get_db_session() as db:
            patient = db.query(Patient).filter(
                Patient.id == patient_id,
                Patient.dentist_user_id == dentist_user_id  # NEW: Security check
            ).first()
            
            if patient:
                db.expunge(patient)
            
            return patient
    
    @staticmethod
    def update_patient(
        patient_id: int,
        dentist_user_id: str,  # NEW: Security check
        **kwargs
    ):
        """Update patient information (only if owned by dentist)"""
        with get_db_session() as db:
            patient = db.query(Patient).filter(
                Patient.id == patient_id,
                Patient.dentist_user_id == dentist_user_id  # NEW: Security check
            ).first()
            
            if patient:
                for key, value in kwargs.items():
                    if hasattr(patient, key) and value is not None:
                        setattr(patient, key, value)
                
                patient.last_visit = datetime.utcnow()
                logger.info(f"Updated patient {patient_id}")
    
    @staticmethod
    def get_patient_sessions(patient_id: int, dentist_user_id: str) -> List[Conversation]:
        """Get all sessions for a patient (with dentist verification)"""
        with get_db_session() as db:
            # Verify patient belongs to this dentist
            patient = db.query(Patient).filter(
                Patient.id == patient_id,
                Patient.dentist_user_id == dentist_user_id
            ).first()
            
            if not patient:
                return []
            
            conversations = db.query(Conversation).filter(
                Conversation.patient_id == patient_id
            ).order_by(Conversation.started_at.desc()).all()
            
            db.expunge_all()
            
            return conversations
    
    @staticmethod
    def get_all_patients_for_dentist(dentist_user_id: str) -> List[Patient]:
        """Get all patients for a specific dentist"""
        with get_db_session() as db:
            patients = db.query(Patient).filter(
                Patient.dentist_user_id == dentist_user_id
            ).order_by(Patient.last_visit.desc()).all()
            
            db.expunge_all()
            
            return patients



class ConversationManager:
    """Manage conversation database operations"""
    
    @staticmethod
    def create_conversation(
        patient_id: int,
        user_id: str,
        chat_id: str,
        session_type: str = "new"
    ) -> int:
        """Create new conversation linked to patient"""
        with get_db_session() as db:
            conversation = Conversation(
                patient_id=patient_id,
                discord_user_id=user_id,
                discord_channel_id=chat_id,
                session_type=session_type,
                status="active"
            )
            db.add(conversation)
            db.flush()
            conv_id = conversation.id
            
            logger.info(f"Created {session_type} conversation {conv_id} for patient {patient_id}")
            return conv_id
    
    @staticmethod
    def get_active_conversation(
        user_id: str,
        chat_id: str
    ) -> Optional[int]:
        """Get active conversation ID for user in channel"""
        with get_db_session() as db:
            conversation = db.query(Conversation).filter(
                Conversation.discord_user_id == user_id,
                Conversation.discord_channel_id == chat_id,
                Conversation.status == "active"
            ).first()
            
            return conversation.id if conversation else None
    
    @staticmethod
    def get_conversation_with_patient(conversation_id: int) -> Optional[Dict]:
        """Get conversation with patient details"""
        with get_db_session() as db:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id
            ).first()
            
            if not conversation:
                return None
            
            patient = db.query(Patient).filter(
                Patient.id == conversation.patient_id
            ).first()
            
            result = {
                "conversation_id": conversation.id,
                "patient_id": conversation.patient_id,
                "patient_name": patient.name if patient else "Unknown",
                "patient_mobile": patient.mobile_number if patient else "Unknown",
                "session_type": conversation.session_type,
                "started_at": conversation.started_at,
                "status": conversation.status
            }
            
            return result
    
    @staticmethod
    def end_all_active_conversations(
        user_id: str,
        chat_id: str
    ):
        """End all active conversations for a user"""
        with get_db_session() as db:
            conversations = db.query(Conversation).filter(
                Conversation.discord_user_id ==user_id,
                Conversation.discord_channel_id ==chat_id,
                Conversation.status == "active"
            ).all()
            
            for conv in conversations:
                conv.status = "completed"
                conv.ended_at = datetime.utcnow()
            
            logger.info(f"Ended {len(conversations)} active conversations for user {user_id}")
    
    @staticmethod
    def add_message(
        conversation_id: int,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        """Add message to conversation"""
        with get_db_session() as db:
            message = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                meta=metadata
            )
            db.add(message)
            db.flush()
            return message.id
    
    @staticmethod
    def get_conversation_history(
        conversation_id: int,
        limit: int = 10
    ) -> List[Dict[str, str]]:
        """Get conversation message history"""
        with get_db_session() as db:
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(Message.timestamp.desc()).limit(limit).all()
            
            # Reverse to chronological order
            messages = list(reversed(messages))
            
            return [
                {
                    "role": msg.role,
                    "content": msg.content
                }
                for msg in messages
            ]
    
    @staticmethod
    def end_conversation(conversation_id: int):
        """Mark conversation as completed"""
        with get_db_session() as db:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id
            ).first()
            
            if conversation:
                conversation.status = "completed"
                conversation.ended_at = datetime.utcnow()
                logger.info(f"Ended conversation {conversation_id}")
    
    @staticmethod
    def generate_and_save_summary(conversation_id: int, summary_text: str):
        """Save generated summary for conversation"""
        with get_db_session() as db:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id
            ).first()
            
            if conversation:
                conversation.summary = summary_text
                conversation.summary_generated_at = datetime.utcnow()
                logger.info(f"Saved summary for conversation {conversation_id}")


class DiagnosisManager:
    """Manage diagnosis database operations"""
    
    @staticmethod
    def save_diagnosis(
        conversation_id: int,
        diagnosis_type: str,
        primary_diagnosis: str,
        confidence_score: Optional[float] = None,
        differential_diagnoses: Optional[List[str]] = None,
        supporting_evidence: Optional[List[str]] = None,
        recommended_tests: Optional[List[str]] = None,
        model_used: Optional[str] = None
    ) -> int:
        """Save diagnosis to database"""
        with get_db_session() as db:
            diagnosis = Diagnosis(
                conversation_id=conversation_id,
                diagnosis_type=diagnosis_type,
                primary_diagnosis=primary_diagnosis,
                confidence_score=confidence_score,
                differential_diagnoses=differential_diagnoses,
                supporting_evidence=supporting_evidence,
                recommended_tests=recommended_tests,
                model_used=model_used
            )
            db.add(diagnosis)
            db.flush()
            diagnosis_id = diagnosis.id
            
            logger.info(
                f"Saved {diagnosis_type} diagnosis {diagnosis_id}: "
                f"{primary_diagnosis}"
            )
            return diagnosis_id
    
    @staticmethod
    def get_conversation_diagnoses(
        conversation_id: int
    ) -> List[Diagnosis]:
        """Get all diagnoses for a conversation"""
        with get_db_session() as db:
            diagnoses = db.query(Diagnosis).filter(
                Diagnosis.conversation_id == conversation_id
            ).order_by(Diagnosis.created_at.asc()).all()
            
            # Detach from session
            db.expunge_all()
            return diagnoses


class FileManager:
    """Manage uploaded files database operations"""
    
    @staticmethod
    def save_uploaded_file(
        conversation_id: int,
        filename: str,
        file_path: str,
        file_type: str,
        file_format: str,
        file_size_bytes: int,
        caption: Optional[str] = None
    ) -> int:
        """Save uploaded file record"""
        with get_db_session() as db:
            uploaded_file = UploadedFile(
                conversation_id=conversation_id,
                filename=filename,
                file_path=file_path,
                file_type=file_type,
                file_format=file_format,
                file_size_bytes=file_size_bytes,
                caption=caption
            )
            db.add(uploaded_file)
            db.flush()
            file_id = uploaded_file.id
            logger.info(f"Saved uploaded file record: {filename}")
            return file_id
    
    @staticmethod
    def update_file_analysis(file_id: int, analysis_result: str):
        """Update file with analysis result"""
        with get_db_session() as db:
            uploaded_file = db.query(UploadedFile).filter(
                UploadedFile.id == file_id
            ).first()
            
            if uploaded_file:
                uploaded_file.analysis_result = analysis_result
                uploaded_file.processed = True
                logger.info(f"Updated file analysis for file {file_id}")
    
    @staticmethod
    def get_conversation_files(
        conversation_id: int,
        file_type: Optional[str] = None
    ) -> List[UploadedFile]:
        """Get all uploaded files for a conversation"""
        with get_db_session() as db:
            query = db.query(UploadedFile).filter(
                UploadedFile.conversation_id == conversation_id
            )
            
            if file_type:
                query = query.filter(UploadedFile.file_type == file_type)
            
            files = query.order_by(UploadedFile.uploaded_at.asc()).all()
            
            # Detach from session
            db.expunge_all()
            return files


# Global instances
patient_manager = PatientManager()
conversation_manager = ConversationManager()
diagnosis_manager = DiagnosisManager()
file_manager = FileManager()
