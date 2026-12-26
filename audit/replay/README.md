# Independent CPU check of the saved measurements

Run `python3.11 -B audit/replay/verify.py` from a clean checkout. The script uses only the Python standard library. It checks the seven files in [the source map](../../reproduce/SOURCE_MAP.json), computes the estimates from their tables, compares them with the published references and checks the resulting summary against [receipt.json](receipt.json). The source revision is `de2192a57149150f4fea6811db2c3e8781563e2c`. This supplement sits outside the frozen release manifest.

Each signs array counts ratios below, equal to and above one, in that order. Units are 12 paired blocks per A5000 contrast, 24 root means per RTX contrast, 16 root totals per M1 contrast, and individual roots within each historical contrast. A ratio above one indicates a higher numerator. Interaction signs describe ratios of ratios. The 474 historical root estimates span 27 contrasts and can reuse roots.

A5000 and RTX use 10,000 draws each with the published blocking, seeds or saved indices and linear 2.5% and 97.5% quantiles. M1 retains all four sessions per root, checks the multiset of root ratios and the ratio of totals, and leaves its published intervals untouched. The roles table keeps excluded records visible. Estimates in the receipt are rounded to 12 decimal places after comparison with the source references.

The check uses only the public data already in [reproduce](../../reproduce/README.md). It cannot validate private source recordings or recreate a model run.
