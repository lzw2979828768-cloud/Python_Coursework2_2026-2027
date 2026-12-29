# E03: Step-by-step teaching guide

Owner: `ZhangYuehan`

Status: implemented and integrated into the desktop application.

## Purpose

The **Step Guide** page explains how a QR code is built from the real
`QRResult.trace_steps` recorded by `QRService`. The teaching view has no
second generator behind it. It only reads the trace from the last submission,
without regenerating the code or changing `QRResult.matrix`.

## Files

| File | Responsibility |
|---|---|
| `qr_app/extensions/step_explainer.py` | Turns `TraceStep` objects into English views with phases, titles, short explanations and readable payload text. |
| `qr_app/presentation/steps_panel.py` | Qt panel with the step list, First/Previous/Next/Last controls, payload view, matrix preview and **Save step PNG**. |
| `qr_app/presentation/main_window.py` | Adds the page when `show_step_guide=True` and connects it to the generation panel's update signal. |
| `qr_app/presentation/icons.py` | Adds the `steps` navigation icon. |
| `tests/test_step_explainer.py` | Module and desktop integration tests. |

## How to use

1. Generate a QR code on **Generate QR**.
2. Open **Step Guide**. Before the first submission, `No captured steps yet. Generate a QR code first.` appears in the left list, and `No step selected` sits above two dashed boxes labelled `Step explanation and matrix preview appear here` and `Step data appears here`.
3. Step through with **First**, **Previous**, **Next** and **Last**, click a row in the list, use the arrow and Home/End keys, click the blue progress bar to jump to a step, or click the phase banner to return to the first step of that phase. The progress bar sits immediately above **Save step PNG**.
4. Each slide shows the phase, a title, a short explanation, the real payload at that point (input bytes, bit stream, codewords or penalty scores) and, when the step has one, the matrix snapshot. The title, explanation and matrix form one continuous block under the phase banner: steps with a matrix show it directly after the explanation, and steps without one end after the explanation. `Step data`, the progress bar and **Save step PNG** keep fixed positions throughout.
5. **Save step PNG** exports the current step. Eight steps with a matrix export the grid with a four-module quiet zone. The other 17 export a titled information card with the phase, explanation and payload. That way every step can be saved without inventing matrix data.

When generation fails part-way, the guide shows only the steps that actually
ran. An unsupported character leaves one ISO-8859-1 input step. An
over-capacity input leaves the input step and the capacity failure point.
`build_step_views()` simply iterates whatever `result.trace_steps` contains,
so nothing is filled in by hand.

## Teaching phases

1. Input and plan
2. Byte-mode encoding
3. Reed-Solomon error correction
4. Matrix and function patterns
5. Mask and format information

A V1/L baseline run gives 25 steps. Extended runs add the eight-mask scoring
and selection steps. The explanations live in `STEP_NOTES` in
`step_explainer.py`, next to the `step_id` values they describe, so each note
can be checked against the real payload on the same slide.

## Limitations

- The teaching sentences are written for this guide. The payloads shown under them are the unmodified values from `QRService`.
- A saved step PNG is one slide, not the whole trace report.
- Step Guide is a desktop page and adds no CLI arguments.

## Tests

```powershell
python -X utf8 -m unittest tests.test_step_explainer -v
```
