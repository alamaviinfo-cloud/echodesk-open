/** Phone photos above this size are shrunk before upload (mobile data, AI reading time). */
export const SHRINK_ABOVE_BYTES = 1.5 * 1024 * 1024;
/** Longest side after shrinking — still sharp enough to read a receipt or an ID card. */
export const MAX_SIDE_PX = 2000;

const SHRINKABLE = new Set(["image/jpeg", "image/png", "image/webp"]);

function scaledSize(width: number, height: number, maxSide: number) {
  const scale = Math.min(1, maxSide / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

/**
 * Returns a smaller JPEG of a large camera photo, or the original file when it
 * is small, not a plain image (HEIC, PDF) or the browser can't redraw it.
 */
export async function shrinkPhoto(file: File, maxSide = MAX_SIDE_PX, quality = 0.85): Promise<File> {
  if (!SHRINKABLE.has(file.type) || file.size <= SHRINK_ABOVE_BYTES) return file;
  if (typeof createImageBitmap !== "function" || typeof document === "undefined") return file;
  try {
    // "from-image" applies the EXIF rotation, so a portrait receipt stays upright.
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const { width, height } = scaledSize(bitmap.width, bitmap.height, maxSide);
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0, width, height);
    bitmap.close?.();
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
    if (!blob || blob.size >= file.size) return file;
    const name = file.name.replace(/\.[^.]+$/, "") || "foto";
    return new File([blob], `${name}.jpg`, { type: "image/jpeg", lastModified: file.lastModified });
  } catch {
    return file;
  }
}
