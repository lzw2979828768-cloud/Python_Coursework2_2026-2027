# E04: Accessibility-aware QR customisation

Owner: `ZhangYuehan`

Status: implemented and integrated into the desktop application.

## Purpose

The **Appearance** page lets users change how the latest QR matrix looks so
they can read it more comfortably, while keeping it scannable. The binary
`QRResult.matrix` is never edited. A user picks a preset for their viewing
condition, adjusts individual options if needed, reads the risk warning for
that combination, and exports a PNG that is decoded back independently.

Visual readability and scan reliability are checked separately. A code can
look clear to a person and still fail on an older phone, so the page shows the
heuristic risk level and the actual decoder result in different places.

## Design basis

**Contrast.** The 7:1 target is borrowed from WCAG AAA text contrast as a
conservative heuristic. It is not a QR standard threshold. Below 4.5:1 is rated
HIGH risk, and 4.5:1 to 7:1 is MEDIUM. The 12-configuration experiment in
`evidence/e04_reliability/reliability_matrix.md` shows why the levels are only
guidance: a modern decoder still read some HIGH risk settings.

**Quiet zone.** Four modules is the minimum, matching the baseline layout.
`AppearanceOptions` rejects smaller values.

**Colour vision deficiency.** The presets rely on luminance contrast rather
than red and green, so they stay distinguishable for colour-blind users.

**Low glare is not low brightness.** Low glare means strong ambient light or a
reflective screen, so `low_glare` uses soft dark slate on off-white. A dim
screen needs the largest possible luminance gap, so `high_contrast` (pure black
on white, 21:1) is recommended for that case instead.

**Colour inversion.** The brief names this as a risk case. The check catches
both an inverted colour assignment (dark colour at least as light as the
background) and the `invert` PNG filter, and rates either HIGH.

**Logos.** A centre logo is deliberately not implemented. It would cover data
and error-correction modules. V1-L holds 17 bytes with 7 ECC codewords and
V2-L holds 32 bytes, so a reliable logo needs a quantified occlusion budget,
an error-correction margin proof and multi-device validation. Stating this
boundary is preferable to shipping an unverified logo feature.

## User conditions and presets

| Brief condition | Recommended preset | Design rationale |
|---|---|---|
| Colour vision deficiency | `colorblind_safe` | Deep navy on white (15.4:1). No red/green distinction. |
| Poor eyesight | `high_contrast` | Pure black on white (21:1), 6-module quiet zone, 12 px modules. |
| Low screen brightness | `high_contrast` | Maximum luminance separation with a pure white background. |
| Older devices | `high_contrast` or `standard` | Square modules, plain colours, no image filter. |
| Poor QR scanners | `print_safe` or `standard` | Near-black on white (18.9:1), wider quiet zone, larger modules. |
| Strong ambient light and reflective screens | `low_glare` | Soft slate on off-white (11.4:1), still above the 7:1 target. |

| Preset | Foreground | Background | Shape | Quiet zone | Module size | Contrast |
|---|---|---|---|---:|---:|---:|
| Standard | `#000000` | `#FFFFFF` | Square | 4 | 10 px | 21.0:1 |
| High contrast | `#000000` | `#FFFFFF` | Square | 6 | 12 px | 21.0:1 |
| Color-blind safe | `#0B2545` | `#FFFFFF` | Square | 4 | 10 px | 15.4:1 |
| Low glare | `#243746` | `#F4F7FB` | Square | 4 | 10 px | 11.4:1 |
| Print safe | `#111111` | `#FFFFFF` | Square | 6 | 12 px | 18.9:1 |

`preset_description()` explains each preset in plain text, and
`preset_scenarios()` lists the conditions it addresses. The six cards sit in a
two-column by three-row grid with the same pale fill. The selected card is
marked by a thicker theme-blue border rather than a filled block, so the colour
swatch stays easy to judge. Manual changes switch the state to `custom`, whose
explanation says the configuration differs from the selected preset. Uploaded
filenames are shortened to fit the button width.

The summary, export size, preset explanation and `Designed for` line sit in one
grey card below the QR preview. Brown risk warnings and their fixes appear
above the preview only when there are findings, so a low-risk appearance has no
empty warning band. The preview canvas and warning area have fixed bounds so
switching options never overlaps the code. Before any QR is generated, a dashed
preview fills the space between **Styled preview** and **Save styled PNG**.

Secondary controls (`Module colour`, `Background colour`, both `Choose` and
`Clear` buttons, and `Save styled PNG`) share one white bordered button style,
while primary actions on other pages (`Generate`, `Choose image...`) remain
solid blue. The `Appearance rules →` link opens the `appearance` section of
Information, with the same **Good to know** pattern used on Read QR and
Generate QR. All arrow links use the same transparent, borderless style.

`Module size` changes the resolution of the exported PNG only. The on-screen
preview fits the panel, and the page shows the resulting export size straight
away, for example `Saved PNG: 16 px per module (464 x 464 px).`

## Three-level risk assessment

`assess_risk(options)` returns a `RiskAssessment` with `level` (LOW, MEDIUM,
HIGH), `findings`, `contrast` and `is_heuristic=True`. Each finding has a
`problem`, an `impact` and a `fix`. The GUI shows the risk level in the summary,
the problems in the warning area and the fixes below them.
`assess_scannability()` is kept as a backward-compatible wrapper. The overall
level is the highest finding.

| Level | Trigger | Fix shown to the user |
|---|---|---|
| HIGH | Contrast below 4.5:1 | Use black modules on a white background. |
| MEDIUM | Contrast below the 7:1 design target | Use black modules on a white background for a 21:1 ratio. |
| HIGH | Inverted colours | Restore dark modules on a light background. |
| MEDIUM | Rounded or circular modules | Use square modules for the widest scanner compatibility. |
| HIGH / MEDIUM | Module size below 6 px / below 8 px | Increase module size to at least 8 px, or 12 px for print. |
| MEDIUM | Frame outside the quiet zone | Clear the frame option or keep other content away from the QR code. |
| HIGH / MEDIUM / LOW | `invert` / `sharpen` or `contrast` / `grayscale` filter | Use no filter for the widest scanner compatibility. |
| MEDIUM | Background picture behind the modules | Use a light picture, clear the background, or scan the saved PNG with a phone before sharing. |

## Image filters

Filters default to `none` and run on a rendered PNG copy in `filtering.py`.
They never change the binary matrix. The live preview and the saved PNG use the
same filtered image.

| Filter | Effect | Risk level |
|---|---|---|
| No filter | Exact module edges, widest scanner compatibility | LOW |
| Grayscale | Removes colour. Little effect on black and white codes | LOW |
| Sharpen | Unsharp mask. Can create edge artifacts | MEDIUM |
| Contrast enhancement | Increases contrast. Can clip modules | MEDIUM |
| Colour inversion | Swaps dark and light areas | HIGH |

## Custom background and border pictures

**Choose background image** places a local PNG or JPG behind the modules.
**Clear background** removes it. The picture stays on this computer and is
never uploaded. Unlike a centre logo, it covers no data. Two safeguards keep
it readable: the quiet zone stays solid `light_color`, so finder, separator and
timing patterns keep a clean margin. The cropped picture inside the
`size × size` module area is blended with a 55% light matte
(`load_background_array()`) so dark modules keep local contrast against the
illustration. Selecting a background switches the preset to `custom`, adds a
MEDIUM finding with a concrete fix, and triggers a `zxing-cpp` decode check of
the exported PNG. Figures 7 and 8 of
`evidence/integration/README.md` show a Christmas-tree background with the
MEDIUM warning and its exported PNG decoding back to `Merry Christmas`.

When **Frame** is on together with a background picture, the rectangular dark
frame becomes a rounded gold border (`#D4A72C`) around the solid quiet zone.
Both outlines are anchored one module inside the image edge on all four sides
so the stroke stays symmetric before and after colour inversion. The same two
figures show that option in the final application. Without a
background picture the original dark frame is unchanged.

**Choose border image** uploads a local PNG or JPG as a decorative band
outside the quiet zone, and **Clear border** removes it. **Choose border width**
sets that band to 3, 5, 7 or 9 modules (default 5). Without an uploaded border
picture, the same control sets the thickness of the thin built-in outline,
capped so it never reaches into the quiet zone. A solid `light_color`
quiet-zone rectangle is drawn over the centre, so no data, finder or timing
module is covered. The border picture has no light wash (`_FRAME_WASH = 0.0`)
and replaces the default frame outline completely. Both uploaded pictures are
fitted and drawn with Lanczos resampling at the exported pixel resolution
(`side * module_pixels`), so fine artwork is not reduced to a coarse module
grid first. A MEDIUM finding with a fix is added and the exported PNG is
checked by `zxing-cpp`. Figures 7 to 9 of `evidence/integration/README.md`
show the same warning, decoder check and round-trip read path in the final
application.

The quiet zone and the border band are nested layers rather than duplicates.
**Quiet zone** (4, 6 or 8 modules, minimum 4 by the QR specification) is the
solid margin directly around the modules that scanners need to locate the
finder patterns. **Border width** (3, 5, 7 or 9 modules) is the decorative
band outside that quiet zone. One festive example combines both: a local
Christmas picture softly washed behind the 21 x 21 modules, a solid
four-module white quiet zone left untouched around the code, and a nine-module
dark navy border picture with a gold star and gift motifs wrapping outside
that quiet zone. At 8 px per module the exported PNG is 376 x 376 px, while
the underlying binary matrix remains unchanged.

## Decoder-based validation

`validation.py` decodes the saved PNG with `zxing-cpp` and compares the text
with the submitted input. The result appears separately from the visual risk
level. If the decoder is unavailable, the panel asks for a real phone scan
instead of claiming a pass.

`evidence/e04_reliability/reliability_matrix.md` records a controlled run over 12
configurations of the same `known` matrix. Ten decoded successfully. Rounded
and circular modules failed, while inverted colours and the invert filter
passed even though they are rated HIGH for older scanners.

The group also tested the exports on an
iPhone 17 Pro Max with the WeChat scanner. All 12 exported PNGs and the
Christmas-tree styled export decoded back to `known` on that phone, including
the two rounded-module cases rejected by `zxing-cpp`. This supports the
heuristic interpretation of the risk levels without claiming universal scanner
support.

## Files

| File | Responsibility |
|---|---|
| `qr_app/extensions/appearance.py` | Presets, condition mapping, contrast ratio, risk assessment, non-Qt rendering. |
| `qr_app/extensions/filtering.py` | Optional PNG-copy filters and filtered figure rendering. |
| `qr_app/extensions/validation.py` | Independent `zxing-cpp` decode check of an exported PNG. |
| `qr_app/presentation/appearance_panel.py` | Qt panel with presets, options, export size feedback, risk and fix display, preview, export and Good to know link. |
| `qr_app/presentation/main_window.py` | Adds the page when `show_appearance=True` and connects it to the generation panel's update signal. |
| `qr_app/presentation/icons.py` | Adds the `appearance` navigation icon. |
| `tests/test_appearance.py` | Module, risk, filter, validation, decoding and desktop integration tests. |

## Tests

```powershell
python -X utf8 -m unittest tests.test_appearance -v
```
