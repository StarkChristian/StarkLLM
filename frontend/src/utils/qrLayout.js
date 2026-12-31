// How large the pairing QR code is drawn (Settings > Phone). A phone camera reads it fastest when each square is at
// least 8 screen pixels, the code keeps its 4-square quiet zone and a wide white surround keeps the camera's
// exposure from washing white into the black squares. Whole pixels per square keep the edges sharp; a narrow window
// may still scale the whole code down.
export const QR_QUIET = 4;        // squares of white around the code (the QR standard's quiet zone)
export const QR_MODULE_PX = 8;    // screen pixels per square
export const QR_SURROUND_PX = 24; // extra white around the quiet zone

export function qrLayout(size) {
  const n = Number.isInteger(size) && size > 0 ? size : 0;
  const side = n + 2 * QR_QUIET;
  return { side, quiet: QR_QUIET, modulePx: QR_MODULE_PX, px: side * QR_MODULE_PX, surround: QR_SURROUND_PX };
}
