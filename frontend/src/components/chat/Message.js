import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import rehypeRaw from 'rehype-raw';
import { formatTimestamp } from '../../utils/messageUtils';

const Message = ({ message, index }) => {
    const isUser = message.role === 'user';
    const isAssistant = message.role === 'assistant';
    const [citationsExpanded, setCitationsExpanded] = useState(false);

    const hasCitations = isAssistant && message.citations && message.citations.length > 0;

    // Enhanced timestamp with tooltip
    const timestampData = formatTimestamp(message.timestamp, {
        format: 'smart',
        includeTooltip: true
    });

    return (
        <div className={`message-wrapper ${message.role}`}>
            <div className="message-container">
                {/* Avatar/Icon */}
                <div className="message-avatar">
                    {isUser ? (
                        <i className="fas fa-user"></i>
                    ) : (
                        <i className="fas fa-robot"></i>
                    )}
                </div>

                {/* Message Bubble */}
                <div className={`message-bubble ${message.role}`}>                    <div className="message-content">
                    {isAssistant ? (
                        <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            rehypePlugins={[rehypeHighlight, rehypeRaw]}
                            components={{
                                // Custom table component with enhanced styling
                                table: ({ children }) => (
                                    <div className="table-wrapper">
                                        <table className="markdown-table">{children}</table>
                                    </div>
                                ),
                                // Custom code block component
                                code: ({ node, inline, className, children, ...props }) => {
                                    const match = /language-(\w+)/.exec(className || '');
                                    return !inline ? (
                                        <div className="code-block-wrapper">
                                            <div className="code-block-header">
                                                <span className="code-language">
                                                    {match ? match[1] : 'text'}
                                                </span>
                                            </div>
                                            <pre className={`code-block ${className || ''}`} {...props}>
                                                <code>{children}</code>
                                            </pre>
                                        </div>
                                    ) : (
                                        <code className="inline-code" {...props}>
                                            {children}
                                        </code>
                                    );
                                },
                                // Enhanced blockquote
                                blockquote: ({ children }) => (
                                    <blockquote className="markdown-blockquote">
                                        {children}
                                    </blockquote>
                                ),
                                // Enhanced lists
                                ul: ({ children }) => (
                                    <ul className="markdown-list">{children}</ul>
                                ),
                                ol: ({ children }) => (
                                    <ol className="markdown-list ordered">{children}</ol>
                                )
                            }}
                        >
                            {message.content}
                        </ReactMarkdown>
                    ) : (
                        <div className="user-message-text">{message.content}</div>
                    )}
                </div>

                    {/* Citations Section */}
                    {hasCitations && (
                        <div className="message-citations">
                            <div
                                className="citations-header"
                                onClick={() => setCitationsExpanded(!citationsExpanded)}
                            >
                                <i className={`fas fa-chevron-${citationsExpanded ? 'down' : 'right'}`}></i>
                                <small>Sources ({message.citations.length})</small>
                            </div>

                            {citationsExpanded && (
                                <div className="citations-list">
                                    {message.citations.map((citation, idx) => (
                                        <div key={idx} className="citation-item">
                                            <div className="citation-header">
                                                <i className="fas fa-file-alt"></i>
                                                <span className="citation-filename">{citation.filename}</span>
                                                {citation.score && (
                                                    <span className="citation-score">
                                                        ({citation.score.toFixed(2)})
                                                    </span>
                                                )}
                                            </div>
                                            <div className="citation-content">
                                                "{citation.chunk_text}"
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {/* File attachments */}
                    {message.files && message.files.length > 0 && (
                        <div className="message-files">
                            <i className="fas fa-paperclip"></i>
                            <small>
                                {message.files.length} file{message.files.length > 1 ? 's' : ''} attached
                            </small>
                        </div>
                    )}

                    {/* Timestamp */}
                    <div className="message-timestamp">
                        <span
                            title={timestampData.tooltip}
                            className="timestamp-display"
                        >
                            {timestampData.display}
                        </span>
                        {isAssistant && message.ai_model && (
                            <span className="ai-model">({message.ai_model})</span>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Message;
