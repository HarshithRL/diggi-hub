import { logger } from "@/utils/logger";

/**
 * Example component demonstrating centralized logger usage.
 * Shows INFO for lifecycle events, ERROR for failures, and DEBUG for diagnostics.
 */
export function DocumentUploadExample() {
  const handleUpload = async () => {
    logger.info("Document upload initiated", null, "DocumentUpload");

    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: new FormData(),
      });

      if (!response.ok) {
        throw new Error(`Upload failed with status ${response.status}`);
      }

      logger.info("Document uploaded successfully", null, "DocumentUpload");
    } catch (error) {
      logger.error("Document upload failed", error, "DocumentUpload");
    }
  };

  const handlePreview = () => {
    logger.debug("Preview requested", null, "DocumentUpload");
  };

  return (
    <div>
      <button onClick={handleUpload}>Upload</button>
      <button onClick={handlePreview}>Preview</button>
    </div>
  );
}
