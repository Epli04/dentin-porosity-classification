# Dentin porosity classification across microscopy resolutions

How does acquisition resolution affect classification of dentin microstructures? This repository contains code and evaluation records for **Deep learning-based classification of dentin porosity in multi-resolution confocal fluorescence microscopy images: Impact of image resolution on classification performance** by Muhammed Epli and Erdem Yavuz.

The task is to classify matched patches as **tubules**, **branches**, or **both**. The images come from six regions of interest (ROIs) in one tooth. Overlapping patches from a given ROI stay in the same partition.

## Experiments

- **Original split.** ROIs 1–4 were used for training, ROI 5 for validation and ROI 6 for testing. A baseline CNN was trained at high resolution (HR). ResNet50 and EfficientNet-B0 were each trained at HR, ×2, ×4 and ×8. Both pretrained models reached their highest ROI 6 macro-F1 at ×2.
- **Six-fold comparison.** Each ROI served once as the test region. Two architectures, two acquisition levels and six splits yielded 24 runs. Each run was evaluated at two checkpoints selected by validation macro-F1 and validation accuracy.

### Test macro-F1 with validation macro-F1 selection

| Model | Mean HR | Mean ×2 | Mean change (×2 − HR) | Folds favoring ×2 |
|---|---:|---:|---:|---:|
| ResNet50 | 0.6399 | 0.6483 | +0.0085 | 5/6 |
| EfficientNet-B0 | 0.6394 | 0.6321 | −0.0073 | 2/6 |

Each test ROI carries equal weight. The direction of the change depends on the model and checkpoint criterion. Pixel size and line averaging both changed between HR and ×2. These results cannot isolate their individual effects or establish generalization across teeth.

[Fold assignments and counts](reproducibility/records/fold_counts.json) · [Paired scores](reproducibility/paired_roi_verified.csv) · [Summary and bootstrap intervals](reproducibility/paired_roi_summary_verified.csv) · [Majority baselines](reproducibility/roi_support_and_majority_baselines.csv)

## Verify the results without training

Use Python 3.10 or later. The verification script uses only the standard library. Preserve the original CSV line endings so the checksums match.

```bash
git clone https://github.com/Epli04/dentin-porosity-classification.git
cd dentin-porosity-classification
python reproducibility/analyze_roi_cv.py
```

The script checks 48 prediction files against their SHA-256 hashes, matches patch IDs, verifies confusion matrices and regenerates the three CSV reports linked above. The 48 files represent two checkpoint choices per run.

## Run the experiments

1. Obtain the multi-resolution human dentin dataset described by [Anderson et al., Data in Brief (2026)](https://doi.org/10.1016/j.dib.2026.112666). Place `MultiRes_ConfocFluo_HumanDentin.zip` in the root of your Google Drive.
2. Open [six_fold.ipynb](reproducibility/six_fold.ipynb) in Google Colab with a GPU runtime. Check the input and output paths, mount Drive and run the cells in order. Use a fresh output directory for an independent run. Training requires PyTorch, torchvision, NumPy, pandas, scikit-learn, tifffile and Pillow.
3. To evaluate a new run, point the `source` directory in a separate copy of the verification script to the exported run directory. Keep the original reports for comparison.

The [original notebooks](notebooks/) document the exploratory workflow, model training and Grad-CAM examples. Some notebook comments are in Turkish. The [ROI 6 retraining notebook](reproducibility/roi6_retraining.ipynb) runs new baseline and ResNet50 experiments. The original checkpoints for those models were unavailable. Legacy plots and notebooks describe the original split. Use the linked CSV files for the six-fold results.

## Data and license

The [MIT license](LICENSE) covers the project code. The source microscopy data remain subject to their original terms. Raw images and trained weights are not included in this release.
