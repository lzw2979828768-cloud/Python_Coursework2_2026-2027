# Integrated walkthrough (E01-E06)

One final application, one input, one matrix. Every screenshot below was captured
in a single continuous session on the final `MainWindow` assembled by
`qr_app/presentation/gui.py` with one `QRService` and one `GenerationLog`. The
environment is Python 3.13.9, PyQt5 and the Agg matplotlib backend. The input
is `Merry Christmas` (15 bytes).

The four members' extensions operate on the same `QRResult`. E01 chooses the
version and error correction level. E02 scores the eight masks for that plan.
E03 reads the 25 recorded steps of that generation. E04 restyles the matrix and
checks the exported PNG. E06 decodes that styled PNG back to text. E05 records
each Generate attempt in the local CSV log. No extension writes to
`QRResult.matrix` (`matrix_writeable: false`), and its SHA-256 stays
`07e313ca2a5bf28f33a1f3c5c599a9a573c22c55695356c8080dd78bfba7f0f7` throughout.

Reproduce the whole sequence with:

```powershell
python -X utf8 scripts/capture_integration_walkthrough.py
```

The script writes the images below and
[walkthrough_verification.json](walkthrough/walkthrough_verification.json),
which records the interpreter, platform, git HEAD, matrix hash, capacity error,
mask scores, step count, risk levels, decoder results and log row count.

## Integrated walkthrough (E01–E06)

Times below are for the final 1.75x accelerated recording (`00:06:08`).

| Time | Stage | What is shown |
|---|---|---|
| 0:00–0:22 | Launch and input | Two university crests, seven sidebar pages, `Merry Christmas` (15 bytes) pre-filled |
| 0:22–1:02 | Stage 1 baseline | Baseline V1 / L / Mask 0 generated at 0:22, 25 steps, saved PNG at 0:39, local processing notice |
| 1:02–1:36 | Error handling | `EMPTY_INPUT` (1:02–1:10), `UNSUPPORTED_CHARACTER` (1:12–1:21), 25-byte `CAPACITY_EXCEEDED` (1:24–1:36), each explained while on screen |
| 1:36–2:03 | Restore input and E01 Auto | Error input cleared, `Merry Christmas` restored at 1:44, Extended + Auto still selects V1 / L |
| 2:03–2:16 | E01 capacity boundary | V2 / H capacity rejection at 14 bytes (2:03–2:09), Auto restored at 2:10 |
| 2:16–2:34 | E02 | Read-only Mask Analysis, eight penalty scores, recommended and used mask |
| 2:34–3:15 | E03 | Five teaching phases, 25 steps, arrow keys, progress bar, phase banner, `Save step PNG` |
| 3:15–4:16 | E04 presets and custom | Five presets with audience explanations, then custom options, risk level and Fix |
| 4:16–4:51 | E04 decoration and save | Washed Christmas-tree background at 4:16, nine-module navy Christmas border at 4:39, styled PNG saved |
| 4:51–5:15 | E06 | `zxing-cpp` local decode of the saved styled PNG at 4:55, four corners, plain text to copy |
| 5:15–5:33 | E05 | Local CSV log, four KPIs, two charts, recent list, `Refresh` rereads only |
| 5:33–5:58 | Information | Input rules, capacity, privacy and safety, contents links, `Back to Generate` |
| 5:58–6:08 | Final view | Return to Generate QR with the shared baseline and all six extensions working together |

The still figures below are extracted from the same continuous application and
provide a frame-by-frame cross-reference to the recording.

## 1. Launch the final application

![Generate QR page before submission](walkthrough/01_launch_generate.png)

**Figure 1.** The final merged application opens on Generate QR. The sidebar
exposes all seven pages from the four members. No text has been submitted yet,
so Preview and Save PNG wait for the first generation.

## 2. E01: automatic version and error correction selection

![E01 automatic selection for 15 bytes](walkthrough/02_e01_version_ecc.png)

**Figure 2.** With Mode `Extended`, Version `Auto`, ECC `Auto` and Mask `Auto`,
the 15-byte input `Merry Christmas` produces Version 1, ECC L, Mask 2, a
21 x 21 matrix with 17-byte capacity and 25 recorded steps. E01 supplies the
plan and the capacity check used by every later page.

## 3. E01: capacity boundary on the same input

![E01 capacity rejection at Version 2 Level H](walkthrough/03_e01_capacity_reject.png)

**Figure 3.** Switching only Version to 25 x 25 and ECC to H reduces capacity
to 14 bytes. The same input is rejected with `CAPACITY_EXCEEDED`, the byte hint
shows the one-byte overflow, the preview stays empty and Save PNG is disabled.
Manual choices are not silently lowered.

## 4. E02: eight-mask penalty scoring on that plan

![E02 Mask Analysis with eight candidates](walkthrough/04_e02_mask_analysis.png)

**Figure 4.** After restoring Version and ECC to Auto, Mask Analysis reads the
latest generation without submitting again. All eight candidates are shown
with N1 to N4 penalty scores and dark-module ratios. Mask 2 wins with 1069
points, 15 below runner-up Mask 4, and matches the mask used by the generator.

## 5. E03: the recorded steps of that generation

![E03 Step Guide on step 25](walkthrough/05_e03_step_guide.png)

**Figure 5.** Step Guide consumes the same `QRResult.trace_steps` read-only.
It shows all 25 captured steps, the phase banner, the English explanation, the
step 25 matrix snapshot, the step payload and the `Save step PNG` button. No
new generation runs when the user steps through or exports here.

## 6. E04: preset explanation and accessible preview

![E04 Color-blind safe preset](walkthrough/06_e04_preset.png)

**Figure 6.** Appearance renders the same matrix with the Color-blind safe
preset. Deep navy on white gives 15.4:1 contrast, LOW risk, and the text
explains who the preset is designed for and why it avoids red or green
distinctions.

## 7. E04: custom background with a scannability warning

![E04 custom background and frame with risk advice](walkthrough/07_e04_background_warning.png)

**Figure 7.** A local Christmas-tree picture behind the modules plus a gold
frame outside the quiet zone switches the preset to Custom and raises MEDIUM
risk. The warning names both issues and gives two concrete fixes above the
styled preview.

## 8. E04: exported styled PNG and decoder check

![Exported styled QR PNG](walkthrough/08_e04_styled_export.png)

**Figure 8.** The styled PNG exported from the options in Figure 7. An
independent `zxing-cpp` check decodes it back to `Merry Christmas`, confirming
that the appearance changes did not alter the encoded content.

## 9. E06: reading back the PNG produced by E04

![E06 Read QR decoding the styled export](walkthrough/09_e06_read_qr.png)

**Figure 9.** E06 opens the exact PNG from Figure 8 in the same application.
The decoded content is `Merry Christmas`, the image and corner box are shown,
and the text is decoded locally without opening links.

## 10. E05: logging the attempts from this run

![E05 Statistics after the continuous run](walkthrough/10_e05_statistics.png)

**Figure 10.** E05 reads the local pandas CSV log written during the sequence
above, including the successful generation and the rejected capacity attempt.
The KPI cards, activity chart, mask usage chart and recent-generations table
are computed from that log.

## 11. Information: rules and local data handling

![Information page](walkthrough/11_information.png)

**Figure 11.** The Information page closes the flow with input rules, character
capacity, data protection and the Python 3.13.9 environment. It is reachable
from the sidebar and from the rules links on Generate QR, Step Guide,
Appearance and Read QR.

## Verification summary

| Check | Observed value |
|---|---|
| Input text | `Merry Christmas` (15 bytes) |
| Matrix SHA-256 (unchanged across E01-E06) | `07e313ca2a5bf28f33a1f3c5c599a9a573c22c55695356c8080dd78bfba7f0f7` |
| E01 automatic plan | Version 1 / ECC L |
| E01 manual V2 / H boundary | 14 bytes maximum, 15-byte input rejected |
| E02 mask candidates and choice | 8 candidates, Mask 2 at 1069 points |
| E03 captured steps | 25 views from 25 trace steps |
| E04 preset / custom risk | Color-blind safe LOW (15.4:1), background with frame MEDIUM |
| E04 exported PNG decoded by `zxing-cpp` | `Merry Christmas` |
| E06 Read QR decoded text | `Merry Christmas` |
| E05 attempts recorded in this run | 3 |

Full machine-readable values are in
[walkthrough_verification.json](walkthrough/walkthrough_verification.json).

## Still to be captured by the student

1. **Teaching-lab run**: repeat the capture on Python 3.13.9 in the Polly Vacher
   lab and record the interpreter version and test result.

Individual module evidence and design notes are linked from sections 3 and 7 of
the top-level `README.md`. The controlled 12-configuration E04 appearance
experiment sits in `evidence/e04_reliability/`.
