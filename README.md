# QR Generator

## Functionality and operation

The program generates QR codes from user text through a CLI and a PyQt5 desktop
application. The baseline implements ISO-8859-1 Byte mode, Reed-Solomon level L,
a 21x21 Version 1 matrix, function patterns, format information, Mask 0 and a
25-step trace. Extensions add V1/V2 and L/M/Q/H selection, eight masks with
penalty scoring, a step-by-step teaching guide, accessible appearance presets,
local usage statistics and QR image reading. Text stays local. QR codes are not
encryption and do not authenticate content. Check links before opening them.

Environment: Python **3.13.9**, NumPy, reedsolo, matplotlib, PyQt5, pandas,
zxing-cpp. Reproduce with Anaconda3 2025.12-2:

```powershell
conda create -n cs2pp python=3.13.9
conda activate cs2pp
python -m pip install -r requirements-gui.txt
python main_cli.py --text "known" --show-steps
python main_gui.py
python -X utf8 -m unittest discover -s tests -v
```

CLI options include `--text`, `--version 1|2|auto`, `--ecc L|M|Q|H|auto`,
`--mask 0..7|auto`, `--show-steps`, `--save-png PATH` and `--output PATH`.
The GUI provides Generate QR, Step Guide, Appearance, Read QR, Mask Analysis,
Statistics and Information. Stage 1 examples: [evidence/README.md](evidence/README.md).

Shared flow:

`CLI or GUI input` -> `QRService` -> `Byte encoder and Reed-Solomon` ->
`Matrix builder and patterns` -> `E01 version/ECC, E02 mask` ->
`QRResult (matrix, trace, scores)`

One `QRResult` feeds `Generate QR and PNG export` -> `PNG file` -> `E06 Read QR`,
and in parallel `E03 Step Guide`, `E04 Appearance` and `E05 Statistics`.

Core modules are in `qr_app/core/`, the shared flow in `qr_app/service.py`,
adapters in `qr_app/presentation/` and personal extensions in
`qr_app/extensions/`.

## Implemented enhancements

Two members chose to implement two extensions each. With all six extensions
integrated, Group 01 has completed the full basic and extended functionality.

| Extension | Owner | Code | Documentation |
|---|---|---|---|
| E01 Version and ECC level | lzw | `extensions/version_selector.py` | [docs/version_selector.md](docs/version_selector.md) |
| E02 Eight masks and penalty | ymr | `extensions/mask_selector.py` | [docs/mask_selector_delivery.md](docs/mask_selector_delivery.md) |
| E03 Step-by-step guide | ZhangYuehan | `extensions/step_explainer.py`, `presentation/steps_panel.py` | [docs/step_explainer.md](docs/step_explainer.md) |
| E04 Accessible appearance | ZhangYuehan | `extensions/appearance.py`, `filtering.py`, `validation.py`, `presentation/appearance_panel.py` | [docs/appearance.md](docs/appearance.md) |
| E05 Usage log and statistics | ZhangTaocheng | `usage_log.py`, `usage_stats.py`, `presentation/stats_panel.py` | [docs/statistics.md](docs/statistics.md) |
| E06 QR image reading | ZhangTaocheng | `reading.py`, `presentation/read_panel.py` | [docs/information.md](docs/information.md) |

## Programming paradigms

Imperative ([`encode_text`](qr_app/core/byte_encoder.py#L17)): sequential
checks and loops build the ISO-8859-1 bytes, mode/count bits, terminator and
padding codewords.

```python
try:
    return text.encode("iso-8859-1", errors="strict")
except UnicodeEncodeError:
    raise QRGenerationError(ErrorCode.UNSUPPORTED_CHARACTER, ...) from None
```

Functional ([`select_mask`](qr_app/extensions/mask_selector.py#L88)): eight
immutable mask predicates and a pure scoring function choose the candidate:

```python
best = min(scores, key=lambda m: (scores[m].total, m))
```

Object-oriented ([`QRService`](qr_app/service.py#L86)): one service object owns
selectors and logging and serves both CLI and GUI:

```python
class QRService:
    def __init__(self, *, version_selector=None, mask_selector=None,
                 usage_logger=None) -> None:
        self._version_selector = version_selector
        self._mask_selector = mask_selector
        self._usage_logger = usage_logger
```

## Concrete weaknesses

1. `qr_app/core/byte_encoder.py:17`, `encode_text`: ISO-8859-1 only
   (`text.encode("iso-8859-1", errors="strict")`). Other characters raise
   `UNSUPPORTED_CHARACTER`. No ECI or UTF-8 mode.
2. `qr_app/service.py:130`, `generate_qr`: Version 1-2 only. Larger versions,
   multi-segment encoding and Kanji mode are not implemented.
3. `qr_app/reading.py:55`, `read_qr_image`: delegates decoding to `zxing-cpp`
   instead of implementing detector and bit extraction from pixels.
4. `qr_app/extensions/appearance.py:229`, `assess_risk`: rounded modules, low
   contrast, filters and custom background pictures can reduce scan reliability.
   Exported PNGs are checked with `zxing-cpp` and WeChat on iPhone 17 Pro Max.
5. `qr_app/usage_log.py:42`, `GenerationLog.append_attempt`: stores submitted
   text in a local CSV (`row = pd.DataFrame([_row(request, result)], ...)`).
   It is not secure storage.

## Integration walkthrough

See the [illustrated walkthrough](evidence/integration/README.md) for all six extensions.

## References and AI use

References: Thonky QR Code Tutorial (`thonky.com/qrcode`), Hughes & Jones
(2011), Salas et al. (2005), plus `reedsolo`, `matplotlib`, `PyQt5`, `pandas`
and `zxing-cpp` documentation.

AI use statement: ChatGPT was used to explain QR concepts, brainstorm design
options and suggest debugging approaches. All submitted code and written work
were written and checked by the group.
