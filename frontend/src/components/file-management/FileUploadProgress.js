import React from 'react';

const FileUploadProgress = ({
    isUploading,
    progress,
    totalProgress,
    onCancel
}) => {
    if (!isUploading) return null;

    // Get the overall upload status based on individual files
    const getOverallStatus = () => {
        if (progress.length === 0) return 'Preparing upload...';

        const completedFiles = progress.filter(p => p.stage === 'completed').length;
        const totalFiles = progress.length;

        if (completedFiles === totalFiles) {
            return 'Upload completed';
        }

        return `Uploading and processing files... (${completedFiles}/${totalFiles} completed)`;
    };

    // Get stage display info
    const getStageInfo = (stage) => {
        const stageMapping = {
            'pending': { label: 'Queued', icon: 'fas fa-clock', color: 'secondary' },
            'uploading': { label: 'Uploading', icon: 'fas fa-upload', color: 'primary' },
            'processing': { label: 'Processing', icon: 'fas fa-cog fa-spin', color: 'warning' },
            'indexing': { label: 'Indexing', icon: 'fas fa-search', color: 'info' },
            'completed': { label: 'Completed', icon: 'fas fa-check-circle', color: 'success' },
            'error': { label: 'Error', icon: 'fas fa-exclamation-triangle', color: 'danger' }
        };
        return stageMapping[stage] || stageMapping['pending'];
    };

    return (
        <div className="upload-progress-container bg-light border rounded p-3 mb-3">
            <div className="upload-progress-header d-flex justify-content-between align-items-center mb-3">
                <div className="d-flex align-items-center">
                    <i className="fas fa-upload text-primary me-2"></i>
                    <span className="fw-semibold">{getOverallStatus()}</span>
                </div>
                <button
                    type="button"
                    className="btn btn-sm btn-outline-danger"
                    onClick={onCancel}
                    title="Cancel upload"
                >
                    <i className="fas fa-times"></i>
                </button>
            </div>

            {/* Overall Progress Bar */}
            <div className="progress mb-3" style={{ height: '8px' }}>
                <div
                    className="progress-bar progress-bar-striped progress-bar-animated bg-primary"
                    role="progressbar"
                    style={{ width: `${totalProgress}%` }}
                    aria-valuenow={totalProgress}
                    aria-valuemin="0"
                    aria-valuemax="100"
                >
                </div>
            </div>
            <div className="text-center mb-3">
                <small className="text-muted">{Math.round(totalProgress)}% Complete</small>
            </div>

            {/* Individual File Progress */}
            {progress.length > 0 && (
                <div className="individual-progress">
                    {progress.map((fileProgress, index) => {
                        const stageInfo = getStageInfo(fileProgress.stage);
                        return (
                            <div key={index} className="file-progress-item border rounded p-2 mb-2">
                                <div className="d-flex justify-content-between align-items-start mb-2">
                                    <div className="file-info flex-grow-1">
                                        <div className="d-flex align-items-center">
                                            <i className="fas fa-file-alt text-muted me-2"></i>
                                            <span className="file-name text-truncate" style={{ maxWidth: '200px' }}>
                                                {fileProgress.fileName || fileProgress.file}
                                            </span>
                                        </div>
                                    </div>
                                    <div className="d-flex align-items-center">
                                        <span className={`badge bg-${stageInfo.color} me-2`}>
                                            <i className={`${stageInfo.icon} me-1`}></i>
                                            {stageInfo.label}
                                        </span>
                                        {fileProgress.stage !== 'completed' && fileProgress.stage !== 'error' && (
                                            <span className="text-muted small">
                                                {Math.round(fileProgress.percentage || 0)}%
                                            </span>
                                        )}
                                    </div>
                                </div>

                                {/* File Progress Bar */}
                                {fileProgress.stage !== 'completed' && fileProgress.stage !== 'error' && (
                                    <div className="progress" style={{ height: '4px' }}>
                                        <div
                                            className={`progress-bar bg-${stageInfo.color}`}
                                            style={{ width: `${fileProgress.percentage || 0}%` }}
                                        />
                                    </div>
                                )}

                                {/* Error Message */}
                                {fileProgress.stage === 'error' && fileProgress.error && (
                                    <div className="alert alert-danger alert-sm mt-2 mb-0 py-1">
                                        <small>
                                            <i className="fas fa-exclamation-triangle me-1"></i>
                                            {fileProgress.error}
                                        </small>
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
};

export default FileUploadProgress;
