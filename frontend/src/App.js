import React, { useState, useEffect } from "react";
import { Container, Row, Col } from "react-bootstrap";

// MSAL imports
import { MsalProvider, useMsal, useIsAuthenticated } from "@azure/msal-react";
import { PublicClientApplication } from "@azure/msal-browser";
import { msalConfig } from "./config/msalConfig";

// Components
import ChatComponent from "./components/ChatComponent";
import ConversationSidebar from "./components/ConversationSidebar";
import AuthComponent from "./components/AuthComponent";
import apiService from "./services/apiService";
import authService from "./services/authService";
import { logger } from "./utils/logger";

// Create and initialize MSAL instance
const msalInstance = new PublicClientApplication(msalConfig);

// App wrapper component that initializes MSAL first
function App() {
  const [msalInitialized, setMsalInitialized] = useState(false);

  useEffect(() => {
    const initializeMsal = async () => {
      try {
        await msalInstance.initialize();
        setMsalInitialized(true);
      } catch (error) {
        logger.error("MSAL initialization failed", {
          action: "msal_init",
          error_message: error.message,
        });
      }
    };

    initializeMsal();
  }, []);

  if (!msalInitialized) {
    return (
      <div
        className="d-flex justify-content-center align-items-center"
        style={{ minHeight: "100vh" }}
      >
        <div className="text-center">
          <div className="spinner-border text-primary mb-3" role="status">
            <span className="visually-hidden">Loading...</span>
          </div>
          <h5 className="text-muted">Initializing application...</h5>
        </div>
      </div>
    );
  }

  return (
    <MsalProvider instance={msalInstance}>
      <AppContent />
    </MsalProvider>
  );
}

// Main App Content Component (inside MSAL Provider)
function AppContent() {
  const { instance } = useMsal();
  const isAuthenticated = useIsAuthenticated();
  const [conversations, setConversations] = useState([]);
  const [activeConversation, setActiveConversation] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isInitializing, setIsInitializing] = useState(true);
  // Initialize auth service when MSAL instance is available
  useEffect(() => {
    const initializeAuth = async () => {
      if (instance) {
        setIsInitializing(true);
        try {
          await authService.initialize(instance);

          // Attempt silent authentication if not already authenticated
          if (!isAuthenticated) {
            const silentSuccess = await authService.attemptSilentLogin();
            // Silent auth success is system operation, not user action - don't log
          }
        } catch (error) {
          logger.error("Auth initialization failed", {
            action: "auth_init",
            error_message: error.message,
          });
        } finally {
          setIsInitializing(false);
        }
      }
    };

    initializeAuth();

    // Cleanup on component unmount
    return () => {
      authService.cleanup();
    };
  }, [instance, isAuthenticated]);

  // Load conversations only when authenticated
  useEffect(() => {
    if (isAuthenticated && !isInitializing) {
      loadConversations();
    } else if (!isAuthenticated) {
      // Clear data when not authenticated
      setConversations([]);
      setActiveConversation(null);
    }
  }, [isAuthenticated, isInitializing]);
  const loadConversations = async () => {
    try {
      setIsLoading(true);
      const response = await apiService.getConversations();
      if (response.status === "success") {
        // Sort conversations by latest message timestamp descending
        const convs = response.data || [];
        convs.sort(
          (a, b) => new Date(b.last_message_at) - new Date(a.last_message_at)
        );
        setConversations(convs);
      }
    } catch (error) {
      logger.error("Failed to load conversations", {
        action: "load_conversations",
        error_message: error.message,
      });

      // Handle authentication expiry
      if (
        error.name === "AuthenticationExpiredError" &&
        error.requiresInteraction
      ) {
        logger.warn("Authentication expired, user needs to sign in again");
        // Clear current state - the auth component will show sign-in UI
        setConversations([]);
        setActiveConversation(null);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewConversation = () => {
    setActiveConversation(null);
  };

  const handleConversationSelect = async (conversationId) => {
    try {
      setIsLoading(true);
      const response = await apiService.getConversation(conversationId);
      if (response.status === "success") {
        setActiveConversation(response.data);
      }
    } catch (error) {
      logger.error("Failed to load conversation", {
        action: "load_conversation",
        conversation_id: conversationId,
        error_message: error.message,
      });

      // Handle authentication expiry
      if (
        error.name === "AuthenticationExpiredError" &&
        error.requiresInteraction
      ) {
        logger.warn("Authentication expired, user needs to sign in again");
        setActiveConversation(null);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleConversationUpdate = (updatedConversation) => {
    setActiveConversation(updatedConversation);

    // Only update conversations list if we have a valid conversation ID
    if (!updatedConversation.id) {
      return;
    }

    // Update conversations list
    setConversations((prevConversations) => {
      const existingIndex = prevConversations.findIndex(
        (conv) => conv.id === updatedConversation.id
      );
      let updatedList;

      if (existingIndex >= 0) {
        // Update existing conversation
        const updated = [...prevConversations];
        updated[existingIndex] = {
          ...updated[existingIndex],
          title: updatedConversation.title,
          last_message_at: updatedConversation.updated_at,
          message_count: updatedConversation.messages?.length || 0,
          has_files: updatedConversation.associated_files?.length > 0 || false,
          file_count: updatedConversation.associated_files?.length || 0,
        };
        updatedList = updated;
      } else {
        // Add new conversation to the top
        const newConversationSummary = {
          id: updatedConversation.id,
          user_id: updatedConversation.user_id,
          title: updatedConversation.title,
          message_count: updatedConversation.messages?.length || 0,
          last_message_at: updatedConversation.updated_at,
          has_files: updatedConversation.associated_files?.length > 0 || false,
          file_count: updatedConversation.associated_files?.length || 0,
        };
        updatedList = [newConversationSummary, ...prevConversations];
      }
      // Ensure descending order by last_message_at
      return updatedList.sort(
        (a, b) => new Date(b.last_message_at) - new Date(a.last_message_at)
      );
    });
  };

  const handleConversationDelete = async (conversationId) => {
    try {
      await apiService.deleteConversation(conversationId);
      setConversations((prevConversations) =>
        prevConversations.filter((conv) => conv.id !== conversationId)
      );
      if (activeConversation && activeConversation.id === conversationId) {
        setActiveConversation(null);
      }
    } catch (error) {
      logger.error("Failed to delete conversation", {
        action: "delete_conversation",
        conversation_id: conversationId,
        error_message: error.message,
      });
    }
  };
  return (
    <div className="App">
      {/* Authentication Component - Always visible */}
      <AuthComponent />

      {/* Show loading during initialization */}
      {isInitializing ? (
        <Container
          className="d-flex justify-content-center align-items-center"
          style={{ minHeight: "70vh" }}
        >
          <div className="text-center">
            <div className="spinner-border text-primary mb-3" role="status">
              <span className="visually-hidden">Loading...</span>
            </div>
            <h5 className="text-muted">Initializing authentication...</h5>
          </div>
        </Container>
      ) : isAuthenticated ? (
        /* Main Application - Only visible when authenticated */
        <Container fluid className="p-0">
          <Row className="g-0">
            <Col md={3} className="conversations-sidebar">
              <ConversationSidebar
                conversations={conversations}
                activeConversationId={activeConversation?.id}
                onNewConversation={handleNewConversation}
                onConversationSelect={handleConversationSelect}
                onConversationDelete={handleConversationDelete}
                isLoading={isLoading}
              />
            </Col>
            <Col md={9} className="chat-main">
              <ChatComponent
                conversation={activeConversation}
                onConversationUpdate={handleConversationUpdate}
                onNewConversation={handleNewConversation}
              />
            </Col>
          </Row>
        </Container>
      ) : (
        /* Show placeholder when not authenticated */
        <Container
          className="d-flex justify-content-center align-items-center"
          style={{ minHeight: "70vh" }}
        >
          <div className="text-center">
            <i className="fas fa-lock fa-3x text-muted mb-3"></i>
            <h4 className="text-muted mb-2">Authentication Required</h4>
            <p className="text-muted">
              Please sign in with your Microsoft account to access the RAG
              Chatbot.
            </p>
          </div>
        </Container>
      )}
    </div>
  );
}

// Export the main App component
export default App;
