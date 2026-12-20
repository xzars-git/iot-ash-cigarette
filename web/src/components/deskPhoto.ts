/**
 * Gets a phone photo ready to send: the camera's original (12 MP, 3 to 6 MB) is drawn smaller on a canvas and saved
 * as a JPEG. Why here and not on the server: the upload stays about 0.5 MB on a weak Wi-Fi link, and the browser draws
 * the photo the way the phone was held (orientation "from-image"), so no EXIF rotation is left to chase on the server.
 * 1920 px on the long side is more than the ash model sees (it resizes to 1280).
 *
 * Data flow: <input type=file capture> File ──shrinkPhoto──▶ JPEG Blob ──api/client.ts checkDesk──▶ POST /api/check
 */
import { fitWithin } from "../state/format";

export const PHOTO_LIMIT_PX = 1920;
const JPEG_QUALITY = 0.85;

/** A photo File → a JPEG Blob at most PHOTO_LIMIT_PX on its longer side. Rejects when the browser cannot read the format
 * (a HEIC photo on Android or a desktop, for one). */
export async function shrinkPhoto(file: Blob): Promise<Blob> {
  const picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  const canvas = document.createElement("canvas");
  try {
    const { width, height } = fitWithin(picture.width, picture.height, PHOTO_LIMIT_PX);
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("no room to draw the photo");
    context.drawImage(picture, 0, 0, width, height);
    return await new Promise((resolve, reject) =>
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("could not save the photo"))), "image/jpeg", JPEG_QUALITY));
  } finally {
    picture.close(); // a 12 MP bitmap is ~48 MB: free it now, not when the garbage collector gets to it
    canvas.width = canvas.height = 0; // iOS Safari keeps a canvas's memory until it is emptied
  }
}
