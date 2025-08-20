/**
 * Authentication Service for Microsoft Entra ID v2.0
 * Handles authentication, token acquisition, and user management
 * Uses MSAL (Microsoft Authentication Library) for React
 */

import { PublicClientApplication } from "@azure/msal-browser";
import {
  loginRequest,
  silentRequest,
  graphRequest,
} from "../config/msalConfig";
import { logger } from "../utils/logger";

class AuthService {
  constructor() {
    this.msalInstance = null;
    this.account = null;
    this.tokenRefreshTimer = null;
    this.refreshAttempts = 0;
    this.maxRefreshAttempts = 3;
    this.isPageRefresh = this.detectPageRefresh();
  }

  /**
   * Detect if this is a page refresh vs fresh load
   */
  detectPageRefresh() {
    // Use performance navigation API to detect refresh
    if (performance.navigation) {
      return performance.navigation.type === performance.navigation.TYPE_RELOAD;
    }
    // Fallback for modern browsers
    if (performance.getEntriesByType) {
      const navigationType =
        performance.getEntriesByType("navigation")[0]?.type;
      return navigationType === "reload";
    }
    return false;
  }
  /**
   * Initialize the authentication service with MSAL instance
   * Attempts silent authentication first and sets up token refresh
   */
  async initialize(msalInstance) {
    if (!msalInstance) {
      throw new Error("MSAL instance is required for initialization");
    }

    this.msalInstance = msalInstance;

    try {
      // Handle any pending redirect results first
      await this.handleRedirectResult();
    } catch (error) {
      logger.warn(
        "No redirect result to handle or redirect handling failed:",
        error
      );
      // This is not necessarily an error - continue with initialization
    } // Try to get existing account
    this.account = this.msalInstance.getActiveAccount();

    // If no active account, check all accounts and set the first one as active
    if (!this.account) {
      const accounts = this.msalInstance.getAllAccounts();
      if (accounts.length > 0) {
        this.account = accounts[0];
        this.msalInstance.setActiveAccount(this.account);
        if (this.isPageRefresh) {
          logger.debug(
            "Restored account from session storage after page refresh"
          );
        }
      }
    }

    // Attempt silent token acquisition to validate the session
    if (this.account) {
      try {
        const success = await this.attemptSilentLogin();
        if (success) {
          // Start proactive token refresh for sessionStorage
          this.startTokenRefreshTimer();
          if (this.isPageRefresh) {
            logger.info("Session restored successfully after page refresh");
          } else {
            logger.debug("Authentication session validated");
          }
        }
      } catch (error) {
        logger.warn(
          "Silent token acquisition failed during initialization:",
          error
        );
        // Don't clear the account immediately - let the user try interactive auth if needed
      }
    } else {
      if (this.isPageRefresh) {
        logger.info(
          "No session found after page refresh - user will need to sign in again",
          {
            action: "initialize",
            status: "no_session",
            page_refresh: true,
          }
        );
      } else {
        logger.info("No existing session found - user will need to sign in", {
          action: "initialize",
          status: "no_session",
          page_refresh: false,
        });
      }
    }
  }
  /**
   * Check if user is authenticated
   */
  isAuthenticated() {
    return this.account !== null && this.account !== undefined;
  }
  /**
   * Attempt silent authentication without user interaction
   * Returns true if successful, false if user interaction is required
   */
  async attemptSilentLogin() {
    if (this.account) {
      // Validate existing account with a token request
      try {
        const silentRequestWithAccount = {
          ...silentRequest,
          account: this.account,
        };
        await this.msalInstance.acquireTokenSilent(silentRequestWithAccount);

        logger.debug(
          "Silent authentication successful - existing account validated",
          {
            action: "silent_login",
            status: "success",
            method: "existing_account",
            user_id: this.account.localAccountId,
          }
        );

        return true; // Account is still valid
      } catch (error) {
        logger.warn(
          "Existing account validation failed, trying account discovery",
          {
            action: "silent_login",
            status: "retry",
            method: "existing_account",
            error_message: error.message,
          }
        );
        // Continue with account discovery below
      }
    }

    const accounts = this.msalInstance.getAllAccounts();
    if (accounts.length === 0) {
      logger.debug("Silent authentication failed - no cached accounts", {
        action: "silent_login",
        status: "failed",
        method: "account_discovery",
        reason: "no_accounts",
      });
      return false; // No cached accounts
    }

    // Try the first account
    const account = accounts[0];
    this.msalInstance.setActiveAccount(account);
    this.account = account;

    try {
      // Test if we can get a token silently
      const silentRequestWithAccount = {
        ...silentRequest,
        account: account,
      };

      await this.msalInstance.acquireTokenSilent(silentRequestWithAccount);

      logger.info("Silent authentication successful - account discovered", {
        action: "silent_login",
        status: "success",
        method: "account_discovery",
        user_id: account.localAccountId,
        tenant_id: account.tenantId,
      });

      return true; // Silent authentication successful
    } catch (error) {
      logger.warn("Silent authentication failed - interactive required", {
        action: "silent_login",
        status: "failed",
        method: "account_discovery",
        error_message: error.message,
        error_code: error.errorCode,
      });

      this.account = null;
      this.msalInstance.setActiveAccount(null);
      return false; // Need interactive authentication
    }
  }
  /**
   * Start proactive token refresh timer for sessionStorage
   * Refreshes tokens every 50 minutes (before 1-hour expiry)
   */
  startTokenRefreshTimer() {
    // Clear any existing timer
    if (this.tokenRefreshTimer) {
      clearInterval(this.tokenRefreshTimer);
    } // Refresh every 50 minutes (3000000 ms) for sessionStorage
    this.tokenRefreshTimer = setInterval(async () => {
      // Only refresh if page is visible (performance optimization)
      if (!document.hidden) {
        await this.refreshTokenSilently();
      }
    }, 50 * 60 * 1000);

    logger.debug(
      "Token refresh timer started - will refresh every 50 minutes",
      {
        action: "token_refresh_timer",
        status: "started",
        interval_minutes: 50,
      }
    );
  }

  /**
   * Stop the token refresh timer
   */ stopTokenRefreshTimer() {
    if (this.tokenRefreshTimer) {
      clearInterval(this.tokenRefreshTimer);
      this.tokenRefreshTimer = null;
      logger.debug("Token refresh timer stopped", {
        action: "token_refresh_timer",
        status: "stopped",
      });
    }
  }
  /**
   * Refresh token silently without user interaction
   */
  async refreshTokenSilently() {
    if (!this.account) {
      logger.warn("Token refresh skipped - no account available", {
        action: "token_refresh",
        status: "skipped",
        reason: "no_account",
      });
      return false;
    }

    try {
      const silentRequestWithAccount = {
        ...silentRequest,
        account: this.account,
      };

      const response = await this.msalInstance.acquireTokenSilent(
        silentRequestWithAccount
      );
      this.refreshAttempts = 0; // Reset retry counter on success

      logger.debug("Token refreshed silently", {
        action: "token_refresh",
        status: "success",
        user_id: this.account.localAccountId,
        attempt: this.refreshAttempts,
      });

      return true;
    } catch (error) {
      this.refreshAttempts++;

      logger.warn("Silent token refresh failed", {
        action: "token_refresh",
        status: "failed",
        user_id: this.account.localAccountId,
        attempt: this.refreshAttempts,
        max_attempts: this.maxRefreshAttempts,
        error_message: error.message,
        error_code: error.errorCode,
      });

      // If we've failed multiple times, the session may be expired
      if (this.refreshAttempts >= this.maxRefreshAttempts) {
        logger.error(
          "Maximum token refresh attempts reached - session expired",
          {
            action: "token_refresh",
            status: "expired",
            user_id: this.account.localAccountId,
            attempts: this.refreshAttempts,
          }
        );

        this.stopTokenRefreshTimer();
        // Don't automatically trigger interactive auth - let the next API call handle it
        return false;
      }

      return false;
    }
  }

  /**
   * Get current authenticated user account
   */
  getAccount() {
    if (!this.account) {
      this.account = this.msalInstance.getActiveAccount();
    }
    return this.account;
  }

  /**
   * Get current user information
   */
  getCurrentUser() {
    const account = this.getAccount();
    if (!account) {
      return null;
    }

    return {
      id: account.localAccountId,
      email: account.username,
      name: account.name || account.username,
      tenantId: account.tenantId,
      homeAccountId: account.homeAccountId,
    };
  }
  /**
   * Perform interactive login
   */
  async login() {
    try {
      logger.info("User login started", {
        action: "user_login",
        method: "popup",
      });

      const loginResponse = await this.msalInstance.loginPopup(loginRequest);
      this.account = loginResponse.account;
      this.msalInstance.setActiveAccount(this.account);

      // Start token refresh timer for memory-only storage
      this.startTokenRefreshTimer();

      logger.info("User login successful", {
        action: "user_login",
        status: "success",
        user_id: this.account.localAccountId,
        tenant_id: this.account.tenantId,
      });

      return loginResponse;
    } catch (error) {
      logger.error("Authentication login failed", {
        action: "login",
        status: "error",
        method: "popup",
        error_message: error.message,
        error_code: error.errorCode,
      });
      throw error;
    }
  }
  /**
   * Perform logout
   */
  async logout() {
    try {
      logger.info("User logout started", {
        action: "user_logout",
        user_id: this.account?.localAccountId,
      });

      // Stop token refresh timer
      this.stopTokenRefreshTimer();

      const logoutRequest = {
        account: this.account,
        postLogoutRedirectUri:
          process.env.REACT_APP_AZURE_POST_LOGOUT_REDIRECT_URI ||
          window.location.origin,
      };

      await this.msalInstance.logoutPopup(logoutRequest);
      this.account = null;
      this.refreshAttempts = 0;

      logger.info("User logout successful", {
        action: "user_logout",
      });
    } catch (error) {
      logger.error("Authentication logout failed", {
        action: "logout",
        status: "error",
        method: "popup",
        error_message: error.message,
        error_code: error.errorCode,
      });
      throw error;
    }
  }
  /**
   * Get access token for API calls
   * Enhanced for sessionStorage with silent-only token acquisition
   */
  async getAccessToken() {
    if (!this.account) {
      // Try to get account from MSAL instance
      this.account = this.msalInstance.getActiveAccount();

      if (!this.account) {
        const accounts = this.msalInstance.getAllAccounts();
        if (accounts.length > 0) {
          this.account = accounts[0];
          this.msalInstance.setActiveAccount(this.account);
        } else {
          throw new Error("No authenticated user found. Please sign in.");
        }
      }
    }

    try {
      // Try silent token acquisition first
      const silentRequestWithAccount = {
        ...silentRequest,
        account: this.account,
      };
      const response = await this.msalInstance.acquireTokenSilent(
        silentRequestWithAccount
      );
      return response.accessToken;
    } catch (error) {
      logger.warn("Silent token acquisition failed during getAccessToken", {
        action: "get_access_token",
        status: "silent_failed",
        error_message: error.message,
        error_code: error.errorCode,
      });

      // For sessionStorage, we still avoid interactive prompts for security
      // Instead, we'll throw an error that the calling code can handle
      if (
        error.name === "InteractionRequiredAuthError" ||
        error.errorCode === "interaction_required" ||
        error.errorCode === "consent_required" ||
        error.errorCode === "login_required"
      ) {
        logger.warn("Token expired and interactive authentication required", {
          action: "get_access_token",
          status: "interaction_required",
          error_code: error.errorCode,
        });

        // Clear the account since it's no longer valid
        this.account = null;
        this.msalInstance.setActiveAccount(null);
        this.stopTokenRefreshTimer();

        // Throw a specific error that the UI can catch and handle
        const authError = new Error(
          "Authentication session expired. Please sign in again."
        );
        authError.name = "AuthenticationExpiredError";
        authError.requiresInteraction = true;
        throw authError;
      } else {
        // For other errors, just throw
        throw error;
      }
    }
  }

  /**
   * Get user profile from Microsoft Graph (optional)
   */
  async getUserProfile() {
    try {
      const token = await this.getGraphToken();
      const response = await fetch("https://graph.microsoft.com/v1.0/me", {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error("Failed to fetch user profile");
      }
      return await response.json();
    } catch (error) {
      logger.error("Failed to get user profile from Graph API", {
        action: "get_user_profile",
        status: "error",
        error_message: error.message,
      });
      throw error;
    }
  }

  /**
   * Get Microsoft Graph API token
   */
  async getGraphToken() {
    if (!this.account) {
      throw new Error("No authenticated user found");
    }

    try {
      const graphRequestWithAccount = {
        ...graphRequest,
        account: this.account,
      };
      const response = await this.msalInstance.acquireTokenSilent(
        graphRequestWithAccount
      );
      return response.accessToken;
    } catch (error) {
      logger.warn(
        "Silent Graph token acquisition failed, attempting interactive",
        {
          action: "get_graph_token",
          status: "silent_failed",
          error_message: error.message,
        }
      );

      try {
        const response = await this.msalInstance.acquireTokenPopup(
          graphRequest
        );
        return response.accessToken;
      } catch (interactiveError) {
        logger.error("Interactive Graph token acquisition failed", {
          action: "get_graph_token",
          status: "interactive_failed",
          error_message: interactiveError.message,
        });
        throw interactiveError;
      }
    }
  }

  /**
   * Handle authentication result (for redirect scenarios)
   */
  async handleRedirectResult() {
    try {
      const response = await this.msalInstance.handleRedirectPromise();
      if (response) {
        this.account = response.account;
        this.msalInstance.setActiveAccount(this.account);
      }
      return response;
    } catch (error) {
      logger.error("Handle redirect result failed", {
        action: "handle_redirect_result",
        status: "error",
        error_message: error.message,
      });
      throw error;
    }
  }

  /**
   * Get all accounts (for multi-account scenarios)
   */
  getAllAccounts() {
    return this.msalInstance.getAllAccounts();
  }
  /**
   * Set active account
   */
  setActiveAccount(account) {
    this.account = account;
    this.msalInstance.setActiveAccount(account);
  }

  /**
   * Cleanup method to call when the application is closing
   */
  cleanup() {
    this.stopTokenRefreshTimer();
  }
}

// Create and export singleton instance
const authService = new AuthService();
export default authService;
