export const validateFiles = (files) => {
  const errors = [];
  const maxSize = 500 * 1024 * 1024; // 500MB
  const allowedTypes = ["application/pdf", "text/plain"];

  for (const file of files) {
    if (file.size > maxSize) {
      errors.push(`${file.name} is too large (max 500MB)`);
    }
    if (!allowedTypes.includes(file.type)) {
      errors.push(
        `${file.name} has unsupported type (only PDF and TXT allowed)`
      );
    }
  }

  return errors;
};

export const formatFileSize = (bytes) => {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
};

export const createFileAttachment = (file) => ({
  name: file.name,
  type: file.type,
  size: file.size,
  file: file,
});
