# E04 controlled appearance reliability experiment

All 12 configurations render the same `known` QR matrix (`SHA-256 3136bdc7dd000511edb434a0416f90a084fb8723a396561310e43c742ecd3eb4`). Each PNG was decoded with `zxing-cpp` and compared with the submitted text. Risk levels are heuristic visual guidance, not a prediction of scanner failure.

| Case | Contrast | Risk | Decoder result | Configuration |
|---|---:|---|---|---|
| [standard](reliability/standard.png) | 21.0:1 | LOW | passed (`known`) | #000000 on #FFFFFF, square, qz 4, 10 px |
| [high_contrast](reliability/high_contrast.png) | 21.0:1 | LOW | passed (`known`) | #000000 on #FFFFFF, square, qz 6, 12 px |
| [colorblind_safe](reliability/colorblind_safe.png) | 15.4:1 | LOW | passed (`known`) | #0B2545 on #FFFFFF, square, qz 4, 10 px |
| [low_glare](reliability/low_glare.png) | 11.4:1 | LOW | passed (`known`) | #243746 on #F4F7FB, square, qz 4, 10 px |
| [print_safe](reliability/print_safe.png) | 18.9:1 | LOW | passed (`known`) | #111111 on #FFFFFF, square, qz 6, 12 px |
| [rounded_modules](reliability/rounded_modules.png) | 21.0:1 | MEDIUM | failed (`-`) | #000000 on #FFFFFF, rounded, qz 4, 10 px |
| [circle_modules](reliability/circle_modules.png) | 21.0:1 | MEDIUM | failed (`-`) | #000000 on #FFFFFF, circle, qz 4, 10 px |
| [low_contrast](reliability/low_contrast.png) | 5.7:1 | MEDIUM | passed (`known`) | #666666 on #FFFFFF, square, qz 4, 10 px |
| [inverted_colours](reliability/inverted_colours.png) | 21.0:1 | HIGH | passed (`known`) | #FFFFFF on #000000, square, qz 4, 10 px |
| [filter_grayscale](reliability/filter_grayscale.png) | 21.0:1 | LOW | passed (`known`) | #000000 on #FFFFFF, square, qz 4, 10 px, filter grayscale |
| [filter_sharpen](reliability/filter_sharpen.png) | 21.0:1 | MEDIUM | passed (`known`) | #000000 on #FFFFFF, square, qz 4, 10 px, filter sharpen |
| [filter_invert](reliability/filter_invert.png) | 21.0:1 | HIGH | passed (`known`) | #000000 on #FFFFFF, square, qz 4, 10 px, filter invert |

Decoder passed 10 of 12 configurations. Risk distribution: LOW 6, MEDIUM 4, HIGH 2.

A modern decoder can still read several MEDIUM and HIGH risk appearances. This confirms that the risk levels are conservative guidance for older devices, poor eyesight and weaker scanners. One decoder passing does not prove that every phone or printer will succeed, so a real phone scan is still recommended before sharing a custom style.

Machine-readable results: [reliability_results.json](reliability_results.json).

The group also tested the exports with WeChat on an iPhone 17 Pro Max. All 12 styled exports decoded to `known` on
the phone, including `rounded_modules` and `circle_modules`, which `zxing-cpp`
rejected. The Christmas-tree styled export also decoded to `known` on the phone.
