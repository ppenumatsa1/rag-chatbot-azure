import React from 'react';
import Message from './Message';
import EmptyState from './EmptyState';

const MessagesContainer = ({
    conversation,
    isLoading,
    dragHandlers,
    messagesEndRef,
    uploadedFiles
}) => {
    const hasMessages = conversation?.messages && conversation.messages.length > 0;

    return (
        <div
            className="chat-messages"
            {...dragHandlers}
        >            {!hasMessages ? (
            <EmptyState
                uploadedFiles={uploadedFiles}
                conversation={conversation}
            />
        ) : (
            <>
                {conversation.messages.map((msg, index) => (
                    <Message
                        key={msg.id || index}
                        message={msg}
                        index={index}
                    />
                ))}                    {isLoading && (
                    <div className="message-wrapper assistant">
                        <div className="message-container">
                            <div className="message-avatar">
                                <i className="fas fa-robot"></i>
                            </div>
                            <div className="message-bubble assistant">
                                <div className="message-content">
                                    <div className="typing-indicator-modern">
                                        <span></span>
                                        <span></span>
                                        <span></span>
                                    </div>
                                    <div className="typing-text">AI is thinking...</div>
                                </div>
                            </div>
                        </div>
                    </div>
                )}
            </>
        )}
            <div ref={messagesEndRef} />
        </div>
    );
};

export default MessagesContainer;
