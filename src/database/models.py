"""
SQLAlchemy database models for conversation and case management
WITH PATIENT RECORDS AND USER ACCESS CONTROL
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    Float, Boolean, ForeignKey, JSON, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()

# ============================================================================
# NEW: USER ACCESS REQUEST MODEL
# ============================================================================
class UserAccessRequest(Base):
    """Track user access requests and approvals"""
    __tablename__ = "user_access_requests"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False, unique=True, index=True)  # Telegram user ID
    username = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    
    # Access status
    status = Column(
        String(20),
        default="pending",
        nullable=False,
        index=True  # INDEXED for fast lookups
    )  # pending, approved, rejected
    
    # Request details
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)
    reviewed_by = Column(String(50), nullable=True)  # Admin user ID
    
    # Metadata
    request_message = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    last_activity = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Composite index for common queries
    __table_args__ = (
        Index('idx_status_requested', 'status', 'requested_at'),
    )
    
    def __repr__(self):
        return f"<UserAccessRequest(user_id='{self.user_id}', status='{self.status}')>"


class Patient(Base):
    """Store patient records - ISOLATED BY DENTIST"""
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    dentist_user_id = Column(String(50), nullable=False, index=True)
    mobile_number = Column(String(20), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    
    # Optional patient details
    age = Column(Integer, nullable=True)
    gender = Column(String(10), nullable=True)
    email = Column(String(100), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_visit = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Additional info
    medical_history = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)
    
    # Relationships
    conversations = relationship(
        "Conversation",
        back_populates="patient",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self):
        return f"<Patient(id={self.id}, name='{self.name}')>"


class Conversation(Base):
    """Store conversation sessions - LINKED TO PATIENT"""
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    discord_user_id = Column(String(50), nullable=False, index=True)
    discord_channel_id = Column(String(50), nullable=False)
    
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    
    # Session type
    session_type = Column(String(20), default="new")
    
    # Summary
    summary = Column(Text, nullable=True)
    summary_generated_at = Column(DateTime, nullable=True)
    
    # Relationships
    patient = relationship("Patient", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    diagnoses = relationship("Diagnosis", back_populates="conversation", cascade="all, delete-orphan")
    uploaded_files = relationship("UploadedFile", back_populates="conversation", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Conversation(id={self.id}, patient_id={self.patient_id})>"


class Message(Base):
    """Store individual messages in conversations"""
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    meta = Column(JSON, nullable=True)
    
    conversation = relationship("Conversation", back_populates="messages")
    
    def __repr__(self):
        return f"<Message(id={self.id}, role='{self.role}')>"


class Diagnosis(Base):
    """Store provisional and final diagnoses"""
    __tablename__ = "diagnoses"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False, index=True)
    diagnosis_type = Column(String(20), nullable=False)
    primary_diagnosis = Column(String(200), nullable=False)
    confidence_score = Column(Float, nullable=True)
    differential_diagnoses = Column(JSON, nullable=True)
    supporting_evidence = Column(JSON, nullable=True)
    recommended_tests = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    model_used = Column(String(50), nullable=True)
    
    conversation = relationship("Conversation", back_populates="diagnoses")
    
    def __repr__(self):
        return f"<Diagnosis(id={self.id}, type='{self.diagnosis_type}')>"


class UploadedFile(Base):
    """Track uploaded images and documents"""
    __tablename__ = "uploaded_files"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(20), nullable=False)
    file_format = Column(String(10), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    analysis_result = Column(Text, nullable=True)
    processed = Column(Boolean, default=False)
    caption = Column(Text, nullable=True)
    
    conversation = relationship("Conversation", back_populates="uploaded_files")
    
    def __repr__(self):
        return f"<UploadedFile(id={self.id}, filename='{self.filename}')>"


class KnowledgeDocument(Base):
    """Track documents loaded into vector database"""
    __tablename__ = "knowledge_documents"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False, unique=True)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    chunk_count = Column(Integer, nullable=False)
    loaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    checksum = Column(String(64), nullable=True)
    doc_metadata = Column(JSON, nullable=True)
    
    def __repr__(self):
        return f"<KnowledgeDocument(id={self.id}, filename='{self.filename}')>"

