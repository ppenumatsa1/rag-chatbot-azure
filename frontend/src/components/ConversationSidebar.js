import React from 'react';
import { Button } from 'react-bootstrap';
import { formatTimestamp } from '../utils/messageUtils';
import { useTimestampUpdates } from '../hooks/useTimestamp';
import { getTokenDisplay } from '../utils/tokenUtils';

const ConversationSidebar = ({
  conversations,
  activeConversationId,
  onNewConversation,
  onConversationSelect,
  onConversationDelete,
  isLoading
}) => {

  // Auto-update timestamps for conversations
  const updateCounter = useTimestampUpdates(conversations, 'last_message_at', 60000);

  const handleDeleteConversation = (e, conversationId) => {
    e.stopPropagation();
    if (window.confirm('Are you sure you want to delete this conversation?')) {
      onConversationDelete(conversationId);
    }
  };  // Enhanced timestamp formatting for conversations
  const formatConversationTime = (timestamp) => {
    const result = formatTimestamp(timestamp, {
      format: 'relative',
      includeTooltip: true
    });
    return result;
  };
  return (
    <div className="conversations-sidebar h-100">      <div className="sidebar-header d-flex align-items-center justify-content-between">
      <h5 className="sidebar-title mb-0">Conversations</h5>
      <div>
        <button
          className="btn btn-sm btn-outline-light new-chat-icon"
          onClick={onNewConversation}
          disabled={isLoading}
          title="New Chat"
        >
          <i className="fas fa-pen"></i>
        </button>
      </div>
    </div>

      {isLoading && conversations.length === 0 && (
        <div className="text-center p-4">
          <div className="loading-indicator">
            <i className="fas fa-spinner fa-spin"></i>
            Loading conversations...
          </div>
        </div>
      )}

      {!isLoading && conversations.length === 0 && (
        <div className="text-center p-4 text-muted">
          <i className="fas fa-comments mb-3" style={{ fontSize: '48px', opacity: 0.5 }}></i>
          <p>No conversations yet.<br />Start a new chat to begin!</p>
        </div>
      )}      <div className="conversations-list">
        {conversations.map((conversation, index) => {
          const timeData = formatConversationTime(conversation.last_message_at);
          const tokenData = getTokenDisplay(conversation.total_tokens);
          return (
            <div
              key={conversation.id || `temp-conversation-${index}`}
              className={`conversation-item ${activeConversationId === conversation.id ? 'active' : ''}`}
              onClick={() => onConversationSelect(conversation.id)}
            >
              <div className="conversation-content">
                <div className="conversation-title">
                  {conversation.title || 'Untitled Conversation'}
                </div>
                <div className="conversation-meta">
                  <small>
                    {conversation.message_count || 0} messages •
                    <span
                      title={timeData.tooltip}
                      className="timestamp-display"
                      style={{ cursor: 'help' }}
                    >
                      {timeData.display}
                    </span>
                    {/* Show file indicator if conversation has files */}
                    {conversation.has_files && (
                      <span className="file-indicator ms-2" title={`${conversation.file_count} file(s) attached`}>
                        <i className="fas fa-paperclip"></i> {conversation.file_count}
                      </span>
                    )}
                    {/* Show token count */}
                    <span
                      className="token-indicator ms-2"
                      title={tokenData.tooltip}
                      style={{ cursor: 'help' }}
                    >
                      <i className="fas fa-coins"></i> {tokenData.display}
                    </span>
                  </small>
                </div>
              </div>
              <button
                className="delete-button"
                onClick={(e) => handleDeleteConversation(e, conversation.id)}
                title="Delete conversation"
              >
                <i className="fas fa-trash"></i>
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ConversationSidebar;
