"""
User access management with in-memory caching for high performance
MONGODB COMPATIBLE - Auto-detects database type
Handles admin approval workflow with <5ms auth checks
"""

from typing import Optional, Dict, List
from datetime import datetime

from src.config.settings import settings
from src.database import get_db_session  # ← Uses smart switch
from src.utils.logger import logger


def doc_to_access_request(doc: dict):
    """Convert MongoDB document to UserAccessRequest-like object"""
    if not doc:
        return None
    
    class UserAccessRequest:
        def __init__(self, data):
            self.id = data.get('_id')
            self.user_id = data.get('user_id')
            self.username = data.get('username')
            self.first_name = data.get('first_name')
            self.last_name = data.get('last_name')
            self.status = data.get('status')
            self.requested_at = data.get('requested_at')
            self.reviewed_at = data.get('reviewed_at')
            self.reviewed_by = data.get('reviewed_by')
            self.request_message = data.get('request_message')
            self.rejection_reason = data.get('rejection_reason')
            self.last_activity = data.get('last_activity')
    
    return UserAccessRequest(doc)


class UserAccessManager:
    """
    Manage user access requests with in-memory caching
    DATABASE AGNOSTIC - Works with both SQLite and MongoDB
    
    Performance optimization:
    - Approved/rejected users cached in memory
    - Only DB query on first request or status change
    - Auth check: <5ms (memory lookup)
    """
    
    def __init__(self):
        """Initialize with empty cache"""
        self._approved_cache: Dict[str, bool] = {}  # {user_id: True}
        self._rejected_cache: Dict[str, bool] = {}  # {user_id: True}
        self._pending_cache: Dict[str, datetime] = {}  # {user_id: requested_at}
        self._cache_loaded = False
    
    def _load_cache(self):
        """Load all existing statuses into memory (called once on startup)"""
        if self._cache_loaded:
            return
        
        try:
            with get_db_session() as db:
                # Check database type
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB query
                    all_requests = list(db.user_access_requests.find())
                    
                    for req_doc in all_requests:
                        user_id = req_doc.get('user_id')
                        status = req_doc.get('status')
                        
                        if status == "approved":
                            self._approved_cache[user_id] = True
                        elif status == "rejected":
                            self._rejected_cache[user_id] = True
                        elif status == "pending":
                            self._pending_cache[user_id] = req_doc.get('requested_at')
                else:
                    # SQLite query
                    from src.database.models import UserAccessRequest
                    all_requests = db.query(UserAccessRequest).all()
                    
                    for req in all_requests:
                        if req.status == "approved":
                            self._approved_cache[req.user_id] = True
                        elif req.status == "rejected":
                            self._rejected_cache[req.user_id] = True
                        elif req.status == "pending":
                            self._pending_cache[req.user_id] = req.requested_at
                
                self._cache_loaded = True
                logger.info(
                    f"✅ Access cache loaded: "
                    f"{len(self._approved_cache)} approved, "
                    f"{len(self._rejected_cache)} rejected, "
                    f"{len(self._pending_cache)} pending"
                )
                
        except Exception as e:
            logger.error(f"Error loading access cache: {e}")
    
    def is_approved(self, user_id: str) -> bool:
        """
        Check if user is approved (FAST - memory lookup only)
        
        Returns:
            True if approved, False otherwise
        """
        self._load_cache()  # Lazy load
        return user_id in self._approved_cache
    
    def is_pending(self, user_id: str) -> bool:
        """Check if user request is pending"""
        self._load_cache()
        return user_id in self._pending_cache
    
    def is_rejected(self, user_id: str) -> bool:
        """Check if user was rejected"""
        self._load_cache()
        return user_id in self._rejected_cache
    
    def get_status(self, user_id: str) -> str:
        """Get user access status"""
        self._load_cache()
        
        if user_id in self._approved_cache:
            return "approved"
        elif user_id in self._rejected_cache:
            return "rejected"
        elif user_id in self._pending_cache:
            return "pending"
        else:
            return "new"
    
    def create_access_request(
        self,
        user_id: str,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        request_message: Optional[str] = None
    ) -> Optional[int]:
        """
        Create new access request
        
        Returns:
            Request ID if created, None if already exists
        """
        try:
            with get_db_session() as db:
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB: Check if already exists
                    existing = db.user_access_requests.find_one({"user_id": user_id})
                    
                    if existing:
                        logger.info(f"Access request already exists for user {user_id}")
                        return None
                    
                    # Create new request
                    request_doc = {
                        "user_id": user_id,
                        "username": username,
                        "first_name": first_name,
                        "last_name": last_name,
                        "status": "pending",
                        "requested_at": datetime.utcnow(),
                        "reviewed_at": None,
                        "reviewed_by": None,
                        "request_message": request_message,
                        "rejection_reason": None,
                        "last_activity": datetime.utcnow()
                    }
                    
                    result = db.user_access_requests.insert_one(request_doc)
                    request_id = result.inserted_id
                    
                    # Update cache
                    self._pending_cache[user_id] = request_doc['requested_at']
                    
                else:
                    # SQLite
                    from src.database.models import UserAccessRequest
                    
                    existing = db.query(UserAccessRequest).filter(
                        UserAccessRequest.user_id == user_id
                    ).first()
                    
                    if existing:
                        logger.info(f"Access request already exists for user {user_id}")
                        return None
                    
                    request = UserAccessRequest(
                        user_id=user_id,
                        username=username,
                        first_name=first_name,
                        last_name=last_name,
                        request_message=request_message,
                        status="pending"
                    )
                    
                    db.add(request)
                    db.flush()
                    request_id = request.id
                    
                    # Update cache
                    self._pending_cache[user_id] = request.requested_at
                
                logger.info(
                    f"Created access request {request_id} for user {user_id} "
                    f"({first_name} {last_name})"
                )
                
                return request_id
                
        except Exception as e:
            logger.error(f"Error creating access request: {e}")
            return None
    
    def approve_user(self, user_id: str, admin_user_id: str) -> bool:
        """
        Approve user access
        
        Args:
            user_id: User to approve
            admin_user_id: Admin who approved
        
        Returns:
            True if successful
        """
        try:
            with get_db_session() as db:
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB update
                    result = db.user_access_requests.update_one(
                        {"user_id": user_id},
                        {
                            "$set": {
                                "status": "approved",
                                "reviewed_at": datetime.utcnow(),
                                "reviewed_by": admin_user_id
                            }
                        }
                    )
                    
                    if result.matched_count == 0:
                        logger.warning(f"No access request found for user {user_id}")
                        return False
                    
                else:
                    # SQLite update
                    from src.database.models import UserAccessRequest
                    
                    request = db.query(UserAccessRequest).filter(
                        UserAccessRequest.user_id == user_id
                    ).first()
                    
                    if not request:
                        logger.warning(f"No access request found for user {user_id}")
                        return False
                    
                    request.status = "approved"
                    request.reviewed_at = datetime.utcnow()
                    request.reviewed_by = admin_user_id
                
                # Update cache
                self._approved_cache[user_id] = True
                self._pending_cache.pop(user_id, None)
                self._rejected_cache.pop(user_id, None)
                
                logger.info(f"✅ Approved user {user_id} by admin {admin_user_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error approving user: {e}")
            return False
    
    def reject_user(
        self,
        user_id: str,
        admin_user_id: str,
        reason: Optional[str] = None
    ) -> bool:
        """
        Reject user access
        
        Args:
            user_id: User to reject
            admin_user_id: Admin who rejected
            reason: Optional rejection reason
        
        Returns:
            True if successful
        """
        try:
            with get_db_session() as db:
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB update
                    result = db.user_access_requests.update_one(
                        {"user_id": user_id},
                        {
                            "$set": {
                                "status": "rejected",
                                "reviewed_at": datetime.utcnow(),
                                "reviewed_by": admin_user_id,
                                "rejection_reason": reason
                            }
                        }
                    )
                    
                    if result.matched_count == 0:
                        logger.warning(f"No access request found for user {user_id}")
                        return False
                    
                else:
                    # SQLite update
                    from src.database.models import UserAccessRequest
                    
                    request = db.query(UserAccessRequest).filter(
                        UserAccessRequest.user_id == user_id
                    ).first()
                    
                    if not request:
                        logger.warning(f"No access request found for user {user_id}")
                        return False
                    
                    request.status = "rejected"
                    request.reviewed_at = datetime.utcnow()
                    request.reviewed_by = admin_user_id
                    request.rejection_reason = reason
                
                # Update cache
                self._rejected_cache[user_id] = True
                self._pending_cache.pop(user_id, None)
                self._approved_cache.pop(user_id, None)
                
                logger.info(f"❌ Rejected user {user_id} by admin {admin_user_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error rejecting user: {e}")
            return False
    
    def get_pending_requests(self) -> List:
        """Get all pending access requests"""
        try:
            with get_db_session() as db:
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB query
                    requests_docs = list(db.user_access_requests.find(
                        {"status": "pending"}
                    ).sort("requested_at", 1))  # 1 = ascending
                    
                    return [doc_to_access_request(doc) for doc in requests_docs]
                    
                else:
                    # SQLite query
                    from src.database.models import UserAccessRequest
                    
                    requests = db.query(UserAccessRequest).filter(
                        UserAccessRequest.status == "pending"
                    ).order_by(UserAccessRequest.requested_at.asc()).all()
                    
                    db.expunge_all()
                    return requests
                    
        except Exception as e:
            logger.error(f"Error fetching pending requests: {e}")
            return []
    
    def get_request_by_user(self, user_id: str) -> Optional:
        """Get access request for specific user"""
        try:
            with get_db_session() as db:
                if settings.DATABASE_TYPE == "mongodb":
                    # MongoDB query
                    request_doc = db.user_access_requests.find_one({"user_id": user_id})
                    return doc_to_access_request(request_doc)
                    
                else:
                    # SQLite query
                    from src.database.models import UserAccessRequest
                    
                    request = db.query(UserAccessRequest).filter(
                        UserAccessRequest.user_id == user_id
                    ).first()
                    
                    if request:
                        db.expunge(request)
                    return request
                    
        except Exception as e:
            logger.error(f"Error fetching request: {e}")
            return None


# Global instance
access_manager = UserAccessManager()
