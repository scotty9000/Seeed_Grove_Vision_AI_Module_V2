## HX6538 Camera Datapath & WDMA SRAM Architecture

```mermaid
flowchart LR
    subgraph SENSOR["1. Sensor & Input Processor"]
        OV["OV5647 Sensor<br/>640×480 RAW10 (MIPI CSI-2)"] --> INP["INP Subsampler (2×)<br/>Downscales to 320×240"]
    end

    subgraph ISP["2. Hardware ISP & Parallel Split (SENSORDPLIB_PATH_INT_INP_HW5X5_JPEG)"]
        INP --> HW5X5["HW5×5 ISP Block<br/>Bayer Demosaic → 320×240 Color"]
        HW5X5 -->|"Uncompressed Path"| WDMA3_ENGINE["WDMA3 DMA Engine"]
        HW5X5 -->|"Compressed Path"| JPG_HW["Hardware JPEG Encoder"]
        JPG_HW --> WDMA2_ENGINE["WDMA2 DMA Engine"]
        CDM_UNUSED["HW2×2 / CDM Block<br/>(Disabled — Zero Power/Bus Load)"] -.->|"Inactive"| WDMA1_ENGINE["WDMA1 DMA Engine"]
    end

    subgraph SRAM["3. On-Chip Shared SRAM (1,924 KB)"]
        direction TB
        WDMA1_MEM["WDMA1: 0x3408F864 (381 KB / 0x5F400)<br/>RECLAIMED — Available for Match Ring Buffer"]
        WDMA2_MEM["WDMA2: app_get_jpeg_addr() (300 KB / 0x4B000)<br/>Hardware-Encoded 320×240 JPEG (~7–10 KB/frame)"]
        WDMA3_MEM["WDMA3: app_get_raw_addr() (230.4 KB / 0x38400)<br/>Uncompressed 320×240×3 RGB for NPU Input"]
    end

    WDMA1_ENGINE -.->|"Reclaimed"| WDMA1_MEM
    WDMA2_ENGINE -->|"DMA Write"| WDMA2_MEM
    WDMA3_ENGINE -->|"DMA Write"| WDMA3_MEM

    %% Styling
    style CDM_UNUSED fill:#2d333b,stroke:#8b949e,stroke-dasharray: 5 5,color:#adbac7
    style WDMA1_ENGINE fill:#2d333b,stroke:#8b949e,stroke-dasharray: 5 5,color:#adbac7
    style WDMA1_MEM fill:#1b4721,stroke:#3fb950,stroke-dasharray: 5 5,color:#ffffff
    style WDMA2_MEM fill:#1f3a5f,stroke:#58a6ff,color:#ffffff
    style WDMA3_MEM fill:#1f3a5f,stroke:#58a6ff,color:#ffffff
```

### WDMA Channel Summary

| DMA Channel | Hardware Source | SRAM Allocation (`cisdp_cfg.h`) | Role in Current Pipeline |
| :--- | :--- | :--- | :--- |
| **`WDMA1`** | `HW2×2` / `CDM` Motion Block | `0x5F400` (`381 KB`) — **Reclaimed** | Unused in `SENSORDPLIB_PATH_INT_INP_HW5X5_JPEG`; address overlapped with `WDMA2` to free SRAM |
| **`WDMA2`** | Hardware JPEG Encoder | `0x4B000` (`300 KB`) | Stores compressed `320×240` `.jpg` frames for UART streaming and match snapshots |
| **`WDMA3`** | `HW5×5` Color ISP | `0x38400` (`230.4 KB`) | Stores uncompressed `320×240×3` RGB frames cropped/resized to `192×192` for Ethos-U55 inference |
