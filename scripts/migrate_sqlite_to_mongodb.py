"""
Migrate data from SQLite to MongoDB
Run this script ONCE to copy all existing data
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from pymongo import MongoClient
from datetime import datetime
from tqdm import tqdm

from src.config.settings import settings
from src.database.models import (
    Patient, Conversation, Message, Diagnosis, UploadedFile, 
    KnowledgeDocument, UserAccessRequest
)
from src.utils.logger import logger


def migrate_sqlite_to_mongodb():
    """
    Complete migration from SQLite to MongoDB
    Preserves all relationships and data integrity
    """
    
    print("="*60)
    print("🔄 SQLite → MongoDB Migration")
    print("="*60)
    
    # ========================================================================
    # Step 1: Connect to SQLite
    # ========================================================================
    print("\n📂 Connecting to SQLite...")
    sqlite_engine = create_engine(settings.DATABASE_URL)
    SQLiteSession = sessionmaker(bind=sqlite_engine)
    sqlite_db = SQLiteSession()
    
    # ========================================================================
    # Step 2: Connect to MongoDB
    # ========================================================================
    print("📂 Connecting to MongoDB...")
    mongo_client = MongoClient(settings.MONGODB_URI)
    mongo_db = mongo_client[settings.MONGODB_DATABASE]
    
    # ========================================================================
    # Step 3: Create ID mapping (SQLite ID → MongoDB ObjectId)
    # ========================================================================
    id_mapping = {
        'patients': {},
        'conversations': {},
        'messages': {},
        'diagnoses': {},
        'files': {},
        'access_requests': {},
        'knowledge_docs': {}
    }
    
    # ========================================================================
    # Step 4: Migrate Patients
    # ========================================================================
    print("\n👤 Migrating Patients...")
    patients = sqlite_db.query(Patient).all()
    
    for patient in tqdm(patients, desc="Patients"):
        patient_doc = {
            "dentist_user_id": patient.dentist_user_id,
            "mobile_number": patient.mobile_number,
            "name": patient.name,
            "age": patient.age,
            "gender": patient.gender,
            "email": patient.email,
            "created_at": patient.created_at,
            "last_visit": patient.last_visit,
            "medical_history": patient.medical_history,
            "notes": patient.notes
        }
        
        result = mongo_db.patients.insert_one(patient_doc)
        id_mapping['patients'][patient.id] = result.inserted_id
    
    print(f"✅ Migrated {len(patients)} patients")
    
    # ========================================================================
    # Step 5: Migrate Conversations
    # ========================================================================
    print("\n💬 Migrating Conversations...")
    conversations = sqlite_db.query(Conversation).all()
    
    for conv in tqdm(conversations, desc="Conversations"):
        conv_doc = {
            "patient_id": id_mapping['patients'].get(conv.patient_id),
            "discord_user_id": conv.discord_user_id,
            "discord_channel_id": conv.discord_channel_id,
            "started_at": conv.started_at,
            "ended_at": conv.ended_at,
            "status": conv.status,
            "session_type": conv.session_type,
            "summary": conv.summary,
            "summary_generated_at": conv.summary_generated_at
        }
        
        result = mongo_db.conversations.insert_one(conv_doc)
        id_mapping['conversations'][conv.id] = result.inserted_id
    
    print(f"✅ Migrated {len(conversations)} conversations")
    
    # ========================================================================
    # Step 6: Migrate Messages
    # ========================================================================
    print("\n📨 Migrating Messages...")
    messages = sqlite_db.query(Message).all()
    
    batch = []
    for msg in tqdm(messages, desc="Messages"):
        msg_doc = {
            "conversation_id": id_mapping['conversations'].get(msg.conversation_id),
            "role": msg.role,
            "content": msg.content,
            "timestamp": msg.timestamp,
            "meta": msg.meta
        }
        batch.append(msg_doc)
        
        # Insert in batches of 1000
        if len(batch) >= 1000:
            mongo_db.messages.insert_many(batch)
            batch = []
    
    if batch:
        mongo_db.messages.insert_many(batch)
    
    print(f"✅ Migrated {len(messages)} messages")
    
    # ========================================================================
    # Step 7: Migrate Diagnoses
    # ========================================================================
    print("\n🔬 Migrating Diagnoses...")
    diagnoses = sqlite_db.query(Diagnosis).all()
    
    for diag in tqdm(diagnoses, desc="Diagnoses"):
        diag_doc = {
            "conversation_id": id_mapping['conversations'].get(diag.conversation_id),
            "diagnosis_type": diag.diagnosis_type,
            "primary_diagnosis": diag.primary_diagnosis,
            "confidence_score": diag.confidence_score,
            "differential_diagnoses": diag.differential_diagnoses,
            "supporting_evidence": diag.supporting_evidence,
            "recommended_tests": diag.recommended_tests,
            "created_at": diag.created_at,
            "model_used": diag.model_used
        }
        
        result = mongo_db.diagnoses.insert_one(diag_doc)
        id_mapping['diagnoses'][diag.id] = result.inserted_id
    
    print(f"✅ Migrated {len(diagnoses)} diagnoses")
    
    # ========================================================================
    # Step 8: Migrate Uploaded Files
    # ========================================================================
    print("\n📁 Migrating Uploaded Files...")
    files = sqlite_db.query(UploadedFile).all()
    
    for file in tqdm(files, desc="Files"):
        file_doc = {
            "conversation_id": id_mapping['conversations'].get(file.conversation_id),
            "filename": file.filename,
            "file_path": file.file_path,
            "file_type": file.file_type,
            "file_format": file.file_format,
            "file_size_bytes": file.file_size_bytes,
            "uploaded_at": file.uploaded_at,
            "analysis_result": file.analysis_result,
            "processed": file.processed,
            "caption": file.caption
        }
        
        result = mongo_db.uploaded_files.insert_one(file_doc)
        id_mapping['files'][file.id] = result.inserted_id
    
    print(f"✅ Migrated {len(files)} files")
    
    # ========================================================================
    # Step 9: Migrate User Access Requests
    # ========================================================================
    print("\n🔐 Migrating User Access Requests...")
    access_requests = sqlite_db.query(UserAccessRequest).all()
    
    for req in tqdm(access_requests, desc="Access Requests"):
        req_doc = {
            "user_id": req.user_id,
            "username": req.username,
            "first_name": req.first_name,
            "last_name": req.last_name,
            "status": req.status,
            "requested_at": req.requested_at,
            "reviewed_at": req.reviewed_at,
            "reviewed_by": req.reviewed_by,
            "request_message": req.request_message,
            "rejection_reason": req.rejection_reason,
            "last_activity": req.last_activity
        }
        
        mongo_db.user_access_requests.insert_one(req_doc)
    
    print(f"✅ Migrated {len(access_requests)} access requests")
    
    # ========================================================================
    # Step 10: Migrate Knowledge Documents
    # ========================================================================
    print("\n📚 Migrating Knowledge Documents...")
    knowledge_docs = sqlite_db.query(KnowledgeDocument).all()
    
    for doc in tqdm(knowledge_docs, desc="Knowledge Docs"):
        doc_doc = {
            "filename": doc.filename,
            "file_path": doc.file_path,
            "file_type": doc.file_type,
            "chunk_count": doc.chunk_count,
            "loaded_at": doc.loaded_at,
            "checksum": doc.checksum,
            "doc_metadata": doc.doc_metadata
        }
        
        mongo_db.knowledge_documents.insert_one(doc_doc)
    
    print(f"✅ Migrated {len(knowledge_docs)} knowledge documents")
    
    # ========================================================================
    # Final Summary
    # ========================================================================
    print("\n" + "="*60)
    print("✅ MIGRATION COMPLETE!")
    print("="*60)
    print(f"✅ Patients:        {len(patients)}")
    print(f"✅ Conversations:   {len(conversations)}")
    print(f"✅ Messages:        {len(messages)}")
    print(f"✅ Diagnoses:       {len(diagnoses)}")
    print(f"✅ Files:           {len(files)}")
    print(f"✅ Access Requests: {len(access_requests)}")
    print(f"✅ Knowledge Docs:  {len(knowledge_docs)}")
    print("="*60)
    
    # Close connections
    sqlite_db.close()
    mongo_client.close()
    
    print("\n🎯 Next Steps:")
    print("1. Set DATABASE_TYPE=mongodb in .env")
    print("2. Restart your bot")
    print("3. Test thoroughly")
    print("4. Keep SQLite backup until verified")
    

if __name__ == "__main__":
    migrate_sqlite_to_mongodb()
