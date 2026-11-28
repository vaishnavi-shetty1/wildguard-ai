# Detection evaluation scripts

These scripts produced every number in `docs/detection-eval/README.md`. Run them from this folder
with a Python env that has `ultralytics`, `opencv-python` and `matplotlib`. They download
Open Images V7 data, roughly 4 GB in total.

| Step | Command | What it does |
|---|---|---|
| 1 | download `oidv7-class-descriptions-boxable.csv`, `validation-annotations-bbox.csv` and `test-annotations-bbox.csv` into `oi/` as `classes.csv`, `val-bbox.csv`, `test-bbox.csv` | Open Images box labels |
| 2 | `python build_sets.py oi data` | Fixed-seed eval set: 236 target images and 611 images without any target (`data/eval`). |
| 3 | `python phone_sim.py data/eval` | Renders every eval image as shown on a phone screen and filmed (`data/eval/phone`). |
| 4 | `python predict.py models/best_current.pt preds/current.json data/eval data/eval/phone` | Raw model predictions (conf >= 0.1). |
| 5 | `python metrics.py preds/current.json` | Recall and false-alarm rate per threshold. |
| 6 | `python aux_preds.py . models/coco_yolov8n.pt` | COCO second-opinion predictions and zoom re-check scores. |
| 7 | `python fusion.py . 0.15` | Grid search of post-processing rules on one half of the images, reported on the other half. |
| 8 | `python tiger_sweep.py .` and `python floor_sweep.py .` | Threshold trade-offs for tiger and for the candidate level. |
| 9 | `python score.py preds/current.json preds/current_scores.json`, then `graphs.py`, `graph_rules.py`, `graph_jetson.py` | Graphs in `docs/detection-eval/graphs`. |

`models/best_current.pt` is `backend/app/ai/models/best.pt`. `models/coco_yolov8n.pt` is `backend/app/ai/models/yolov8n.pt`.

## Retraining (prepared, NOT run)

- `build_train.py oi data/train_yolo` needs the large `oidv6-train-annotations-bbox.csv` (2.2 GB) in `oi/train-bbox.csv`.
  It downloads about 12.7k images and labels elephant, tiger, leopard, person and other animals.
  It skips every image that is in the eval set.
- `phone_sim_train.py data/train_yolo data/train_phone 11 0.3` creates phone-screen versions for training.
- `prep_ft.py` and `train_ft.py` fine-tune `best.pt` on both sets. These were never run, so treat them as a starting point.
  After training, re-run steps 4-9 against the new model and only adopt it if it beats the current one on the same eval set.
