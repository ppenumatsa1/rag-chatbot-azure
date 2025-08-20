import React from 'react';

const EmptyState = ({ uploadedFiles, conversation }) => (
    <div className="empty-state-modern">
        {/* Animated Background */}
        <div className="empty-state-background">
            <div className="floating-shapes">
                <div className="shape shape-1"></div>
                <div className="shape shape-2"></div>
                <div className="shape shape-3"></div>
            </div>
        </div>

        {/* Main Content */}
        <div className="empty-state-content">
            {/* Modern Robot Icon */}
            <div className="welcome-icon">
                <div className="icon-wrapper">
                    <i className="fas fa-robot"></i>
                    <div className="icon-glow"></div>
                </div>
            </div>

            {/* Welcome Text */}
            <div className="welcome-text">
                <h1 className="welcome-title">Welcome to RAG Chatbot</h1>
                <p className="welcome-subtitle">
                    Start an intelligent conversation powered by advanced AI
                </p>
            </div>

            {/* Feature Cards */}
            <div className="feature-cards">
                <div className="feature-card">
                    <div className="feature-icon">
                        <i className="fas fa-comments"></i>
                    </div>
                    <h4>Smart Conversations</h4>
                    <p>Ask questions and get intelligent responses</p>
                </div>

                <div className="feature-card">
                    <div className="feature-icon">
                        <i className="fas fa-file-upload"></i>
                    </div>
                    <h4>Document Analysis</h4>
                    <p>Upload files and chat about their content</p>
                </div>

                <div className="feature-card">
                    <div className="feature-icon">
                        <i className="fas fa-code"></i>
                    </div>
                    <h4>Code & Data</h4>
                    <p>Get formatted code examples and data tables</p>
                </div>
            </div>

            {/* Quick Tips */}
            <div className="quick-tips">
                <div className="tip-item">
                    <i className="fas fa-lightbulb"></i>
                    <span>Drag & drop documents into the message box</span>
                </div>
                <div className="tip-item">
                    <i className="fas fa-paperclip"></i>
                    <span>Use the attachment button to upload files</span>
                </div>
                <div className="tip-item">
                    <i className="fas fa-magic"></i>
                    <span>Ask complex questions about your documents</span>
                </div>
            </div>

            {/* Uploaded Files Status - Only show if we have a conversation context with uploaded files */}
            {uploadedFiles.length > 0 && conversation?.id && (
                <div className="uploaded-files-modern">
                    <div className="files-status-card">
                        <div className="status-icon">
                            <i className="fas fa-check-circle"></i>
                        </div>
                        <div className="status-content">
                            <h4>Documents Ready!</h4>
                            <p>
                                <strong>{uploadedFiles.length} document{uploadedFiles.length > 1 ? 's' : ''}</strong> uploaded and ready for analysis
                            </p>
                            <small>All files will be used automatically for context in your conversations</small>
                        </div>
                    </div>
                </div>
            )}

            {/* CTA */}
            <div className="empty-state-cta">
                <p className="cta-text">Ready to get started?</p>
                <div className="cta-arrow">
                    <i className="fas fa-arrow-down"></i>
                </div>
            </div>
        </div>
    </div>
);

export default EmptyState;
