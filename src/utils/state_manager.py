"""
Conversation state manager for multi-step flows
Tracks user state (waiting for name, mobile, session choice, etc.)
"""
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from src.utils.logger import logger


class StateManager:
    """In-memory state manager for conversation flows"""
    
    def __init__(self):
        """Initialize state storage"""
        self._states: Dict[str, Dict[str, Any]] = {}
        self._state_timeout = timedelta(minutes=10)  # State expires after 10 min
    
    def set_state(
        self,
        user_id: str,
        state: str,
        data: Optional[Dict[str, Any]] = None
    ):
        """
        Set user state
        
        Args:
            user_id: Telegram user ID
            state: State name (e.g., 'awaiting_name', 'awaiting_mobile')
            data: Additional data to store with state
        """
        self._states[user_id] = {
            "state": state,
            "data": data or {},
            "timestamp": datetime.utcnow()
        }
        logger.info(f"Set state for user {user_id}: {state} with data: {data}")
    
    def get_state(self, user_id: str) -> Optional[str]:
        """
        Get current state for user
        
        Returns:
            State name or None if no state/expired
        """
        if user_id not in self._states:
            return None
        
        state_info = self._states[user_id]
        
        # Check if state expired
        if datetime.utcnow() - state_info["timestamp"] > self._state_timeout:
            logger.warning(f"State expired for user {user_id}")
            self.clear_state(user_id)
            return None
        
        return state_info["state"]
    
    def get_state_data(self, user_id: str) -> Dict[str, Any]:
        """Get data associated with current state"""
        if user_id not in self._states:
            logger.warning(f"No state data found for user {user_id}")
            return {}
        
        data = self._states[user_id].get("data", {})
        logger.info(f"Retrieved state data for user {user_id}: {data}")
        return data
    
    def update_state_data(self, user_id: str, key: str, value: Any):
        """Update specific key in state data"""
        if user_id in self._states:
            self._states[user_id]["data"][key] = value
            self._states[user_id]["timestamp"] = datetime.utcnow()  # Refresh timeout
            logger.info(f"Updated state data for user {user_id}: {key}={value}")
        else:
            logger.warning(f"Cannot update state data - no state for user {user_id}")
    
    def clear_state(self, user_id: str):
        """Clear state for user"""
        if user_id in self._states:
            logger.info(f"Cleared state for user {user_id}")
            del self._states[user_id]
    
    def is_in_flow(self, user_id: str) -> bool:
        """Check if user is in a multi-step flow"""
        state = self.get_state(user_id)
        return state is not None


# Global state manager instance
state_manager = StateManager()
