import argparse
import os
import struct
import time
import cv2
import numpy as np
import serial
import serial.tools.list_ports

BAUD = 921600
SAVE_DIR = "captured_192"
LABELS = ["cat", "nocat"]
THRESHOLD = 80
MAGIC = b"\xAA\x55\xAA\x55"


def select_com_port():
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("No COM ports detected.")
        return None
    for p in ports:
        desc = f"{p.description} {p.manufacturer or ''}".lower()
        if any(k in desc for k in ["ch343", "ch340", "wch", "usb-enhanced-serial", "usb single serial"]):
            print(f"Auto-detected Grove Vision AI V2 on {p.device}")
            return p.device
    if len(ports) == 1:
        return ports.device
    for idx, p in enumerate(ports, start=1):
        print(f"  {idx}. {p.device} - {p.description}")
    choice = input("Select port number or type COM port (e.g. COM9): ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(ports):
        return ports[int(choice) - 1].device
    return choice.upper() if choice else None


def main():
    parser = argparse.ArgumentParser(description="Grove Vision AI V2 Unified JPEG + Classifier Streamer")
    parser.add_argument("--port", default=None, help="Serial COM port (e.g. COM9)")
    parser.add_argument("--baud", type=int, default=BAUD)
    args = parser.parse_args()

    port = args.port or select_com_port()
    if not port:
        return

    os.makedirs(SAVE_DIR, exist_ok=True)
    ser = serial.Serial(port, args.baud, timeout=1)
    if hasattr(ser, "set_buffer_size"):
        ser.set_buffer_size(rx_size=262144, tx_size=16384)

    buf = bytearray()
    last_crop_192 = None
    print(f"Streaming from {port} at {args.baud} baud... SPACE = save 192x192 image, Q = quit.")

    try:
        while True:
            chunk = ser.read(ser.in_waiting or 4096)
            if chunk:
                buf.extend(chunk)

            idx = buf.find(MAGIC)
            if idx != -1:
                if idx > 0:
                    del buf[:idx]

                if len(buf) >= 10:
                    jpeg_len, class_idx, conf = struct.unpack("<IBB", buf[4:10])
                    if 0 < jpeg_len < 100000:
                        if len(buf) >= 10 + jpeg_len:
                            jpeg_bytes = bytes(buf[10 : 10 + jpeg_len])
                            del buf[: 10 + jpeg_len]

                            img = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                            if img is not None:
                                h, w = img.shape[:2]
                                crop_size = min(w, h)
                                x0 = (w - crop_size) // 2
                                y0 = (h - crop_size) // 2

                                cropped = img[y0 : y0 + crop_size, x0 : x0 + crop_size]
                                last_crop_192 = cv2.resize(cropped, (192, 192), interpolation=cv2.INTER_AREA)

                                # Upscale 2x for comfortable viewing (640x480)
                                preview = cv2.resize(img, (w * 2, h * 2), interpolation=cv2.INTER_LINEAR)
                                cv2.rectangle(preview, (x0 * 2, y0 * 2), ((x0 + crop_size) * 2, (y0 + crop_size) * 2), (0, 255, 0), 2)

                                label = LABELS[class_idx] if class_idx < len(LABELS) else f"cls_{class_idx}"
                                is_match = (class_idx == 0 and conf >= THRESHOLD)
                                color = (0, 255, 0) if is_match else (0, 165, 255)
                                text = f"{'MATCH: ' if is_match else ''}{label} ({conf}%)"
                                cv2.putText(preview, text, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.85, color, 2)
                                cv2.imshow("Grove Vision AI V2 - Unified Stream", preview)
                    else:
                        del buf[:4]

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord(" ") and last_crop_192 is not None:
                fname = os.path.join(SAVE_DIR, f"img_{int(time.time() * 1000)}_192.jpg")
                cv2.imwrite(fname, last_crop_192)
                print(f"Saved 192x192 image: {fname}")
    finally:
        ser.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
