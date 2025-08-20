"""
User Context Management for Microsoft Entra ID Authentication
Provides user models and context management with security best practices.
"""

from typing import Optional, List, Dict, Any, TYPE_CHECKING
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum
import structlog
import re

if TYPE_CHECKING:
    from .jwt_auth import TokenClaims

logger = structlog.get_logger(__name__)


class UserRole(str, Enum):
    """User roles for authorization."""

    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"


class User(BaseModel):
    """
    User model based on Microsoft Entra ID token claims.
    Implements secure user representation with privacy considerations.
    """

    model_config = ConfigDict(frozen=True)  # Immutable for security

    # Core identity fields (from JWT)
    id: str = Field(..., description="User object ID from Entra ID")
    tenant_id: str = Field(..., description="Tenant ID")

    # Display information (optional, privacy-aware)
    display_name: Optional[str] = Field(None, description="User's display name")
    email: Optional[str] = Field(None, description="User's email address")
    username: Optional[str] = Field(
        None, description="User's UPN or preferred username"
    )

    # Authorization information
    scopes: List[str] = Field(default_factory=list, description="Token scopes")
    roles: List[UserRole] = Field(
        default_factory=lambda: [UserRole.USER], description="User roles"
    )

    # Metadata
    authenticated_at: datetime = Field(
        default_factory=datetime.utcnow, description="Authentication timestamp"
    )
    token_expires_at: Optional[datetime] = Field(
        None, description="Token expiration time"
    )

    @classmethod
    def from_token_claims(cls, claims: "TokenClaims") -> "User":
        """
        Create User instance from validated JWT token claims.
        Implements secure claim mapping with data validation.
        """
        from .jwt_auth import TokenClaims

        # Extract scopes
        scopes = []
        if claims.scp:
            scopes = [scope.strip() for scope in claims.scp.split() if scope.strip()]

        # Determine roles (basic implementation - extend as needed)
        roles = [UserRole.USER]

        # Convert exp timestamp to datetime
        token_expires_at = None
        if claims.exp:
            token_expires_at = datetime.fromtimestamp(claims.exp)

        # Prefer email from different claim fields
        email = claims.preferred_username or claims.unique_name or claims.upn

        user = cls(
            id=claims.oid,
            tenant_id=claims.tid,
            display_name=claims.name,
            email=email,
            username=claims.preferred_username,
            scopes=scopes,
            roles=roles,
            token_expires_at=token_expires_at,
        )
        logger.debug(
            "User created from token claims",
            user_id=user.id,
            tenant_id=user.tenant_id,
            scopes_count=len(user.scopes),
            has_email=bool(user.email),
        )

        return user

    def has_scope(self, scope: str) -> bool:
        """Check if user has specific scope."""
        return scope in self.scopes

    def has_any_scope(self, scopes: List[str]) -> bool:
        """Check if user has any of the specified scopes."""
        return any(scope in self.scopes for scope in scopes)

    def has_role(self, role: UserRole) -> bool:
        """Check if user has specific role."""
        return role in self.roles

    def has_any_role(self, roles: List[UserRole]) -> bool:
        """Check if user has any of the specified roles."""
        return any(role in self.roles for role in roles)

    def is_token_expired(self) -> bool:
        """Check if the user's token is expired."""
        if not self.token_expires_at:
            return False
        return datetime.utcnow() >= self.token_expires_at

    def get_unique_user_id(self) -> str:
        """
        Get a unique user identifier for resource naming.
        Uses the username portion of the email (before @) if available,
        otherwise falls back to the full user ID.

        Returns:
            str: Unique identifier suitable for Azure resource naming
        """
        if self.email:
            # Extract username portion before @ symbol
            username = self.email.split("@")[
                0
            ]  # Sanitize for Azure resource naming (alphanumeric and hyphens only)
            sanitized = re.sub(r"[^a-zA-Z0-9\-]", "", username.lower())
            if sanitized:
                logger.debug(
                    "Using email username as unique identifier",
                    original_email=self.email,
                    username=sanitized,
                    user_id=self.id,
                )
                return sanitized

        if self.username:
            # Extract username portion if username field is available            username = self.username.split('@')[0] if '@' in self.username else self.username
            sanitized = re.sub(r"[^a-zA-Z0-9\-]", "", username.lower())
            if sanitized:
                logger.debug(
                    "Using username field as unique identifier",
                    original_username=self.username,
                    username=sanitized,
                    user_id=self.id,
                )
                return sanitized

        # Fallback to original user ID if no email/username available
        logger.warning(
            "No email/username available, using full user ID", user_id=self.id
        )
        return self.id

    def to_dict(self, include_sensitive: bool = False) -> Dict[str, Any]:
        """
        Convert user to dictionary with privacy controls.

        Args:
            include_sensitive: Include sensitive fields like email and full scopes
        """
        data = {
            "id": self.id,
            "tenant_id": (
                self.tenant_id if include_sensitive else self.tenant_id[:8] + "..."
            ),
            "display_name": self.display_name,
            "roles": [role.value for role in self.roles],
            "authenticated_at": self.authenticated_at.isoformat(),
        }

        if include_sensitive:
            data.update(
                {
                    "email": self.email,
                    "username": self.username,
                    "scopes": self.scopes,
                    "token_expires_at": (
                        self.token_expires_at.isoformat()
                        if self.token_expires_at
                        else None
                    ),
                }
            )
        else:
            # Only include scope count for privacy
            data["scopes_count"] = len(self.scopes)

        return data


class UserSession(BaseModel):
    """
    User session information for tracking and security.
    Implements session management best practices.
    """

    user: User
    session_id: str = Field(..., description="Unique session identifier")
    ip_address: Optional[str] = Field(None, description="Client IP address")
    user_agent: Optional[str] = Field(None, description="Client user agent")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity: datetime = Field(default_factory=datetime.utcnow)

    def update_activity(self) -> None:
        """Update last activity timestamp."""
        self.last_activity = datetime.utcnow()

    def is_expired(self, timeout_minutes: int = 60) -> bool:
        """Check if session is expired based on inactivity."""
        from datetime import timedelta

        timeout = timedelta(minutes=timeout_minutes)
        return datetime.utcnow() - self.last_activity > timeout


class UserContext:
    """
    Thread-safe user context manager for request-scoped user information.
    Implements secure context management with proper cleanup.
    """

    def __init__(self):
        self._sessions: Dict[str, UserSession] = {}
        self._cleanup_interval = 3600  # 1 hour
        self._last_cleanup = datetime.utcnow()

    async def create_session(
        self,
        user: User,
        session_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> UserSession:
        """
        Create new user session with security tracking.
        """
        session = UserSession(
            user=user,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        self._sessions[session_id] = session

        # Check if this is the user's first session (worth logging at INFO)
        user_session_count = len(
            [s for s in self._sessions.values() if s.user.id == user.id]
        )

        if user_session_count == 1:
            # First session for this user - log at INFO level
            # Use friendly user identifier for consistent logging
            friendly_user_id = user.get_unique_user_id()
            logger.info(
                "New user session created",
                user_id=friendly_user_id,
                session_id=session_id,
                ip_address=ip_address,
            )
        else:
            # Additional session for existing user - log at DEBUG level
            friendly_user_id = user.get_unique_user_id()
            logger.debug(
                "Additional user session created",
                user_id=friendly_user_id,
                session_id=session_id,
                ip_address=ip_address,
                total_user_sessions=user_session_count,
            )

        # Periodic cleanup of expired sessions
        await self._cleanup_expired_sessions()

        return session

    async def get_session(self, session_id: str) -> Optional[UserSession]:
        """Get session by ID with activity update."""
        session = self._sessions.get(session_id)
        if session and not session.is_expired():
            session.update_activity()
            return session
        elif session:
            # Remove expired session
            await self.remove_session(session_id)
        return None

    async def remove_session(self, session_id: str) -> bool:
        """Remove session with logging."""
        session = self._sessions.pop(session_id, None)
        if session:
            friendly_user_id = session.user.get_unique_user_id()
            logger.info(
                "User session removed",
                user_id=friendly_user_id,
                session_id=session_id,
                reason="explicit_removal",
            )
            return True
        return False

    async def get_user_sessions(self, user_id: str) -> List[UserSession]:
        """Get all active sessions for a user."""
        return [
            session
            for session in self._sessions.values()
            if session.user.id == user_id and not session.is_expired()
        ]

    async def revoke_user_sessions(self, user_id: str) -> int:
        """Revoke all sessions for a user (security feature)."""
        user_sessions = await self.get_user_sessions(user_id)
        count = 0

        for session in user_sessions:
            if await self.remove_session(session.session_id):
                count += 1

        logger.warning("User sessions revoked", user_id=user_id, sessions_count=count)

        return count

    async def _cleanup_expired_sessions(self) -> None:
        """Clean up expired sessions periodically."""
        now = datetime.utcnow()

        # Only run cleanup if enough time has passed
        if (now - self._last_cleanup).total_seconds() < self._cleanup_interval:
            return

        expired_sessions = [
            session_id
            for session_id, session in self._sessions.items()
            if session.is_expired()
        ]

        for session_id in expired_sessions:
            session = self._sessions.pop(session_id, None)
            if session:
                friendly_user_id = session.user.get_unique_user_id()
                logger.info(
                    "Expired session cleaned up",
                    user_id=friendly_user_id,
                    session_id=session_id,
                    reason="timeout",
                )

        self._last_cleanup = now

        if expired_sessions:
            logger.info(
                "Session cleanup completed",
                cleaned_count=len(expired_sessions),
                active_count=len(self._sessions),
            )

    async def get_stats(self) -> Dict[str, Any]:
        """Get context statistics for monitoring."""
        await self._cleanup_expired_sessions()

        active_sessions = len(self._sessions)
        unique_users = len(set(session.user.id for session in self._sessions.values()))

        return {
            "active_sessions": active_sessions,
            "unique_users": unique_users,
            "last_cleanup": self._last_cleanup.isoformat(),
        }


# Global user context instance
_user_context: Optional[UserContext] = None


def get_user_context() -> UserContext:
    """
    Get global user context instance with lazy initialization.
    """
    global _user_context
    if _user_context is None:
        _user_context = UserContext()
    return _user_context
