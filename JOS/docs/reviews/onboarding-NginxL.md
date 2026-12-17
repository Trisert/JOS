# Onboarding review: AOCS telemetry contract

- Date: 2026-12-05
- Issue: #120
- Scope: static review only; no C or header files changed
- Files reviewed:
  - `JOS/App/aocs/aocs.h`
  - `JOS/App/aocs/aocs_status.h`
  - `JOS/test/test/test_aocs_contract.c`
  - `JOS/docs/api/aocs.md` for the recorded contract

## Verdict: Comment

The declared constants and the state-to-mode projection are internally consistent with the documented values. The main limitation is that the tests pin the macros, not an actual telemetry frame codec or the behavior that consumes the rate thresholds. No immediate defect in the current declarations was found from the available repository evidence.

## Findings

### 🟡 Position and length checks do not cover byte-level serialization

- `JOS/test/test/test_aocs_contract.c:39-43` checks `AOCS_TLM_MODE_POS` and `AOCS_TLM_MODE_LEN`; `:154-170` checks the rate position, width, axis count, and contiguity.
- `JOS/App/aocs/aocs.h:63-64` and `:108-111` declare those values, while `JOS/docs/api/aocs.md:82-88` records the SPF operational-database positions.
- These assertions fail if a declared position or length changes, but they do not exercise a writer, reader, frame buffer, base offset, or bounds check. A regression in the code that maps telemetry parameter 20 or 21 into an actual frame could therefore pass this suite.
- This is a coverage boundary rather than evidence that a serializer is wrong: `JOS/docs/api/aocs.md:143-144` says that nothing else about the interface is defined in code yet. When the uplink codec is added, it will need byte-level tests at the documented offsets, including the final byte boundary.

### 🟡 Signed rate representation and byte order are not pinned by test vectors

- `JOS/docs/api/aocs.md:85-88` defines `T_ANGULAR_RATE` as signed integers with three two-byte axes.
- `JOS/test/test/test_aocs_contract.c:151-162` checks only total width and the axis/byte product. It has no positive or negative raw-rate vector, no decoding assertion for `-1`, `-32768`, or another representative two's-complement value, and no endianness vector.
- `AOCS_TLM_RATE_BYTES_AXIS == 2U` does not distinguish signed from unsigned data or establish wire byte order. Those details remain unverified until a decoder/encoder exists and the wire order is sourced from the interface documentation; endianness should not be invented from this header.

### 🟡 Threshold constants are pinned, but their different behavior is not

- `JOS/test/test/test_aocs_contract.c:172-182` asserts the four numeric values.
- `JOS/docs/api/aocs.md:133-141` assigns different semantics: X/Y tumbling at 10 deg/s, Z tumbling at 20 deg/s, critical events at 10 deg/s on any axis, and handover below 5 deg/s on all axes.
- A consumer that swaps X/Y and Z thresholds, uses the critical threshold for handover, checks only one axis, or uses the wrong comparison could still leave all four constant assertions green. Behavioral tests should accompany each consumer when implemented, including just-below, exactly-at, and just-above boundary values and per-axis cases.

### 🟢 Literal contract values are intentionally self-checking

- `JOS/test/test/test_aocs_contract.c:17-18` explains why expected values are restated as literals instead of comparing macros with themselves.
- The mode/rate checks at `:39-52` and `:154-182` therefore do detect accidental edits to the declared numbers. The contiguity assertion at `:164-170` additionally checks that the one-byte mode entry immediately precedes the six-byte rate entry.

### 🟢 The lossy state projection has useful normal and invalid-input coverage

- `JOS/App/aocs/aocs.h:82-103` separates the four-state subsystem status from the two-value telemetry projection and makes the inverse explicitly lossy.
- `JOS/test/test/test_aocs_contract.c:87-149` covers OFF, DET, POINTING, FAULT, invalid state bytes, and invalid mode bytes. In particular, it verifies that OFF, FAULT, and unknown states cannot be projected to the Nadir-Pointing code.

## Verification limits

This was a documentation-only static review. No firmware build, Ceedling test run, hardware test, or SharePoint source-document comparison was performed. Document citations above refer to the copies and quotations in `JOS/docs/api/aocs.md`; the original SPF workbook and operational database were not available in this checkout.
