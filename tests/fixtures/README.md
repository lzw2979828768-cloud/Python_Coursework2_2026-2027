# Test reference data

`byte_mode_vectors.json` contains three fully hand-derived V1/L data-codeword
vectors: `known`, a string with zero and high-bit bytes, and the Latin-1 string
`¡ñ`. Expected values come from independent derivation of the mode, character
count, data, terminator and padding fields, not from the functions under test.
Each entry records the input bytes, expected codewords, derivation notes and
the tutorial reference. Separate Reed-Solomon and unmasked-matrix references
are listed below.

Dummy matrices in general orchestration tests are not valid QR symbols and
must not be used as encoding-correctness or phone-scan evidence.

`rs_reference_vectors.json` stores V1/V2 single-block specifications, a public
V1/M worked example and an independent Reed-Solomon reference for `known`, all
checked against the Thonky tutorial. The public example uses Alphanumeric
data and serves only as a mode-independent Reed-Solomon layer reference. The
reference ECC for `known` comes from lookup-table-free finite-field long
division in `tests/rs_reference.py`, without using `reedsolo` to generate
expected values. The generic multi-block interleaving uses small artificial
samples; these are not real V1/V2 multi-block symbols.

`matrix_reference_vectors.json` was produced from `qrcode` 8.2 without calling
`qr_app`. Removing Mask 0 from the reference data region, clearing the 30
format-information positions and keeping the fixed dark module yields the
unmasked layout. Each marker bit was extracted independently to locate the
208 / 359 data positions with linear index `row * matrix_size + col`. It
contains complete unmasked V1/V2 `known` matrices, function regions and
reserved regions. Structural probes include V2 remainder positions and do not
claim that non-zero remainder bits form a valid QR code. Normal tests read the
static JSON only and do not import `qrcode`.

`format_mask0_reference_vectors.json` contains 32 format strings taken from
the Thonky tutorial and cross-checked with `qrcode` 8.2, plus independently
extracted coordinates for both format copies and eight forced Byte/Mask 0
final matrices for `known`. Generation does not call `qr_app`. Normal tests
read static JSON and do not depend on the reference generators or OpenCV.
