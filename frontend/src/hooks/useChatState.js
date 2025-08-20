import { useState, useCallback, useEffect, useRef } from "react";
import apiService from "../services/apiService";
import { scrollToBottom } from "../utils/messageUtils";
import { logger } from "../utils/logger";

export const useChatState = (
  conversation,
  onConversationUpdate,
  onNewConversation
) => {
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState("gpt-4o-mini");
  const [error, setError] = useState(null);
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  // Track active streaming reader for cleanup
  const streamingReaderRef = useRef(null);

  // Auto-scroll and focus effects
  useEffect(() => {
    scrollToBottom(messagesEndRef);
  }, [conversation?.messages]);

  useEffect(() => {
    if (textareaRef.current && conversation) {
      textareaRef.current.focus();
    }
  }, [conversation]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      // Clean up any active streaming reader
      if (streamingReaderRef.current) {
        try {
          streamingReaderRef.current.cancel();
        } catch (e) {
          // Reader might already be closed
        }
        streamingReaderRef.current = null;
      }
    };
  }, []);
  const handleStreamingResponse = useCallback(
    async (response, initialConversation) => {
      if (!response.body) {
        throw new Error("No response body for streaming");
      }

      const reader = response.body.getReader();
      streamingReaderRef.current = reader; // Track reader for cleanup
      const decoder = new TextDecoder();
      let buffer = "";
      let assistantMessageId = null;
      let assistantContent = "";
      let currentConversation = initialConversation;

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop(); // Keep incomplete line in buffer

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const data = line.substring(6).trim();
              if (!data) continue;

              try {
                const event = JSON.parse(data);

                switch (event.type) {
                  case "user_message":
                    // Add user message to conversation
                    if (currentConversation) {
                      currentConversation = {
                        ...currentConversation,
                        messages: [...currentConversation.messages, event.data],
                      };
                    } else {
                      // New conversation - create structure
                      currentConversation = {
                        messages: [event.data],
                      };
                    }
                    onConversationUpdate(currentConversation);
                    break;

                  case "assistant_start":
                    // Add assistant message placeholder
                    assistantMessageId = event.data.id;
                    assistantContent = "";
                    currentConversation = {
                      ...currentConversation,
                      messages: [
                        ...(currentConversation?.messages || []),
                        event.data,
                      ],
                    };
                    onConversationUpdate(currentConversation);
                    break;

                  case "content_delta":
                    // Update assistant message content
                    assistantContent = event.data.full_content;
                    const currentAssistantId = assistantMessageId; // Local copy for closure
                    const currentAssistantContent = assistantContent; // Local copy for closure
                    currentConversation = {
                      ...currentConversation,
                      messages: (currentConversation?.messages || []).map(
                        (msg) =>
                          msg.id === currentAssistantId
                            ? { ...msg, content: currentAssistantContent }
                            : msg
                      ),
                    };
                    onConversationUpdate(currentConversation);
                    break;
                  case "assistant_complete":
                    // Final update for assistant message and set conversation ID for new conversations
                    if (
                      event.data.conversation_id &&
                      !currentConversation?.id
                    ) {
                      currentConversation = {
                        ...currentConversation,
                        id: event.data.conversation_id,
                      };
                    }
                    // Update assistant content, citations, and total_tokens
                    const finalAssistantId = assistantMessageId; // Local copy for closure
                    currentConversation = {
                      ...currentConversation,
                      messages: (currentConversation?.messages || []).map(
                        (msg) =>
                          msg.id === finalAssistantId
                            ? {
                                ...msg,
                                content: event.data.final_content,
                                citations: event.data.citations || null,
                              }
                            : msg
                      ),
                      total_tokens:
                        event.data.total_tokens ||
                        currentConversation.total_tokens,
                    };
                    onConversationUpdate(currentConversation);
                    break;

                  case "conversation_update":
                    // Update conversation metadata (like title and tokens)
                    if (event.data.conversation_id && event.data.title) {
                      currentConversation = {
                        ...currentConversation,
                        id: event.data.conversation_id,
                        title: event.data.title,
                        updated_at: event.data.updated_at,
                        total_tokens:
                          event.data.total_tokens ??
                          currentConversation.total_tokens,
                      };
                      onConversationUpdate(currentConversation);
                    }
                    break;

                  case "error":
                    logger.error("Server error during chat stream", {
                      action: "chat_stream",
                      error_message: event.data.message,
                      conversation_id: currentConversation?.id,
                    });
                    throw new Error(event.data.message);

                  case "done":
                    // Stream completed successfully
                    break;

                  default:
                    logger.warn("Unknown event type in chat stream", {
                      action: "chat_stream",
                      event_type: event.type,
                      conversation_id: currentConversation?.id,
                    });
                }
              } catch (e) {
                logger.warn("Failed to parse SSE data", {
                  action: "chat_stream",
                  error_message: e.message,
                  raw_data: data,
                });
              }
            }
          }
        }
      } finally {
        try {
          reader.releaseLock();
        } catch (e) {
          // Reader might already be closed
        }
        streamingReaderRef.current = null; // Clear the ref
      }

      return currentConversation;
    },
    [onConversationUpdate]
  );
  const submitMessage = useCallback(
    async (messageText, attachedFiles = [], selectedFileIds = []) => {
      if (!messageText.trim() && attachedFiles.length === 0) return;

      setIsLoading(true);
      setError(null);

      try {
        let response;
        if (conversation?.id) {
          // Existing conversation
          response = await apiService.streamMessage(
            conversation.id,
            messageText,
            selectedModel,
            selectedFileIds
          );
        } else {
          // New conversation
          response = await apiService.streamConversation(
            messageText,
            selectedModel,
            selectedFileIds
          );
        }

        let finalConversation;
        if (response.headers.get("content-type")?.includes("text/plain")) {
          finalConversation = await handleStreamingResponse(
            response,
            conversation
          );
        } else {
          const result = await response.json();
          finalConversation = result.conversation;
          onConversationUpdate(finalConversation);
        }

        // Clear message input after successful send
        setMessage("");

        // Note: Don't call onNewConversation here - that's only for user-initiated new chats
        // The conversation update is already handled by onConversationUpdate during streaming

        return { success: true, conversation: finalConversation };
      } catch (error) {
        // Handle abort errors gracefully (component unmounting)
        if (
          error.name === "AbortError" ||
          error.message === "The operation was aborted."
        ) {
          logger.info("User message submission cancelled", {
            action: "user_message_sent",
            status: "cancelled",
          });
          return { success: false, cancelled: true };
        }

        logger.error("Failed to send user message", {
          action: "user_message_sent",
          error_message: error.message,
          conversation_id: conversation?.id,
          model: selectedModel,
        });
        setError(error.message);
        return { success: false, error: error.message };
      } finally {
        setIsLoading(false);
      }
    },
    [conversation, selectedModel, onConversationUpdate, handleStreamingResponse]
  );

  return {
    // State
    message,
    isLoading,
    selectedModel,
    error,
    messagesEndRef,
    textareaRef,

    // Actions
    setMessage,
    setSelectedModel,
    setError,
    submitMessage,
  };
};
