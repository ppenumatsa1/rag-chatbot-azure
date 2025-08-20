import { useState, useCallback, useEffect } from "react";
import { validateFiles, createFileAttachment } from "../utils/fileUtils";
import apiService from "../services/apiService";
import { logger } from "../utils/logger";

export const useFileManager = () => {
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [attachedFiles, setAttachedFiles] = useState([]);
  const [isUploadingFiles, setIsUploadingFiles] = useState(false);
  const [uploadProgress, setUploadProgress] = useState([]);
  const [totalUploadProgress, setTotalUploadProgress] = useState(0);
  const [uploadController, setUploadController] = useState(null);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      // Cancel any ongoing upload
      if (uploadController) {
        uploadController.abort();
      }
    };
  }, [uploadController]);

  const validateAndAttachFiles = useCallback((files) => {
    const errors = validateFiles(files);
    if (errors.length > 0) {
      return { success: false, errors };
    }

    const newAttachments = files.map(createFileAttachment);
    setAttachedFiles((prev) => [...prev, ...newAttachments]);
    return { success: true, attachments: newAttachments };
  }, []);

  const removeAttachedFile = useCallback((index) => {
    setAttachedFiles((prev) => prev.filter((_, i) => i !== index));
  }, []);
  const uploadFilesWithProgress = useCallback(async (files) => {
    const controller = new AbortController();
    setUploadController(controller);
    setIsUploadingFiles(true);
    setUploadProgress([]);
    setTotalUploadProgress(0);

    try {
      const result = await apiService.uploadFilesWithProgress(files, {
        signal: controller.signal,
        onProgress: (progress) => {
          setUploadProgress(progress);

          // Calculate total progress based on stages - simplified
          if (progress.length === 0) {
            setTotalUploadProgress(0);
            return;
          }

          const totalProgress =
            progress.reduce((sum, p) => {
              let stageWeight = 0;
              switch (p.stage) {
                case "pending":
                  stageWeight = 0;
                  break;
                case "uploading":
                  stageWeight = Math.min((p.percentage || 0) * 0.4, 40); // 40% for upload
                  break;
                case "processing":
                  stageWeight = 60; // 40% upload + 20% processing
                  break;
                case "indexing":
                  stageWeight = 90; // 40% upload + 20% processing + 30% indexing
                  break;
                case "completed":
                  stageWeight = 100;
                  break;
                case "error":
                  stageWeight = 0;
                  break;
                default:
                  stageWeight = Math.min(p.percentage || 0, 100);
              }
              return sum + stageWeight;
            }, 0) / progress.length;

          setTotalUploadProgress(Math.min(Math.max(totalProgress, 0), 100));
        },
      });
      setUploadedFiles((prev) => [...prev, ...result.files]);
      setAttachedFiles([]);

      return { success: true, files: result.files };
    } catch (error) {
      if (error.name !== "AbortError" && error.message !== "Upload cancelled") {
        logger.error("File upload failed", {
          action: "file_upload_started",
          file_count: files.length,
          file_names: files.map((f) => f.name),
          error_message: error.message,
        });
        return { success: false, error: error.message };
      }
      return { success: false, cancelled: true };
    } finally {
      setIsUploadingFiles(false);
      setUploadController(null);
    }
  }, []);

  const cancelUpload = useCallback(() => {
    if (uploadController) {
      uploadController.abort();
    }
  }, [uploadController]);
  const clearUploadedFiles = useCallback(() => {
    setUploadedFiles([]);
  }, []);

  const clearAttachedFiles = useCallback(() => {
    setAttachedFiles([]);
  }, []);
  return {
    // State
    uploadedFiles,
    attachedFiles,
    isUploadingFiles,
    uploadProgress,
    totalUploadProgress,
    // Actions
    validateAndAttachFiles,
    removeAttachedFile,
    uploadFilesWithProgress,
    cancelUpload,
    clearUploadedFiles,
    clearAttachedFiles,
  };
};
