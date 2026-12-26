# Task 1 · Individual reflection · QR version and error correction level selection

## Code summary

| Item | Details |
| --- | --- |
| Student ID | [Enter eight digits] |
| Branch | `lzw` |
| Module | [`qr_app/extensions/version_selector.py`](../qr_app/extensions/version_selector.py) |
| Functions | `select_version()`, `get_candidate_plans()` |
| Merge into main | [c7e09c6](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/commit/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e) |

## Design and integration
The CLI and GUI share `QRService`. In extended mode, my selector filters eight plans by user settings and checks V1 then V2 at each level from L to H. The service validates the first fitting plan.

## Usage example
```python
from qr_app.extensions.version_selector import select_version
plan = select_version(18, "auto", "auto", "extended")
```

V1/L holds 17 bytes. An 18-byte input selects V2/L, which holds 32 bytes.

## Idiomatic Python
```python
capacity = max(p.capacity_bytes for p in candidates)
```

I used a generator expression to find the largest permitted capacity without building a list or tracking a maximum manually.

## Personal reflection

### Development experience

With the version set to Auto and error correction locked at H, 14 ASCII characters produced V2/H. Adding one character raised `CAPACITY_EXCEEDED`. I remembered that version 2 could hold 32 bytes, so I first checked whether I had written `<` instead of `<=`.

I kept the same 15 characters and changed only the correction level to Auto. The smaller V1/L worked. I rechecked the table. The 32-byte limit belonged to V2/L. Calling `get_candidate_plans("auto", "H")` returned capacities of 7 and 14 bytes. Since 14 had worked, the comparison was correct. The extra byte exceeded the limit for H.

### What I learned

A readable QR code could still violate a locked setting. I learned to test the selected level and the reported capacity alongside the image.

### What I learned

I had judged success by whether I got a QR image. A readable code could still fail the user if my selector silently lowered the correction level. I learned to check which settings the program preserved and what limit it reported on failure.

### What I would change

I would test each limit and its two neighbours, then show users the trade-off before they switch modes. Here, shortening the input preserves H. Keeping all 15 bytes on Auto gives L.

## Demonstration and tests

![At 14 bytes, V2/H is full.](task1/14-H.png)

**Figure 1.** At 14 bytes, V2/H is full.

![One extra byte clears the preview and disables saving. H stays locked.](task1/15-H.png)

**Figure 2.** One extra byte clears the preview and disables saving. H stays locked.

![Changing only ECC to Auto fits the same 15 bytes into V1/L.](task1/15-auto.png)

**Figure 3.** Changing only ECC to Auto fits the same 15 bytes into V1/L.

### Tests

All 21 local tests passed (`test_version*.py`).

- [CLI and GUI produce the same matrix](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L96)
- [Changed settings block export of stale results](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L126)
- [Overflow clears the old image and preserves manual choices](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L172)
