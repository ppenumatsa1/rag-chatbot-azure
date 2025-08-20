/**
 * Authentication Component for Microsoft Entra ID v2.0
 * Handles login/logout UI and authentication state management
 * Uses MSAL React hooks for authentication
 */

import React, { useState, useEffect } from "react";
import { useMsal, useIsAuthenticated } from "@azure/msal-react";
import authService from "../services/authService";
import { logger } from "../utils/logger";

const AuthComponent = () => {
  const isAuthenticated = useIsAuthenticated();
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [userProfile, setUserProfile] = useState(null); // Set up user info when authentication state changes
  useEffect(() => {
    if (isAuthenticated) {
      const currentUser = authService.getCurrentUser();
      setUser(currentUser);

      // Optionally fetch additional user profile from Graph API
      fetchUserProfile();
    } else {
      setUser(null);
      setUserProfile(null);
    }
  }, [isAuthenticated]);

  // Fetch user profile from Microsoft Graph
  const fetchUserProfile = async () => {
    try {
      const profile = await authService.getUserProfile();
      setUserProfile(profile);
    } catch (error) {
      logger.warn("Could not fetch user profile from Graph API", {
        action: "fetch_user_profile",
        error_message: error.message,
      });
      // This is optional, so we don't show error to user
    }
  };

  // Handle login
  const handleLogin = async () => {
    setIsLoading(true);
    setError(null);

    try {
      await authService.login();
      // User state will be updated via useEffect when isAuthenticated changes
    } catch (error) {
      logger.error("Authentication login failed", {
        action: "login",
        error_message: error.message,
        error_code: error.errorCode,
      });
      setError("Login failed. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  // Only render signin UI if user is not authenticated
  if (isAuthenticated) {
    return null; // Don't render anything when authenticated
  }

  return (
    <div className="auth-modern-container">
      <div className="auth-modern-card">
        <div className="auth-modern-icon">
          {/* Lock icon SVG */}
          <svg
            width="48"
            height="48"
            viewBox="0 0 24 24"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <circle cx="12" cy="12" r="12" fill="#e3e8f0" />
            <path
              d="M7 10V8a5 5 0 0110 0v2"
              stroke="#6366f1"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <rect
              x="6"
              y="10"
              width="12"
              height="8"
              rx="2"
              fill="#fff"
              stroke="#6366f1"
              strokeWidth="2"
            />
            <circle cx="12" cy="14" r="1.5" fill="#6366f1" />
          </svg>
        </div>
        <h2 className="auth-modern-title">Sign in to RAG Chatbot</h2>
        <p className="auth-modern-desc">
          Access your conversations and documents securely
        </p>
        <button
          className="auth-modern-btn"
          onClick={handleLogin}
          disabled={isLoading}
        >
          {/* Microsoft logo SVG */}
          <span style={{ marginRight: "8px" }}>
            <svg width="20" height="20" viewBox="0 0 20 20">
              <rect width="9" height="9" x="1" y="1" fill="#F25022" />
              <rect width="9" height="9" x="10" y="1" fill="#7FBA00" />
              <rect width="9" height="9" x="1" y="10" fill="#00A4EF" />
              <rect width="9" height="9" x="10" y="10" fill="#FFB900" />
            </svg>
          </span>
          {isLoading ? "Signing In..." : "Sign in with Microsoft"}
        </button>
        {isLoading && (
          <div className="auth-modern-spinner">
            {/* Simple spinner */}
            <div className="spinner" />
          </div>
        )}
        {error && <div className="auth-modern-error">{error}</div>}
      </div>
    </div>
  );
};

export default AuthComponent;
