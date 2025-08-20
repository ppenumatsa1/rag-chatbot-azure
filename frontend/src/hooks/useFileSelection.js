import { useState, useCallback, useEffect, useRef } from 'react';

export const useFileSelection = (conversation, isStreaming = false) => {
    const [selectedFileIds, setSelectedFileIds] = useState([]);
    const [showFileSelector, setShowFileSelector] = useState(false);
    const [showFileUpload, setShowFileUpload] = useState(false);
    const [chatMode, setChatMode] = useState('normal'); // 'normal' or 'focus'
    const [focusedFiles, setFocusedFiles] = useState([]);

    // Track conversation state more robustly
    const conversationStateRef = useRef({
        id: null,
        messageCount: 0,
        isNewConversation: false
    });    // Only reset file-related states when there's a genuine conversation switch
    // NEVER reset during streaming/loading
    useEffect(() => {
        // Skip any resets while streaming is in progress
        if (isStreaming) {
            return;
        }

        const currentId = conversation?.id;
        const currentMessageCount = conversation?.messages?.length || 0;
        const prevState = conversationStateRef.current;

        // Determine if this is a genuine conversation change
        let shouldReset = false;

        if (prevState.id === null && currentId === null) {
            // Both null - no change, don't reset
            shouldReset = false;
        } else if (prevState.id === null && currentId !== null) {
            // New conversation getting an ID for the first time - don't reset
            shouldReset = false;
            conversationStateRef.current.isNewConversation = true;
        } else if (prevState.id !== null && currentId === null) {
            // Going from existing conversation to new chat - reset
            shouldReset = true;
        } else if (prevState.id !== null && currentId !== null && prevState.id !== currentId) {
            // Switching from one existing conversation to another - reset
            shouldReset = true;
        } else if (prevState.id === currentId) {
            // Same conversation, just streaming updates - don't reset
            shouldReset = false;
        }

        // Additional check: if we're in a new conversation and suddenly have messages,
        // it means we're in the middle of streaming - definitely don't reset
        if (conversationStateRef.current.isNewConversation && currentMessageCount > 0) {
            shouldReset = false;
        }

        if (shouldReset) {
            setSelectedFileIds([]);
            setFocusedFiles([]);
            setChatMode('normal');
            conversationStateRef.current.isNewConversation = false;
        }

        // Update the tracked state
        conversationStateRef.current = {
            id: currentId,
            messageCount: currentMessageCount,
            isNewConversation: conversationStateRef.current.isNewConversation
        };

        // Reset the new conversation flag if we have a stable conversation with messages
        if (currentId && currentMessageCount > 0) {
            conversationStateRef.current.isNewConversation = false;
        }
    }, [conversation?.id, conversation?.messages?.length, isStreaming]);// Auto-sync chat mode with selected file IDs
    useEffect(() => {
        // If we have selected files but are in normal mode, switch to focus mode
        if (selectedFileIds.length > 0 && chatMode === 'normal') {
            setChatMode('focus');
        }
        // If we have no selected files but are in focus mode, switch to normal mode
        else if (selectedFileIds.length === 0 && chatMode === 'focus') {
            setChatMode('normal');
        }
    }, [selectedFileIds, chatMode]);

    const handleFileSelection = useCallback((fileIds) => {
        setSelectedFileIds(fileIds);
        setShowFileSelector(false);
        // The useEffect above will handle mode switching automatically
    }, []);

    const handleModeSwitch = useCallback((mode) => {
        setChatMode(mode);
        if (mode === 'normal') {
            setSelectedFileIds([]);
            setFocusedFiles([]);
        }
    }, []);

    const handleFileFocus = useCallback((files) => {
        setFocusedFiles(files);
        setChatMode('focus');
    }, []);

    const toggleFileSelector = useCallback(() => {
        setShowFileSelector(prev => !prev);
    }, []); const toggleFileUpload = useCallback(() => {
        setShowFileUpload(prev => !prev);
    }, []);

    const clearSelectedFiles = useCallback(() => {
        setSelectedFileIds([]);
        setFocusedFiles([]);
        setChatMode('normal');
        setShowFileSelector(false);
        setShowFileUpload(false);
    }, []);

    return {
        // State
        selectedFileIds,
        showFileSelector,
        showFileUpload,
        chatMode,
        focusedFiles,

        // Actions
        setSelectedFileIds,
        setShowFileSelector,
        setShowFileUpload,
        handleFileSelection,
        handleModeSwitch,
        handleFileFocus,
        toggleFileSelector,
        toggleFileUpload,
        clearSelectedFiles
    };
};
