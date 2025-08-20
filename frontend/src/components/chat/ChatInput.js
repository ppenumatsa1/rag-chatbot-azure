import React from 'react';
import { formatFileSize } from '../../utils/fileUtils';

const ChatInput = ({
    message,
    onMessageChange,
    onSubmit,
    onKeyPress,
    attachedFiles,
    onRemoveFile,
    onFileAttach,
    isLoading,
    isUploading,
    dragHandlers,
    isDragOver,
    textareaRef,
    error
}) => {
    return (
        <div className="chat-input-wrapper border-top">
            {error && (
                <div className="alert alert-danger" role="alert">
                    <i className="fas fa-exclamation-triangle me-2"></i>
                    {error}
                </div>
            )}            {attachedFiles.length > 0 && !isUploading && (
                <div className="attached-files-preview">
                    <div className="attached-files-header">
                        <i className="fas fa-paperclip me-2"></i>
                        <strong>Ready to Upload ({attachedFiles.length})</strong>
                    </div>
                    <div className="attached-files-list">
                        {attachedFiles.map((file, index) => (
                            <div key={index} className="attached-file-item">
                                <div className="file-info">
                                    <i className="fas fa-file me-2"></i>
                                    <span className="file-name">{file.name}</span>
                                    <span className="file-size text-muted">
                                        ({formatFileSize(file.size)})
                                    </span>
                                </div>
                                <button
                                    type="button"
                                    className="btn btn-sm btn-outline-danger"
                                    onClick={() => onRemoveFile(index)}
                                    title="Remove file"
                                >
                                    <i className="fas fa-times"></i>
                                </button>
                            </div>
                        ))}
                    </div>
                </div>
            )}<form onSubmit={onSubmit} className="chat-form">
                <div
                    className={`input-group ${isDragOver ? 'drag-over' : ''}`}
                    {...dragHandlers}
                >                    <div className="input-group-prepend">
                        <button
                            type="button"
                            className="btn btn-outline-secondary border-end-0"
                            onClick={onFileAttach}
                            disabled={isLoading}
                            title="Attach files (PDF, TXT)"
                        >
                            <i className="fas fa-paperclip"></i>
                        </button>
                    </div>                    <textarea
                        ref={textareaRef}
                        className="form-control chat-textarea"
                        placeholder="Type your message... (📎 Click to attach files or drag & drop here)"
                        value={message}
                        onChange={(e) => onMessageChange(e.target.value)}
                        onKeyPress={onKeyPress}
                        disabled={isLoading}
                        rows="1"
                    />
                    <div className="input-group-append">
                        <button
                            type="submit"
                            className="btn btn-primary"
                            disabled={isLoading || (!message.trim() && attachedFiles.length === 0)}
                        >
                            {isLoading ? (
                                <i className="fas fa-spinner fa-spin"></i>
                            ) : (
                                <i className="fas fa-paper-plane"></i>
                            )}
                        </button>
                    </div>
                </div>
            </form>
        </div>
    );
};

export default ChatInput;
