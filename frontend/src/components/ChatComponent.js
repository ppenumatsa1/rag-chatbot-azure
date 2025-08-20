import React, { useRef } from "react";
import { Button, Dropdown } from "react-bootstrap";
import { useMsal } from "@azure/msal-react";
import authService from "../services/authService";

// Import custom hooks
import { useChatState } from "../hooks/useChatState";
import { useFileManager } from "../hooks/useFileManager";
import { useFileSelection } from "../hooks/useFileSelection";
import { useDragAndDrop } from "../hooks/useDragAndDrop";

// Import UI components
import MessagesContainer from "./chat/MessagesContainer";
import ChatInput from "./chat/ChatInput";
import FileUploadProgress from "./file-management/FileUploadProgress";

const ChatComponent = ({
  conversation,
  onConversationUpdate,
  onNewConversation,
}) => {
  // Custom hooks for state management
  const chatState = useChatState(
    conversation,
    onConversationUpdate,
    onNewConversation
  );
  const fileManager = useFileManager();
  const fileSelection = useFileSelection(conversation, chatState.isLoading);
  const dragAndDrop = useDragAndDrop();

  // Enhanced new conversation handler that clears file state
  const handleNewConversation = () => {
    // Clear all file-related state when starting a new conversation
    fileManager.clearUploadedFiles();
    fileManager.clearAttachedFiles();
    fileSelection.clearSelectedFiles();

    // Call the original onNewConversation handler
    onNewConversation();
  };

  // Handle user signout
  const handleSignout = async () => {
    try {
      await authService.logout();
    } catch (error) {
      console.error("Signout failed:", error);
    }
  };

  // File input ref for manual file selection
  const fileInputRef = useRef(null);

  // Available AI models
  const availableModels = [
    { value: "gpt-4o-mini", label: "GPT-4o Mini (Fast)" },
    { value: "gpt-4o", label: "GPT-4o (Advanced)" },
  ];

  // Event handlers
  const handleFileAttachment = () => {
    fileInputRef.current?.click();
  };

  const handleFileInputChange = async (e) => {
    const files = Array.from(e.target.files);
    const validationResult = fileManager.validateAndAttachFiles(files);

    if (!validationResult.success) {
      chatState.setError(validationResult.errors.join(", "));
      return;
    }

    await handleFilesUploadWithProgress(files);
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };
  const handleSubmit = async (e) => {
    e.preventDefault();

    if (
      (!chatState.message.trim() && fileManager.attachedFiles.length === 0) ||
      chatState.isLoading ||
      fileManager.isUploadingFiles
    ) {
      return;
    }

    // Determine which files to include: all uploaded IDs in normal mode or selected IDs in focus mode
    const baseFileIds =
      fileSelection.chatMode === "normal"
        ? fileManager.uploadedFiles.map((f) => f.id)
        : [...fileSelection.selectedFileIds];
    let fileIdsToUse = [...baseFileIds];

    // If we have new attached files, upload them first
    if (fileManager.attachedFiles.length > 0) {
      const uploadResult = await fileManager.uploadFilesWithProgress(
        fileManager.attachedFiles.map((af) => af.file)
      );
      if (!uploadResult.success) {
        chatState.setError(uploadResult.error || "Failed to upload files");
        return;
      }
      // Add newly uploaded file IDs to the list
      fileIdsToUse = [...fileIdsToUse, ...uploadResult.files.map((f) => f.id)];
    }

    const result = await chatState.submitMessage(
      chatState.message,
      fileManager.attachedFiles,
      fileIdsToUse
    );
    if (result.success) {
      // Clear attached files only after successful send
      fileManager.clearAttachedFiles();
    }
  };
  const handleFilesUploadWithProgress = async (files) => {
    const result = await fileManager.uploadFilesWithProgress(files);
    if (result.success) {
      console.log("Files uploaded successfully:", result.files);
      // Clear attached files after successful upload
      fileManager.clearAttachedFiles();
    } else if (result.error) {
      chatState.setError(result.error);
    }
  };

  // File selection handlers
  const handleFileSelection = (fileIds) => {
    fileSelection.handleFileSelection(fileIds);
  };

  const handleModeSwitch = (mode) => {
    fileSelection.handleModeSwitch(mode);
  };

  return (
    <div className="chat-container d-flex flex-column h-100">
      {/* Hidden file input */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleFileInputChange}
        multiple
        accept=".pdf,.txt"
        style={{ display: "none" }}
      />{" "}
      {/* Chat Header */}
      <div className="chat-header p-3 border-bottom">
        <div className="d-flex justify-content-between align-items-center">
          {" "}
          {/* Left side - Model Selection */}
          <div className="d-flex align-items-center">
            {" "}
            <Dropdown>
              <Dropdown.Toggle
                variant="outline-primary"
                size="sm"
                className="border-0 text-muted"
              >
                <i className="fas fa-brain text-primary me-2"></i>
                {
                  availableModels.find(
                    (m) => m.value === chatState.selectedModel
                  )?.label
                }
                <i className="fas fa-chevron-down ms-2 small"></i>
              </Dropdown.Toggle>
              <Dropdown.Menu>
                {availableModels.map((model) => (
                  <Dropdown.Item
                    key={model.value}
                    active={chatState.selectedModel === model.value}
                    onClick={() => chatState.setSelectedModel(model.value)}
                  >
                    {model.label}
                  </Dropdown.Item>
                ))}
              </Dropdown.Menu>
            </Dropdown>
          </div>{" "}
          {/* Right side - Actions */}
          <div className="d-flex align-items-center">
            {/* File management - compact version */}
            {fileManager.uploadedFiles.length > 0 &&
              !fileManager.isUploadingFiles && (
                <span className="text-muted small me-3">
                  {fileManager.uploadedFiles.length} file
                  {fileManager.uploadedFiles.length !== 1 ? "s" : ""}
                </span>
              )}{" "}
            {/* New Chat button - with text */}
            <button
              type="button"
              className="btn btn-primary btn-sm new-chat-btn me-2"
              onClick={handleNewConversation}
              title="New chat"
            >
              <i className="fas fa-plus me-2"></i>
              New Chat
            </button>
            {/* Signout button */}
            <button
              type="button"
              className="btn btn-outline-secondary btn-sm"
              onClick={handleSignout}
              title="Sign out"
            >
              <i className="fas fa-sign-out-alt me-2"></i>
              Sign out
            </button>
          </div>
        </div>{" "}
        {/* File Management Panel - Collapsible */}
        {fileManager.uploadedFiles.length > 0 &&
          !fileManager.isUploadingFiles && (
            <div className="mt-3 pt-3 border-top">
              {/* File Selection Mode Toggle - Simplified */}
              <div className="d-flex justify-content-between align-items-center mb-2">
                <div className="btn-group btn-group-sm" role="group">
                  <input
                    type="radio"
                    className="btn-check"
                    name="chatMode"
                    id="normal-mode"
                    checked={fileSelection.chatMode === "normal"}
                    onChange={() => handleModeSwitch("normal")}
                  />
                  <label
                    className="btn btn-outline-secondary"
                    htmlFor="normal-mode"
                  >
                    All Files
                  </label>

                  <input
                    type="radio"
                    className="btn-check"
                    name="chatMode"
                    id="focus-mode"
                    checked={fileSelection.chatMode === "focus"}
                    onChange={() => handleModeSwitch("focus")}
                  />
                  <label
                    className="btn btn-outline-secondary"
                    htmlFor="focus-mode"
                  >
                    Selected Only
                  </label>
                </div>

                <Button
                  variant="link"
                  size="sm"
                  onClick={fileSelection.toggleFileSelector}
                  className="text-decoration-none p-0"
                >
                  <small>
                    {fileSelection.showFileSelector ? "Hide" : "Manage"} files
                    <i
                      className={`fas fa-chevron-${
                        fileSelection.showFileSelector ? "up" : "down"
                      } ms-1`}
                    ></i>
                  </small>
                </Button>
              </div>
              {/* File Selector - Simplified */}
              {fileSelection.showFileSelector && (
                <div className="mt-2">
                  <div className="d-flex flex-wrap gap-2">
                    {fileManager.uploadedFiles.map((file, index) => (
                      <div
                        key={file.id}
                        className="form-check form-check-inline"
                      >
                        <input
                          className="form-check-input"
                          type="checkbox"
                          value={file.id}
                          id={`file-${index}`}
                          checked={fileSelection.selectedFileIds.includes(
                            file.id
                          )}
                          onChange={(e) => {
                            const newSelection = e.target.checked
                              ? [...fileSelection.selectedFileIds, file.id]
                              : fileSelection.selectedFileIds.filter(
                                  (id) => id !== file.id
                                );
                            handleFileSelection(newSelection);
                          }}
                        />
                        <label
                          className="form-check-label small"
                          htmlFor={`file-${index}`}
                        >
                          {file.name.length > 20
                            ? file.name.substring(0, 20) + "..."
                            : file.name}
                        </label>
                      </div>
                    ))}
                  </div>
                </div>
              )}{" "}
            </div>
          )}
      </div>
      {/* File Upload Progress */}
      <FileUploadProgress
        isUploading={fileManager.isUploadingFiles}
        progress={fileManager.uploadProgress}
        totalProgress={fileManager.totalUploadProgress}
        onCancel={fileManager.cancelUpload}
      />{" "}
      {/* Messages Container */}
      <MessagesContainer
        conversation={conversation}
        isLoading={chatState.isLoading}
        dragHandlers={dragAndDrop.handlers}
        messagesEndRef={chatState.messagesEndRef}
        uploadedFiles={fileManager.uploadedFiles}
      />{" "}
      {/* Chat Input */}
      <ChatInput
        message={chatState.message}
        onMessageChange={chatState.setMessage}
        onSubmit={handleSubmit}
        onKeyPress={handleKeyPress}
        attachedFiles={fileManager.attachedFiles}
        onRemoveFile={fileManager.removeAttachedFile}
        onFileAttach={handleFileAttachment}
        isLoading={chatState.isLoading}
        isUploading={fileManager.isUploadingFiles}
        dragHandlers={dragAndDrop.inputHandlers}
        isDragOver={dragAndDrop.isDragOverInput}
        textareaRef={chatState.textareaRef}
        error={chatState.error}
      />
    </div>
  );
};

export default ChatComponent;
