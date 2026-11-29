import argparse
import os
import struct
import time
import cv2
import numpy as np
import serial
import serial.tools.list_ports

BAUD = 921600
SAVE_DIR = "captured_jpegs"
MAGIC = b"\xAA\x55\xAA\x55"


def select_com_port():
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("No COM ports detected. Connect the board and try again.")
        return None

    # Auto-select if a known Grove Vision AI V2 USB-serial chip (CH343/CH340/WCH) is found
    for p in ports:
        desc = f"{p.description} {p.manufacturer or ''}".lower()
        if any(k in desc for k in ["ch343", "ch340", "wch", "usb-enhanced-serial", "usb single serial"]):
            print(f"Auto-detected Grove Vision AI V2 on {p.device} ({p.description})")
            return p.device

    # If only one port exists, use it directly
    if len(ports) == 1:
        only_port = next(iter(ports))
        print(f"Using available port {only_port.device} ({only_port.description})")
        return only_port.device

    # Otherwise prompt the user with a numbered list
    print("\nAvailable COM ports:")
    for idx, p in enumerate(ports, start=1):
        print(f"  {idx}. {p.device} - {p.description}")

    choice = input("\nSelect port number or type COM port (e.g. COM9): ").strip()
    if choice.isdigit():
        sel = int(choice) - 1
        if 0 <= sel < len(ports):
            return list(ports)[sel].device
    return choice.upper() if choice else None


def main():
    parser = argparse.ArgumentParser(description="Grove Vision AI V2 JPEG Grabber")
    parser.add_argument("--port", default=None, help="Serial COM port (e.g. COM9)")
    parser.add_argument("--baud", type=int, default=BAUD, help="Baud rate (default: 921600)")
    args = parser.parse_args()

    port = args.port or select_com_port()
    if not port:
        return

    os.makedirs(SAVE_DIR, exist_ok=True)
    ser = serial.Serial(port, args.baud, timeout=1)
    if hasattr(ser, "set_buffer_size"):
        ser.set_buffer_size(rx_size=262144, tx_size=16384)

    buf = bytearray()
    last_frame = None
    print(f"Streaming JPEGs from {port} at {args.baud} baud... SPACE = save image, Q = quit.")

    try:
        while True:
            chunk = ser.read(ser.in_waiting or 4096)
            if chunk:
                buf.extend(chunk)

            idx = buf.find(MAGIC)
            if idx != -1:
                if idx > 0:
                    del buf[:idx]

                if len(buf) >= 8:
                    (jpeg_len,) = struct.unpack("<I", buf[4:8])
                    if 0 < jpeg_len < 200000:
                        if len(buf) >= 8 + jpeg_len:
                            jpeg_bytes = bytes(buf[8 : 8 + jpeg_len])
                            del buf[: 8 + jpeg_len]

                            img = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                            if img is not None:
                                last_frame = jpeg_bytes
                                cv2.imshow("Grove Vision AI V2 - JPEG Streamer (640x480)", img)
                    else:
                        del buf[:4]

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord(" ") and last_frame is not None:
                fname = os.path.join(SAVE_DIR, f"img_{int(time.time() * 1000)}.jpg")
                with open(fname, "wb") as f:
                    f.write(last_frame)
                print(f"Saved {fname}")
    finally:
        ser.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
