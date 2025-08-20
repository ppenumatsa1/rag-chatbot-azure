/**
 * Microsoft Authentication Library (MSAL) Configuration
 * For Microsoft Entra ID v2.0 multi-tenant support
 */

import { LogLevel } from "@azure/msal-browser";
import { logger } from "../utils/logger";

// MSAL Configuration for Microsoft Entra ID v2.0
export const msalConfig = {
  auth: {
    // Multi-tenant authority - allows users from any Azure AD tenant
    authority: process.env.REACT_APP_AZURE_AUTHORITY,

    // Client ID from your Azure App Registration
    clientId: process.env.REACT_APP_AZURE_CLIENT_ID,

    // Redirect URI - where Microsoft will redirect after authentication
    redirectUri: process.env.REACT_APP_AZURE_REDIRECT_URI,

    // Post logout redirect URI
    postLogoutRedirectUri: process.env.REACT_APP_AZURE_POST_LOGOUT_REDIRECT_URI,

    // Enable multi-tenant support
    knownAuthorities: [],
    cloudDiscoveryMetadata: "",
    authorityMetadata: "",
  },
  cache: {
    // Cache location: 'memory', 'sessionStorage', or 'localStorage'
    cacheLocation: process.env.REACT_APP_MSAL_CACHE_LOCATION,
    // Store auth state in cookie for page refresh handling
    storeAuthStateInCookie:
      process.env.REACT_APP_MSAL_STORE_AUTH_STATE_IN_COOKIE === "true",
  },
  system: {
    loggerOptions: {
      loggerCallback: (level, message, containsPii) => {
        if (containsPii) {
          return;
        }
        // Only log errors and warnings in production, reduce noise
        const isDevelopment = process.env.REACT_APP_DEBUG === "true";
        switch (level) {
          case LogLevel.Error:
            logger.error("MSAL Error", { message, source: "msal" });
            return;
          case LogLevel.Warning:
            logger.warn("MSAL Warning", { message, source: "msal" });
            return;
          case LogLevel.Info:
            if (isDevelopment)
              logger.info("MSAL Info", { message, source: "msal" });
            return;
          case LogLevel.Verbose:
            if (isDevelopment)
              logger.debug("MSAL Verbose", { message, source: "msal" });
            return;
          default:
            return;
        }
      },
      logLevel:
        process.env.REACT_APP_DEBUG === "true"
          ? LogLevel.Verbose
          : LogLevel.Warning,
    },
  },
};

// Scopes for API access
export const loginRequest = {
  scopes: [
    // Backend API scope for v2.0 endpoints
    // This should match the scope exposed by your backend API registration
    process.env.REACT_APP_AZURE_SCOPES,
  ].filter(Boolean), // Remove any undefined/null values
};

// Silent token request configuration
export const silentRequest = {
  scopes: [
    // Backend API scope for v2.0 endpoints
    // This should match the scope exposed by your backend API registration
    process.env.REACT_APP_AZURE_SCOPES,
  ].filter(Boolean), // Remove any undefined/null values
  account: null, // Will be set dynamically
};

// Graph API scopes (optional - for user profile information)
export const graphConfig = {
  graphMeEndpoint: "https://graph.microsoft.com/v1.0/me",
};

export const graphRequest = {
  scopes: ["User.Read"],
};
