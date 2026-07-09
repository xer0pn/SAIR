# sample_images/

Put solar panel photos here to test Ramla quickly.

The app works with **any** clear photo of a solar panel that you upload
through the dashboard — you do **not** need a special dataset to run the demo.
Drop a few `.jpg` / `.png` files in this folder for convenience.

## Included demo images (synthetic)

Three simple **synthetic** panels are bundled so you can try Ramla instantly:

| File | Expected result |
|---|---|
| `clean_panel_demo.png` | 🟢 Clean |
| `dusty_panel_demo.png` | 🟠 Dusty → triggers the cleaning simulation |
| `cracked_panel_demo.png` | 🔴 Cracked/Damaged → maintenance warning |

> These are **rendered, not real photos**. They exist only so the demo runs
> out-of-the-box. For meaningful results, use real panel photos or a public
> dataset (links below).

Suggested test images to try:
- A **clean** panel (dark blue, crisp cell grid) → expect "Clean".
- A **dusty** panel (washed-out, brownish/gray film) → expect "Dusty".
- A **cracked/damaged** panel (visible fracture lines) → expect "Cracked/Damaged".

> Note: the current detector is a **prototype heuristic** (see the main
> README). It estimates dust/cracks from image statistics, so results are
> indicative, not lab-accurate. Accuracy improves a lot once a trained model
> is plugged in.

## Where to get real datasets

You can download public solar-panel image datasets to build a proper test set
or to train a model later. Good starting points:

- **Roboflow Universe** — search "solar panel dust detection" and
  "solar panel defect/crack detection".
  https://universe.roboflow.com/
- **Kaggle** — search:
  - "Solar Panel Dust Detection"
  - "Solar Panel Images (Clean / Dusty)"
  - "PV / Solar Panel Defect Detection"
  - "Electroluminescence solar cell defects"
  https://www.kaggle.com/datasets

> Many of these require a free login or an API key to download. Ramla is
> intentionally built **not** to auto-download anything that needs
> authentication — just download manually and copy the images here.
