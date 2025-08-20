import { useState, useCallback } from 'react';

export const useDragAndDrop = () => {
    const [isDragOverInput, setIsDragOverInput] = useState(false);

    const handleDragOver = useCallback((e) => {
        e.preventDefault();
        e.stopPropagation();
    }, []);

    const handleDragLeave = useCallback((e) => {
        e.preventDefault();
        e.stopPropagation();
    }, []);

    const handleInputDragOver = useCallback((e) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragOverInput(true);
    }, []);

    const handleInputDragLeave = useCallback((e) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragOverInput(false);
    }, []);

    const createDropHandler = useCallback((onFilesDropped) => {
        return async (e) => {
            e.preventDefault();
            e.stopPropagation();
            setIsDragOverInput(false);

            const files = Array.from(e.dataTransfer.files);
            if (files.length > 0) {
                await onFilesDropped(files);
            }
        };
    }, []);

    return {
        isDragOverInput,
        handlers: {
            onDragOver: handleDragOver,
            onDragLeave: handleDragLeave,
        },
        inputHandlers: {
            onDragOver: handleInputDragOver,
            onDragLeave: handleInputDragLeave,
        },
        createDropHandler
    };
};
