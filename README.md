# ptc-reconcile-check

Offline checker for synthetic Form 8962 Premium Tax Credit worksheets (2025-2026) and Table 2 verification.

[![Checks](https://github.com/bde-labs/ptc-reconcile-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/ptc-reconcile-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/ptc-reconcile-check ptc-reconcile-check path/to/household.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/ptc-reconcile-check
ptc-reconcile-check --self-check

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/ptc-reconcile-check.git && cd ptc-reconcile-check
python3 -B -m ptc_reconcile_check samples/clean-2026.json
```

The bundled synthetic 2026 sample exits 0:

```
samples/clean-2026.json: out-of-scope info: line 11 annual shortcut, Part IV and Part V are not checked
samples/clean-2026.json: computed line4=15650 line5=191 line7=0.0617 line8a=1851 line8b=154 line24=5352 line25=4800 line26=552 line27=blank line28=blank line29=blank
```

## Overview

This offline teaching and regression aid checks made-up 2025 and 2026 households. It recomputes Form 8962 lines 4, 5, 7, 8a, 8b, monthly columns (c) through (e), and lines 24 through 29. It compares stated values and independently rebuilds Table 2 against the committed copies. The annual shortcut, Part IV and Part V are not checked. Eligibility rules below 100% are not checked.

The 2026 values come from a DRAFT IRS instruction and the final may differ. This is not tax advice; the IRS forms and instructions control. Do not use real taxpayer information.

```sh
python3 -B -m ptc_reconcile_check samples/clean-2026.json
python3 -B -m ptc_reconcile_check --json samples/clean-2026.json
python3 -B -m ptc_reconcile_check --self-check
bash check
```

Each input is a JSON household as shown in the samples. All twelve months are required. Optional stated values can be omitted; null represents a blank. Exit status is 0 for no errors, 1 for findings with errors, and 2 for invalid input or usage.

Findings include line and month mismatches, `line5-rounded-up`, `below-100-percent`, `over-400-percent`, `repayment-cap-used-after-2025`, and `out-of-scope`. The last four identify limitations or special rules; repayment-cap use is an error, below 100% is a warning, and the others are informational.

Sources:

- [IRS Rev. Proc. 2025-25, section 3.01](https://www.irs.gov/pub/irs-drop/rp-25-25.pdf)
- [Instructions for Form 8962 (2025)](https://www.irs.gov/pub/irs-pdf/i8962.pdf), Tables 1-1 to 1-3, 2 and 5 and lines 24-29.
- [Instructions for Form 8962 (2026) DRAFT](https://www.irs.gov/pub/irs-dft/i8962--dft.pdf), What's New, Tables 1-1 to 1-3 and 2, and Line 6.
- [Form 8962 (2026) DRAFT](https://www.irs.gov/pub/irs-dft/f8962--dft.pdf), lines 28-29.

## Contributing

Bug reports, edge cases, and pull requests are welcome via [GitHub Issues](https://github.com/bde-labs/ptc-reconcile-check/issues) and [Discussions](https://github.com/bde-labs/ptc-reconcile-check/discussions). Run `bash check` before submitting changes.
