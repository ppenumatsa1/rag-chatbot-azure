"""
FastAPI Authentication Dependencies for Microsoft Entra ID
Provides secure dependency injection for authentication and authorization.
"""

from typing import Optional, List, Annotated
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials
import uuid
import structlog

from .jwt_auth import get_authenticator, JWTAuthenticator, TokenClaims
from .user_context import User, UserSession, get_user_context, UserContext, UserRole

logger = structlog.get_logger(__name__)


class AuthenticationError(HTTPException):
    """Custom authentication error for better error handling."""

    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class AuthorizationError(HTTPException):
    """Custom authorization error for better error handling."""

    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


async def get_token_claims(
    credentials: Annotated[
        HTTPAuthorizationCredentials, Depends(get_authenticator().security)
    ],
) -> TokenClaims:
    """
    FastAPI dependency to extract and validate JWT token claims.

    Raises:
        AuthenticationError: If token is invalid or missing

    """
    try:
        authenticator = get_authenticator()
        claims = await authenticator.authenticate(credentials)

        logger.debug(
            "Token claims extracted successfully",
            user_id=claims.oid,
            tenant_id=claims.tid,
        )

        return claims

    except HTTPException as e:
        logger.warning(
            "Authentication failed", status_code=e.status_code, detail=e.detail
        )
        raise AuthenticationError(e.detail)
    except Exception as e:
        logger.error("Unexpected authentication error", error=str(e))
        raise AuthenticationError("Authentication service error")


async def get_current_user(
    request: Request, claims: Annotated[TokenClaims, Depends(get_token_claims)]
) -> User:
    """
    FastAPI dependency to get the current authenticated user.
    Reuses existing session or creates new one for tracking and security.

    Raises:
        AuthenticationError: If user creation fails
    """
    try:
        # Create user from claims
        user = User.from_token_claims(claims)
        user_context = get_user_context()

        # Extract client information for security tracking
        ip_address = getattr(request.client, "host", None) if request.client else None
        user_agent = request.headers.get("user-agent")

        # Check for existing active sessions for this user
        existing_sessions = await user_context.get_user_sessions(user.id)

        # Try to reuse an existing session from the same IP if available
        reused_session = None
        for session in existing_sessions:
            if session.ip_address == ip_address:
                session.update_activity()
                reused_session = session
                break

        if reused_session:
            logger.debug(
                "Reusing existing user session",
                user_id=user.id,
                session_id=reused_session.session_id,
                ip_address=ip_address,
            )
        else:
            # Create new session only if no suitable session exists
            session_id = str(uuid.uuid4())
            await user_context.create_session(
                user=user,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            logger.debug(
                "New user session established",
                user_id=user.id,
                session_id=session_id,
                ip_address=ip_address,
            )

        return user

    except Exception as e:
        logger.error("Failed to create current user", error=str(e))
        raise AuthenticationError("User context creation failed")


async def get_optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        get_authenticator().security
    ),
) -> Optional[User]:
    """
    FastAPI dependency for optional authentication.
    Returns None if no valid token is provided.

    Useful for endpoints that work with or without authentication.
    """
    if not credentials:
        return None

    try:
        authenticator = get_authenticator()
        claims = await authenticator.authenticate(credentials)
        user = User.from_token_claims(claims)

        # Create session for authenticated optional users too
        user_context = get_user_context()
        ip_address = getattr(request.client, "host", None) if request.client else None
        user_agent = request.headers.get("user-agent")

        # Check for existing active sessions for this user
        existing_sessions = await user_context.get_user_sessions(user.id)

        # Try to reuse an existing session from the same IP if available
        reused_session = None
        for session in existing_sessions:
            if session.ip_address == ip_address:
                session.update_activity()
                reused_session = session
                break

        if not reused_session:
            # Create new session only if no suitable session exists
            session_id = str(uuid.uuid4())
            await user_context.create_session(
                user=user,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            logger.debug(
                "Optional user session established",
                user_id=user.id,
                session_id=session_id,
            )
        else:
            logger.debug(
                "Optional user reusing session",
                user_id=user.id,
                session_id=reused_session.session_id,
            )

        return user

    except Exception as e:
        logger.warning("Optional authentication failed", error=str(e))
        return None


def require_scopes(*required_scopes: str):
    """
    Dependency factory for scope-based authorization.

    Usage:
        @app.get("/protected", dependencies=[Depends(require_scopes("read", "write"))])

    Args:
        *required_scopes: Scopes that the user must have (OR logic)
    """

    async def check_scopes(user: Annotated[User, Depends(get_current_user)]) -> User:
        if not required_scopes:
            return user

        if not user.has_any_scope(list(required_scopes)):
            logger.warning(
                "Insufficient scopes",
                user_id=user.id,
                user_scopes=user.scopes,
                required_scopes=required_scopes,
            )
            raise AuthorizationError(f"Required scopes: {', '.join(required_scopes)}")

        logger.info(
            "Scope authorization successful",
            user_id=user.id,
            matched_scopes=[s for s in required_scopes if user.has_scope(s)],
        )

        return user

    return check_scopes


def require_roles(*required_roles: UserRole):
    """
    Dependency factory for role-based authorization.

    Usage:
        @app.get("/admin", dependencies=[Depends(require_roles(UserRole.ADMIN))])

    Args:
        *required_roles: Roles that the user must have (OR logic)
    """

    async def check_roles(user: Annotated[User, Depends(get_current_user)]) -> User:
        if not required_roles:
            return user

        if not user.has_any_role(list(required_roles)):
            logger.warning(
                "Insufficient roles",
                user_id=user.id,
                user_roles=[r.value for r in user.roles],
                required_roles=[r.value for r in required_roles],
            )
            raise AuthorizationError(
                f"Required roles: {', '.join(r.value for r in required_roles)}"
            )

        logger.info(
            "Role authorization successful",
            user_id=user.id,
            matched_roles=[r for r in required_roles if user.has_role(r)],
        )

        return user

    return check_roles


def require_scope_and_role(required_scope: str, required_role: UserRole):
    """
    Dependency factory for combined scope and role authorization (AND logic).

    Usage:
        @app.get("/admin-write", dependencies=[Depends(require_scope_and_role("write", UserRole.ADMIN))])
    """

    async def check_scope_and_role(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        # Check scope
        if not user.has_scope(required_scope):
            logger.warning(
                "Missing required scope",
                user_id=user.id,
                required_scope=required_scope,
                user_scopes=user.scopes,
            )
            raise AuthorizationError(f"Required scope: {required_scope}")

        # Check role
        if not user.has_role(required_role):
            logger.warning(
                "Missing required role",
                user_id=user.id,
                required_role=required_role.value,
                user_roles=[r.value for r in user.roles],
            )
            raise AuthorizationError(f"Required role: {required_role.value}")

        logger.info(
            "Combined authorization successful",
            user_id=user.id,
            scope=required_scope,
            role=required_role.value,
        )

        return user

    return check_scope_and_role


async def get_user_session(
    request: Request, user: Annotated[User, Depends(get_current_user)]
) -> UserSession:
    """
    FastAPI dependency to get the current user session.
    Useful for tracking and security features.
    """
    user_context = get_user_context()

    # Try to find session by user ID (latest session)
    sessions = await user_context.get_user_sessions(user.id)

    if not sessions:
        # Create new session if none found
        session_id = str(uuid.uuid4())
        ip_address = getattr(request.client, "host", None) if request.client else None
        user_agent = request.headers.get("user-agent")

        session = await user_context.create_session(
            user=user,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        logger.info(
            "New session created for user", user_id=user.id, session_id=session_id
        )

        return session

    # Return the most recent session
    latest_session = max(sessions, key=lambda s: s.last_activity)
    latest_session.update_activity()

    return latest_session


# Pre-configured common dependencies
RequireAuthentication = Depends(get_current_user)
RequireAdminRole = Depends(require_roles(UserRole.ADMIN))
RequireAccessScope = Depends(require_scopes("access_as_user"))
OptionalAuthentication = Depends(get_optional_user)
