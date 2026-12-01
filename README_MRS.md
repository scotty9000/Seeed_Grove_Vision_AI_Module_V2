Steps to compile and flash for the tflm_mb_cls example

cd .\EPII_CM55M_APP_S\
in makefile change
 APP_TYPE = tflm_mb_cls

cd C:\Repos\Seeed_Grove_Vision_AI_Module_V2\EPII_CM55M_APP_S
make clean
make

should generate an elf, cd to ../we2_image_gen_local then copy the elf to inout_case1_secboot/
cd ..\we2_image_gen_local\
cp ..\EPII_CM55M_APP_S\obj_epii_evb_icv30_bdv10\gnu_epii_evb_WLCSP65\EPII_CM55M_gnu_epii_evb_WLCSP65_s.elf input_case1_secboot\
then run this to gen an image
./we2_local_image_gen project_case1_blp_wlcsp.json
flash the image + (example) tflite to the we2
PS C:\Repos\Seeed_Grove_Vision_AI_Module_V2> python xmodem\xmodem_send.py --port=COM9 --baudrate=921600 --protocol=xmodem --file=we2_image_gen_local\output_case1_sec_wlcsp\output.img --model="model_zoo\tflm_mb_cls\qat_pruning_model_vela.tflite 0xB7B000 0x0000


Using the Cat classifier  tflite :
python xmodem\xmodem_send.py --port=COM9 --baudrate=921600 --protocol=xmodem --file=we2_image_gen_local\output_case1_sec_wlcsp\output.img --model="classifier\firmware\vela_output\cat_mobilenetv2_160_rgb_int8_vela.tflite 0xB7B000 0x0000"


b''
b'!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!'
b'!!  Please keep the power on during the program upgrade process  !!'
b'!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!'
b''
b''
b'Send data using the xmodem protocol from your terminal'
xmodem_sending >> we2_image_gen_local\output_case1_sec_wlcsp\output.img
[██████████████████████████████] 100.00% 4480/4480 error: 0

xmodem_send bin file done!!
generate _temp_model_0_preamble_data.bin for model_zoo\tflm_mb_cls\qat_pruning_model_vela.tflite preamble data
xmodem_sending >> _temp_model_0_preamble_data.bin
[██████████████████████████████] 100.00% 1/1 error: 0

xmodem_send bin file done!!
xmodem_sending >> model_zoo\tflm_mb_cls\qat_pruning_model_vela.tflite
[██████████████████████████████] 100.00% 13318/13318 error: 0

xmodem_send bin file done!!
xmodem_send bin file result =  True
b'\x06'
b''
b'Do you want to end file transmission and reboot system? (y)'

Firmware upgrade completed, restart WE2 ...


# Grove Vision AI V2 — Standalone Cat Classifier & JPEG Streamer

Standalone Edge Impulse MobileNetV2 (`192×192`, `int8`) image classifier running on the **Seeed Grove Vision AI Module V2 (`Himax HX6538` / WiseEye2)** with Ethos-U55 NPU acceleration, hardware GPIO/LED triggers, and simultaneous live JPEG + inference streaming over UART.

---

## System Architecture

```mermaid
flowchart TD
    OV[OV5647 Camera Sensor<br/>640x480 RAW10 MIPI] --> INP[INP Subsampler 2x<br/>320x240]
    INP --> ISP[HW5x5 Hardware ISP<br/>Demosaic to 320x240 RGB]

    ISP -->|WDMA3: Planar RGB| SRAM_RGB[(SRAM: raw_addr<br/>320x240x3)]
    ISP -->|WDMA2: HW JPEG Engine| SRAM_JPG[(SRAM: jpeg_addr<br/>320x240 ~7 KB JPEG)]

    SRAM_RGB --> CPU_CROP[Cortex-M55 CPU<br/>Center-Crop 240x240 & Resize to 192x192<br/>Shift uint8 to int8 -128]
    CPU_CROP --> NPU[Ethos-U55 NPU<br/>MobileNetV2 192x192 Vela Model]

    NPU --> LOGIC{cat >= 80%?}
    LOGIC -->|Yes| HIGH[GPIO20 USER_LED = HIGH<br/>AON_GPIO0 Pin D0 = 3.3V]
    LOGIC -->|No| LOW[GPIO20 USER_LED = LOW<br/>AON_GPIO0 Pin D0 = 0V]

    LOGIC --> UART[UART0 TX @ 921600 baud<br/>10B Header + JPEG Payload]
    SRAM_JPG --> UART
    UART --> PC[unified_streamer.py<br/>Live Preview + 192x192 Dataset Grabber]
```

---

## Hardware & Pinout

* **Board:** Seeed Grove Vision AI Module V2 (`HX6538` Cortex-M55 @ 400 MHz + Arm Ethos-U55 NPU)
* **Camera:** Raspberry Pi Camera v1.3 (`OV5647`)
* **Onboard Status LED:** `GPIO20` (`USER_LED` — ON when `cat >= 80%`)
* **External Trigger Output:** `AON_GPIO0` (**XIAO Header Pin D0** — `3.3V` HIGH when `cat >= 80%`, `0V` LOW otherwise)
* **Standalone Power:** Runs autonomously via USB-C power bank or `5V`/`GND` header pins without a host PC or XIAO microcontroller attached.

---

## Key Files

| Path | Description |
| :--- | :--- |
| `EPII_CM55M_APP_S/makefile` | Configured with `APP_TYPE = tflm_mb_cls` |
| `EPII_CM55M_APP_S/app/scenario_app/tflm_mb_cls/cvapp_mb_cls.cpp` | `192×192` planar-RGB center-crop, Ethos-U55 NPU inference, `GPIO20`/`AON_GPIO0` control, and 10-byte header + JPEG UART packet sender |
| `classifier/image_streamer/unified_streamer.py` | PC viewer displaying live upscaled video, green `192×192` FOV crop box, live `cat`/`nocat` confidence overlay, and `Spacebar` snapshot saving |
| `firmware_builds/` | Prebuilt `.img` firmware binaries for quick flashing |

---

## UART Binary Packet Format (`921600` Baud)

Each frame transmitted over `UART0` uses a 10-byte header followed immediately by the raw JPEG payload:

| Offset | Size | Field | Description |
| :--- | :--- | :--- | :--- |
| `0..3` | 4 bytes | `Magic` | `0xAA 0x55 0xAA 0x55` sync marker |
| `4..7` | 4 bytes | `jpeg_len` | Little-endian `uint32` byte length of JPEG payload |
| `8` | 1 byte | `class_idx` | Top predicted class (`0 = cat`, `1 = nocat`) |
| `9` | 1 byte | `conf` | Confidence percentage (`0–100`) |
| `10..` | `jpeg_len` bytes | `JPEG` | Hardware-encoded `320×240` JPEG frame |

---

## Build & Flash Workflow

### 1. Compile Firmware (`EPII_CM55M_APP_S`)
```bash
cd EPII_CM55M_APP_S
make
```

### 2. Generate Signed Boot Image (`output.img`)
```bash
cp obj_epii_evb_icv30_bdv10/gnu_epii_evb_WLCSP65/EPII_CM55M_gnu_epii_evb_WLCSP65_s.elf ../we2_image_gen_local/input_case1_secboot/
cd ../we2_image_gen_local
./we2_local_image_gen.exe project_case1_blp_wlcsp.json
```

### 3. Flash Firmware Only (Preserves Vela `.tflite` at `0xB7B000`)
```bash
cd ..
python xmodem/xmodem_send.py --port=COM9 --baudrate=921600 --protocol=xmodem --file=we2_image_gen_local/output_case1_sec_wlcsp/output.img
```
*(Press the hardware **RST** button on the board when prompted).*

### 4. Flash Firmware + Vela `.tflite` Model Together (Full Flash)
```bash
python xmodem/xmodem_send.py --port=COM9 --baudrate=921600 --protocol=xmodem --file=we2_image_gen_local/output_case1_sec_wlcsp/output.img --model="classifier/firmware/ei-cat-classifier-v2-ethos-u55.tflite 0xB7B000 0x00000"
```

---

## Live Preview & Dataset Capture

Run the companion viewer on Windows/Linux/macOS (`pyserial`, `opencv-python`, `numpy`):

```bash
python classifier/image_streamer/unified_streamer.py
```
* **Auto-detects** the CH343/WCH serial port (or pass `--port COM9`).
* **Green Box:** Marks the exact `240×240` center-square crop (`Fit shortest axis`) resized to `192×192` for the model.
* **`SPACE`:** Saves a `192×192` cropped `.jpg` to `captured_192/` for retraining in Edge Impulse.
* **`Q`:** Exits the viewer.

Yes — ~80% of the main shared SRAM (~1.55 MB out of 1.92 MB) is spoken for, mostly because Himax's default cisdp_cfg.h reserves huge static DMA buffers (WDMA1 + WDMA2 + WDMA3 = ~975 KB) alongside the 450 KB Tensor Arena.
If you ever need to free up ~400–500 KB of SRAM cleanly without losing any functionality:

3 Easy Ways to Reclaim ~500 KB of SRAM

1. Shrink tensor_arena_size (450 KB → ~280–300 KB):
	• 450 KB is just an arbitrary upper bound set in cvapp_mb_cls.cpp. You can print mb_cls_static_interpreter.arena_used_bytes() right after AllocateTensors() to see the exact byte count your 192×192 Vela model actually needs, then trim the excess 150+ KB.
2. Reclaim unused WDMA1 (381 KB):
	• SENDPLIB_WDMA1_ADDR reserves 0x5F400 (381 KB) for hardware motion detection (CDM / HW2x2), which SENSORDPLIB_PATH_INT_INP_HW5X5_JPEG doesn't even write to! Pointing SENDPLIB_WDMA2_ADDR directly to SENDPLIB_WDMA1_ADDR in cisdp_cfg.h immediately frees 381 KB of contiguous SRAM.
3. Trim WDMA2 JPEG ring buffer (300 KB → ~64 KB):
	• 0x4B000 (300 KB) holds dozens of cyclic JPEG slots, whereas single-frame UART streaming only needs ~32–64 KB.
