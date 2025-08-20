"""
Microsoft Entra ID JWT Authentication for FastAPI
Validates JWT tokens from Microsoft Entra ID V2 endpoints with proper error handling and security.
"""

import jwt
import httpx
import asyncio
import re
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from functools import lru_cache
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import logging
import structlog

logger = structlog.get_logger(__name__)


class JWTConfig(BaseModel):
    """JWT Configuration from environment variables."""

    algorithm: str = "RS256"
    audience: str
    issuer: str
    jwks_uri: str
    leeway: int = 60  # seconds
    cache_ttl: int = 3600  # 1 hour


class JWKSKeys(BaseModel):
    """JWKS response model."""

    keys: List[Dict[str, Any]]


class TokenClaims(BaseModel):
    """Extracted JWT token claims."""

    sub: str  # Subject (user object ID)
    oid: str  # Object ID (same as sub in v2 tokens)
    tid: str  # Tenant ID
    aud: str  # Audience
    iss: str  # Issuer
    exp: int  # Expiration time
    iat: int  # Issued at time
    scp: Optional[str] = None  # Scopes (space-separated)
    name: Optional[str] = None  # Display name
    preferred_username: Optional[str] = None  # Email
    unique_name: Optional[str] = None  # UPN (v1 tokens)
    upn: Optional[str] = None  # User Principal Name


class JWTAuthenticator:
    """
    Microsoft Entra ID JWT token authenticator with caching and error handling.
    Implements Azure security best practices for token validation.
    """

    def __init__(self, config: JWTConfig):
        self.config = config
        self._jwks_cache: Optional[Dict[str, Any]] = None
        self._cache_expires: Optional[datetime] = None
        self.security = HTTPBearer(
            scheme_name="Microsoft Entra ID Bearer Token",
            description="JWT token from Microsoft Entra ID",
        )

    async def get_jwks_keys(self) -> Dict[str, Any]:
        """
        Retrieve JWKS keys from Microsoft with caching and error handling.
        Uses exponential backoff for reliability.
        """
        now = datetime.utcnow()

        # Return cached keys if still valid
        if self._jwks_cache and self._cache_expires and now < self._cache_expires:
            return self._jwks_cache

        # Fetch new keys with retry logic
        max_retries = 3
        base_delay = 1

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(10.0), follow_redirects=True
                ) as client:
                    logger.debug(
                        "Fetching JWKS keys",
                        uri=self.config.jwks_uri,
                        attempt=attempt + 1,
                    )

                    response = await client.get(self.config.jwks_uri)
                    response.raise_for_status()

                    jwks_data = response.json()

                    # Validate JWKS structure
                    jwks = JWKSKeys(**jwks_data)
                    # Cache the keys
                    self._jwks_cache = {
                        key["kid"]: key for key in jwks.keys if "kid" in key
                    }
                    self._cache_expires = now + timedelta(seconds=self.config.cache_ttl)

                    logger.debug(
                        "JWKS keys cached successfully",
                        keys_count=len(self._jwks_cache),
                        cache_expires=self._cache_expires,
                    )

                    return self._jwks_cache

            except httpx.HTTPStatusError as e:
                logger.error(
                    "HTTP error fetching JWKS",
                    status_code=e.response.status_code,
                    response_text=e.response.text,
                )
            except httpx.RequestError as e:
                logger.error("Network error fetching JWKS", error=str(e))
            except Exception as e:
                logger.error("Unexpected error fetching JWKS", error=str(e))

            # Exponential backoff (except on last attempt)
            if attempt < max_retries - 1:
                delay = base_delay * (2**attempt)
                logger.info("Retrying JWKS fetch", delay=delay)
                await asyncio.sleep(delay)

        # If all retries failed, raise an exception
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch JWT validation keys from Microsoft Entra ID",
        )

    def get_signing_key(
        self, token_header: Dict[str, Any], jwks_keys: Dict[str, Any]
    ) -> Any:
        """
        Extract the signing key from JWKS based on token header.
        Implements proper key selection with security validation.
        """
        kid = token_header.get("kid")
        if not kid:
            logger.error("Token missing 'kid' header")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing key identifier",
            )

        if kid not in jwks_keys:
            logger.error(
                "Key ID not found in JWKS",
                kid=kid,
                available_kids=list(jwks_keys.keys()),
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token key not found in JWKS",
            )

        jwk = jwks_keys[kid]

        # Validate key type and use
        if jwk.get("kty") != "RSA":
            logger.error("Unsupported key type", kty=jwk.get("kty"))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Unsupported key type"
            )

        if "sig" not in jwk.get("use", "sig"):
            logger.error("Key not for signature", use=jwk.get("use"))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Key not intended for signature verification",
            )

        try:
            # Convert JWK to PEM format for PyJWT
            return jwt.algorithms.RSAAlgorithm.from_jwk(jwk)
        except Exception as e:
            logger.error("Failed to construct signing key", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid signing key format",
            )

    async def validate_token(self, token: str) -> TokenClaims:
        """
        Validate JWT token against Microsoft Entra ID with comprehensive security checks.
        Returns validated token claims with proper error handling.
        """
        try:
            # Decode header without verification to get key ID
            try:
                header = jwt.get_unverified_header(token)
            except jwt.InvalidTokenError as e:
                logger.error("Invalid token header", error=str(e))
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token format",
                )

            # Get JWKS keys
            jwks_keys = await self.get_jwks_keys()

            # Get signing key
            signing_key = self.get_signing_key(
                header, jwks_keys
            )  # Decode and validate token with multi-tenant support
            try:
                # For multi-tenant apps, we need to validate issuer differently per Microsoft docs:
                # https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens#multitenant-applications
                # The issuer will be tenant-specific: https://login.microsoftonline.com/{tenant_id}/v2.0

                # First decode without validation to get tenant info
                unverified_payload = jwt.decode(
                    token,
                    options={
                        "verify_signature": False,
                        "verify_exp": False,
                        "verify_aud": False,
                        "verify_iss": False,
                    },
                )  # Extract and validate tenant ID from the unverified payload
                tenant_id = unverified_payload.get("tid")
                if not tenant_id:
                    logger.error("Token missing tenant ID (tid) claim")
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid token: missing tenant information",
                    )

                # Validate token version - only accept v2.0 tokens for frontend compatibility
                token_version = unverified_payload.get("ver", "1.0")
                if token_version != "2.0":
                    logger.error(
                        "Unsupported token version - only v2.0 tokens are supported",
                        version=token_version,
                        tenant_id=tenant_id,
                    )
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Only Microsoft Entra ID v2.0 tokens are supported. Please use v2.0 endpoints for token acquisition.",
                    )

                # Validate that tid claim is a GUID (per Microsoft best practices)
                import re

                guid_pattern = re.compile(
                    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
                    re.IGNORECASE,
                )
                if not guid_pattern.match(tenant_id):
                    logger.error("Invalid tenant ID format", tenant_id=tenant_id)
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid token: invalid tenant identifier format",
                    )  # Construct the expected tenant-specific issuer (per Microsoft specs)
                tenant_specific_issuer = (
                    f"https://login.microsoftonline.com/{tenant_id}/v2.0"
                )
                # Debug logging for audience validation (only in debug mode)
                token_audience = unverified_payload.get("aud")
                logger.debug(
                    "Token validation debug",
                    expected_audience=self.config.audience,
                    token_audience=token_audience,
                    tenant_id=tenant_id,
                    issuer=tenant_specific_issuer,
                )

                # Now validate with the tenant-specific issuer
                payload = jwt.decode(
                    token,
                    signing_key,
                    algorithms=[self.config.algorithm],
                    audience=self.config.audience,
                    issuer=tenant_specific_issuer,
                    leeway=self.config.leeway,
                    options={
                        "verify_signature": True,
                        "verify_exp": True,
                        "verify_aud": True,
                        "verify_iss": True,
                        "require_exp": True,
                        "require_aud": True,
                        "require_iss": True,
                    },
                )

                # Additional Microsoft best practice validations
                # Verify the actual issuer claim matches the expected format exactly
                actual_issuer = payload.get("iss")
                if actual_issuer != tenant_specific_issuer:
                    logger.error(
                        "Issuer claim validation failed",
                        expected=tenant_specific_issuer,
                        actual=actual_issuer,
                    )
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token issuer validation failed",
                    )

                # Verify the tid claim in payload matches what we extracted
                payload_tenant_id = payload.get("tid")
                if payload_tenant_id != tenant_id:
                    logger.error(
                        "Tenant ID mismatch between header extraction and payload",
                        extracted=tenant_id,
                        payload=payload_tenant_id,
                    )
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token tenant validation failed",
                    )

                logger.debug(
                    "v2.0 Token validated successfully for multi-tenant access",
                    tenant_id=tenant_id,
                    user_id=payload.get("oid"),
                    issuer=tenant_specific_issuer,
                    token_version="2.0",
                )
            except jwt.ExpiredSignatureError:
                logger.warning("Token expired")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
                )
            except jwt.InvalidAudienceError:
                logger.error("Invalid audience", expected=self.config.audience)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token audience mismatch",
                )
            except jwt.InvalidIssuerError:
                logger.error("Invalid issuer", expected=self.config.issuer)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token issuer mismatch",
                )
            except jwt.InvalidTokenError as e:
                logger.error("Token validation failed", error=str(e))
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
                )

            # Extract and validate claims
            try:
                claims = TokenClaims(**payload)

                # Additional security validations
                if not claims.oid:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token missing user identifier",
                    )

                # Validate scopes if required
                if hasattr(self, "required_scopes") and self.required_scopes:
                    token_scopes = set((claims.scp or "").split())
                    if not any(scope in token_scopes for scope in self.required_scopes):
                        logger.warning(
                            "Insufficient scopes",
                            token_scopes=token_scopes,
                            required_scopes=self.required_scopes,
                        )
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Insufficient permissions",
                        )
                # Only log successful validation once per session
                logger.debug(
                    "Token validated successfully",
                    user_id=claims.oid,
                    tenant_id=claims.tid,
                    scopes=claims.scp,
                )

                return claims

            except Exception as e:
                logger.error("Claims validation failed", error=str(e))
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token claims",
                )

        except HTTPException:
            # Re-raise HTTP exceptions as-is
            raise
        except Exception as e:
            # Catch any unexpected errors
            logger.error("Unexpected error during token validation", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authentication service error",
            )

    async def authenticate(
        self, credentials: HTTPAuthorizationCredentials
    ) -> TokenClaims:
        """
        Main authentication method for FastAPI dependency.
        """
        if not credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing authentication token",
            )

        return await self.validate_token(credentials.credentials)


@lru_cache()
def get_jwt_config() -> JWTConfig:
    """
    Get JWT configuration from centralized settings.
    Uses the JWT-specific settings for token validation, separate from resource access credentials.
    """
    from ..config.rag_config import config

    # Replace tenant placeholder in issuer if needed
    issuer = config.jwt_issuer
    if "{tenant_id}" in issuer:
        issuer = issuer.replace("{tenant_id}", config.jwt_azure_tenant_id)

    return JWTConfig(
        audience=config.jwt_azure_audience,
        issuer=issuer,
        jwks_uri=config.jwks_uri,
        algorithm=config.jwt_algorithm,
        leeway=config.jwt_leeway,
        cache_ttl=300,  # 5 minutes cache for JWKS
    )


# Global authenticator instance
_authenticator: Optional[JWTAuthenticator] = None


def get_authenticator() -> JWTAuthenticator:
    """
    Get global JWT authenticator instance with lazy initialization.
    """
    global _authenticator
    if _authenticator is None:
        config = get_jwt_config()
        _authenticator = JWTAuthenticator(config)
    return _authenticator
