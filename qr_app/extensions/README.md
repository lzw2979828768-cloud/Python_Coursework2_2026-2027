# Personal extension modules

Confirmed team ownership (updated 2026-12-25):

| Member | Personal extension | Module / page | Status |
|---|---|---|---|
| lzw | E01 Version and error correction level | `version_selector.py`, CLI/GUI controls | Integrated |
| ymr | E02 Eight masks and penalty scoring | `mask_selector.py`, Mask Analysis | Integrated |
| Zhang Yuehan | E03 Step-by-step teaching guide | `step_explainer.py`, `steps_panel.py` | Integrated |
| Zhang Yuehan | E04 Accessible appearance customisation | `appearance.py`, `appearance_panel.py` | Integrated |
| ZhangTaocheng | E05 Usage log and statistics | `usage_log.py`, `usage_stats.py`, `stats_panel.py` | Integrated |
| ZhangTaocheng | E06 QR image reading | `qr_app/reading.py`, Read QR | Integrated |

Two members chose to implement two extensions each. Each extension has its own independent module, tests and evidence. With all six extensions integrated, Group 01 has completed the full basic and extended functionality.

## Module notes

- `version_selector.py`: E01 version/ECC selection and capacity queries. Wired into CLI and GUI.
- `mask_selector.py`: E02 eight masks, N1–N4 scoring and automatic or manual selection. Wired into CLI and GUI.
- `step_explainer.py`: E03 step-by-step teaching views built from real `QRResult.trace_steps`. Display-only; never regenerates data. Wired into the desktop **Step Guide** page.
- `appearance.py`: E04 accessible presets, contrast checks and styled PNG rendering. Display-only; never modifies `QRResult.matrix`. Wired into the desktop **Appearance** page.
- `qr_app/reading.py`: E06 image decoding support, delegated to `zxing-cpp`.
- `qr_app/usage_log.py` and `qr_app/usage_stats.py`: E05 local CSV logging and pandas summaries.

Module presence alone does not enable a capability in `QRService`. The desktop startup file `qr_app/presentation/gui.py` explicitly enables the final integrated application pages.
