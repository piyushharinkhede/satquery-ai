# SatQuery AI — Models, datasets, and training record

**Project:** SatQuery AI — SIH26167  
**Scope of this record:** Models and algorithms configured and executed by this project, their published checkpoint provenance, and training performed in this repository.

## Training performed in this project

**No model was trained, fine-tuned, or evaluated on a labeled satellite-image dataset as part of this project.** There is no project-owned training split, validation split, test split, dataset download, or fine-tuned checkpoint. The application uses publicly published pretrained checkpoints for inference and traditional image processing for image comparison.

The project’s validation consisted of software/integration smoke tests: confirming that the configured models load and return outputs, exercising image upload and change-comparison API paths, and checking evidence handling and PDF generation. These checks are **not** a model-accuracy evaluation. No mAP, IoU, precision, recall, or satellite-domain accuracy result is claimed.

## Models and algorithms used

| Component | What the application runs | Pretraining/training provenance | Project training |
|---|---|---|---|
| Object detection | Ultralytics YOLOv8 nano detection checkpoint, loaded from `DETECTION_MODEL_PATH` (default `yolov8n.pt`). Returns class labels, confidence values, bounding boxes, and counts. | The default checkpoint is the standard COCO-pretrained YOLOv8 detection weight. COCO is a natural-image object dataset, not a satellite-image dataset. Its available labels do not include a dedicated building or road class. | None. The checkpoint is downloaded/loaded for inference; it is not fine-tuned here. |
| Semantic segmentation / land-cover estimates | Hugging Face Transformers `SegformerForSemanticSegmentation`, loaded from `SEGMENTATION_MODEL_ID` (default `nvidia/segformer-b0-finetuned-ade-512-512`). Produces a pixel mask, label distribution, and per-class mean model confidence. | The SegFormer B0 encoder was pretrained on ImageNet-1k, then the published checkpoint was fine-tuned on ADE20K at 512 × 512. ADE20K is a general-scene semantic segmentation dataset, not a satellite-specific dataset. The application maps some ADE20K label names into broader categories (such as vegetation, water, building, road, and barren); a mapped category is not a satellite-domain validation. | None. We use the published checkpoint without fine-tuning. |
| Pixel-level image change | OpenCV grayscale conversion, absolute pixel difference, and a fixed threshold (`30/255`), with a red overlay for marked pixels. | No learned model and no training dataset. This is a traditional computer-vision algorithm. | No training. |
| Optional land-cover change comparison | If selected, the same SegFormer checkpoint segments both images; SatQuery compares the mapped category pixel-area percentages and reports percentage-point differences. | Inherits SegFormer’s ImageNet-1k pretraining and ADE20K fine-tuning provenance above. It is not a ChangeFormer model and does not establish why a change occurred. | No training. |
| Natural-language question answering | Deterministic, rule-based response construction from saved detections, segmentation distributions, and comparison statistics. | No LLM, RemoteCLIP, vision-language model, or QA training dataset is used. | No training. Answers are limited to available computed evidence. |

PyTorch executes the SegFormer inference pipeline; it is the model runtime, not an additional trained model. Pillow, Rasterio, NumPy, and OpenCV handle image decoding, metadata, resizing, and traditional image processing.

## Dataset scale and downloaded weight size

Dataset sizes below refer to published dataset training splits, not datasets downloaded or used to train SatQuery AI. Image counts are approximate where dataset releases or splits differ. Dataset disk usage varies with image encoding, annotations, and the particular release.

| Pretrained checkpoint | Relevant training data scale | Checkpoint file size in this environment |
|---|---|---:|
| YOLOv8n (`yolov8n.pt`) | COCO 2017 training split: approximately **118,000 images** (118,287 images in the train split). | **6,549,796 bytes** (about **6.25 MiB**). |
| SegFormer B0 (`nvidia/segformer-b0-finetuned-ade-512-512`) | Encoder pretraining: ImageNet-1k, approximately **1.28 million training images**. Segmentation fine-tuning: ADE20K, approximately **20,210 training images** and **2,000 validation images**. | **15,036,944 bytes** (about **14.34 MiB** for the cached `model.safetensors` weights). |

These are model-weight file sizes measured in the current development environment. The full COCO, ImageNet-1k, and ADE20K image datasets are **not included** in the project or required to run inference with the downloaded checkpoints.

### Models mentioned in the original proposal but not used

This implementation does **not** use ChangeFormer, RemoteCLIP, ResNet50, EfficientNet, U-Net, or a separately trained satellite-domain YOLO/segmentation model. Do not list these as implemented models in a project presentation.

## Important interpretation limits

- The default YOLO checkpoint recognizes COCO classes. A detector returning no matching object does **not** prove that buildings, roads, or other unsupported objects are absent.
- SegFormer’s ADE20K classes and category-area estimates were not trained or validated for satellite viewpoints, sensors, geographic regions, or ground sample distances. A segmentation confidence value is the checkpoint’s output confidence, not measured satellite-domain accuracy.
- The optional semantic comparison is a difference between two model-derived category-area estimates. It can be affected by image alignment, resolution, illumination, season, sensor, and model errors.
- Pixel differencing is not semantic change detection. It reports pixels above a grayscale-difference threshold and cannot identify construction, vegetation loss, or a cause.
- Pretrained weight availability depends on the configured model identifier/path, installed dependencies, and (on first download) network access. The API reports failed/unavailable model outputs rather than substituting fabricated predictions.

## Recommended satellite-domain training and evaluation

If satellite-specific performance is required, select data that matches the target geography, sensor, resolution, and label policy; respect each dataset's access terms; split by geographic area to limit spatial leakage; fine-tune an appropriate detector/segmenter/change model; and report held-out per-class metrics. Candidate datasets include xView or DOTA for aerial object detection, SpaceNet for building/road mapping, LoveDA for land-cover segmentation, and LEVIR-CD for building change detection. These are **recommendations only**: this repository did not train on or evaluate against them.

## Published checkpoint references

- Ultralytics, [YOLOv8 documentation](https://docs.ultralytics.com/models/yolov8/) — pretrained YOLOv8 detection checkpoints and COCO task/classes.
- COCO Consortium, [COCO dataset](https://cocodataset.org/) — natural-image dataset and task information.
- Hugging Face, [nvidia/segformer-b0-finetuned-ade-512-512 model card](https://huggingface.co/nvidia/segformer-b0-finetuned-ade-512-512) — ADE20K fine-tuning, 512 × 512 resolution, and ImageNet-1k encoder pretraining description.
- Xie et al., [SegFormer: Simple and Efficient Design for Semantic Segmentation with Transformers](https://arxiv.org/abs/2105.15203).
