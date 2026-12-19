"""Deterministic image validation, quality assessment, EXIF extraction, perceptual hashing, and modular classification."""

import hashlib
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Optional, Protocol, Tuple

from PIL import ExifTags, Image, ImageFilter, ImageStat, UnidentifiedImageError

ALLOWED_MIME_BY_SIGNATURE: Dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "application/pdf": "pdf",
}

IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MIN_IMAGE_DIM = 32
MAX_IMAGE_DIM = 12000


def _q2(val: float) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sanitize_original_filename(filename: Optional[str]) -> str:
    """Strip any directory traversal components from client-supplied filename."""
    raw = (filename or "upload.bin").replace("\\", "/")
    base = Path(raw).name.strip()
    cleaned = "".join(ch for ch in base if ch.isalnum() or ch in ("-", "_", ".", " "))
    return cleaned[:200] if cleaned else "upload.bin"


def detect_mime_from_magic_bytes(content: bytes) -> Optional[str]:
    """Validate true file format from magic bytes rather than trusting client MIME headers."""
    if len(content) < 12:
        return None
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def compute_dhash(img: Image.Image) -> str:
    """Compute a 64-bit difference hash (16-char hex) for visual similarity comparison."""
    resized = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    getter = getattr(resized, "get_flattened_data", resized.getdata)
    pixels = list(getter())
    bits = 0
    for row in range(8):
        offset = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
    return f"{bits:016x}"


def perceptual_similarity_pct(hash_a: str, hash_b: str) -> Tuple[int, float]:
    """Return (hamming_distance, similarity_pct) between two 64-bit dHashes."""
    xor = int(hash_a, 16) ^ int(hash_b, 16)
    dist = xor.bit_count()
    sim = round((1.0 - (dist / 64.0)) * 100.0, 2)
    return dist, sim


def _dms_to_decimal(dms: Any, ref: Optional[str]) -> Optional[Decimal]:
    try:
        degrees = float(dms[0])
        minutes = float(dms[1])
        seconds = float(dms[2])
        decimal_val = degrees + (minutes / 60.0) + (seconds / 3600.0)
        if ref in ("S", "W"):
            decimal_val = -decimal_val
        if -180.0 <= decimal_val <= 180.0:
            return Decimal(str(decimal_val)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    except Exception:
        return None
    return None


def extract_exif_metadata(img: Image.Image) -> Tuple[Dict[str, Any], Optional[datetime], Optional[Decimal], Optional[Decimal]]:
    """Extract unverified EXIF metadata safely without treating it as verified truth."""
    meta: Dict[str, Any] = {
        "has_exif": False,
        "camera_make": None,
        "camera_model": None,
        "orientation": None,
        "raw_capture_timestamp": None,
        "has_gps": False,
        "gps_latitude": None,
        "gps_longitude": None,
        "trust_notice": (
            "Unverified EXIF metadata extracted from uploaded file; metadata may be absent, "
            "modified, or inaccurate."
        ),
    }
    capture_dt: Optional[datetime] = None
    gps_lat: Optional[Decimal] = None
    gps_lng: Optional[Decimal] = None

    try:
        exif = img.getexif()
    except Exception:
        return meta, None, None, None

    if not exif:
        return meta, None, None, None

    meta["has_exif"] = True
    tag_map = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}

    if "Make" in tag_map:
        meta["camera_make"] = str(tag_map["Make"]).strip()[:100]
    if "Model" in tag_map:
        meta["camera_model"] = str(tag_map["Model"]).strip()[:100]
    if "Orientation" in tag_map:
        meta["orientation"] = int(tag_map["Orientation"])

    raw_dt = tag_map.get("DateTimeOriginal") or tag_map.get("DateTime")
    if raw_dt:
        meta["raw_capture_timestamp"] = str(raw_dt).strip()
        try:
            parsed = datetime.strptime(str(raw_dt).strip(), "%Y:%m:%d %H:%M:%S")
            capture_dt = parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            capture_dt = None

    try:
        gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
    except Exception:
        gps_ifd = {}

    if gps_ifd:
        gps_tags = {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()}
        lat = _dms_to_decimal(gps_tags.get("GPSLatitude"), gps_tags.get("GPSLatitudeRef"))
        lng = _dms_to_decimal(gps_tags.get("GPSLongitude"), gps_tags.get("GPSLongitudeRef"))
        if lat is not None and lng is not None and Decimal("-90") <= lat <= Decimal("90"):
            gps_lat, gps_lng = lat, lng
            meta["has_gps"] = True
            meta["gps_latitude"] = str(lat)
            meta["gps_longitude"] = str(lng)

    return meta, capture_dt, gps_lat, gps_lng


@dataclass(frozen=True)
class ClassificationResult:
    predicted_category: str
    confidence: Decimal
    model_info: str
    explanation: str


class VisionClassifierProvider(Protocol):
    def classify(self, img: Image.Image, quality_level: str) -> ClassificationResult: ...


class DeterministicBaselineClassifier:
    """Modular deterministic baseline classifier that never fabricates confident labels.

    Designed as a drop-in provider interface so trained CV models can be attached
    without changing orchestration or API contracts.
    """

    MODEL_NAME = "UrbaSight-Deterministic-Baseline-v1 (no external CV model attached)"

    def classify(self, img: Image.Image, quality_level: str) -> ClassificationResult:
        if quality_level == "UNUSABLE":
            return ClassificationResult(
                predicted_category="UNKNOWN",
                confidence=Decimal("0.0000"),
                model_info=self.MODEL_NAME,
                explanation=(
                    "Image quality is classified as UNUSABLE; automated infrastructure "
                    "classification cannot be performed reliably."
                ),
            )

        return ClassificationResult(
            predicted_category="INSUFFICIENT_CONFIDENCE",
            confidence=Decimal("0.2500"),
            model_info=self.MODEL_NAME,
            explanation=(
                "No external trained computer-vision model is configured. Deterministic image "
                "quality, EXIF metadata, and visual similarity checks completed, while semantic "
                "infrastructure categorization is intentionally marked INSUFFICIENT_CONFIDENCE "
                "for human auditor review."
            ),
        )


@dataclass(frozen=True)
class ImageAnalysisOutput:
    width: int
    height: int
    quality_level: str
    quality_score: Decimal
    quality_explanation: str
    blur_score: Decimal
    brightness_mean: Decimal
    contrast_std: Decimal
    perceptual_hash: str
    exif_metadata: Dict[str, Any]
    capture_timestamp: Optional[datetime]
    capture_latitude: Optional[Decimal]
    capture_longitude: Optional[Decimal]
    classification: ClassificationResult


def validate_and_inspect_image_bytes(content: bytes) -> Tuple[int, int]:
    """Verify image integrity and dimensions safely using Pillow."""
    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
        with Image.open(io.BytesIO(content)) as img2:
            width, height = img2.size
            img2.load()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Uploaded file is corrupted or not a valid readable image.") from exc

    if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
        raise ValueError(
            f"Image resolution ({width}x{height}) is below minimum allowed {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}."
        )
    if width > MAX_IMAGE_DIM or height > MAX_IMAGE_DIM:
        raise ValueError(
            f"Image resolution ({width}x{height}) exceeds maximum allowed {MAX_IMAGE_DIM}x{MAX_IMAGE_DIM}."
        )
    return width, height


def analyze_image_bytes(
    content: bytes,
    classifier: Optional[VisionClassifierProvider] = None,
) -> ImageAnalysisOutput:
    """Run deterministic quality, EXIF, perceptual hash, and modular classification on image bytes."""
    active_classifier = classifier or DeterministicBaselineClassifier()

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.load()
            width, height = img.size
            exif_meta, capture_dt, gps_lat, gps_lng = extract_exif_metadata(img)
            dhash = compute_dhash(img)

            gray = img.convert("L")
            stat = ImageStat.Stat(gray)
            brightness = float(stat.mean[0])
            contrast = float(stat.stddev[0])

            # Edge-energy sharpness metric using Pillow FIND_EDGES
            edges = gray.filter(ImageFilter.FIND_EDGES)
            edge_stat = ImageStat.Stat(edges)
            blur_score = float(edge_stat.mean[0])

            # Quality classification rules
            issues = []
            score = 100.0

            if width < 200 or height < 200:
                score -= 35.0
                issues.append(f"low resolution ({width}x{height})")
            elif width < 640 or height < 480:
                score -= 12.0
                issues.append(f"moderate resolution ({width}x{height})")

            if brightness < 25.0:
                score -= 35.0
                issues.append(f"very dark exposure (brightness={brightness:.1f})")
            elif brightness > 235.0:
                score -= 35.0
                issues.append(f"severely overexposed (brightness={brightness:.1f})")
            elif brightness < 45.0 or brightness > 215.0:
                score -= 12.0
                issues.append(f"suboptimal brightness ({brightness:.1f})")

            if contrast < 10.0:
                score -= 40.0
                issues.append(f"near-uniform/flat frame (contrast={contrast:.1f})")
            elif contrast < 22.0:
                score -= 15.0
                issues.append(f"low contrast ({contrast:.1f})")

            if blur_score < 4.0:
                score -= 35.0
                issues.append(f"very low edge sharpness / heavy blur (edge={blur_score:.1f})")
            elif blur_score < 10.0:
                score -= 15.0
                issues.append(f"soft focus / mild blur (edge={blur_score:.1f})")

            clamped_score = max(0.0, min(100.0, score))
            if clamped_score >= 80.0:
                quality_level = "GOOD"
            elif clamped_score >= 55.0:
                quality_level = "ACCEPTABLE"
            elif clamped_score >= 30.0:
                quality_level = "LOW_QUALITY"
            else:
                quality_level = "UNUSABLE"

            if issues:
                quality_explanation = (
                    f"Image classified as {quality_level} (score {clamped_score:.0f}/100, "
                    f"{width}x{height}px). Noted factors: {', '.join(issues)}."
                )
            else:
                quality_explanation = (
                    f"Image classified as {quality_level} (score {clamped_score:.0f}/100, "
                    f"{width}x{height}px) with clear edge sharpness ({blur_score:.1f}), "
                    f"balanced brightness ({brightness:.1f}), and healthy contrast ({contrast:.1f})."
                )

            classification = active_classifier.classify(img, quality_level)

            return ImageAnalysisOutput(
                width=width,
                height=height,
                quality_level=quality_level,
                quality_score=_q2(clamped_score),
                quality_explanation=quality_explanation,
                blur_score=_q2(blur_score),
                brightness_mean=_q2(brightness),
                contrast_std=_q2(contrast),
                perceptual_hash=dhash,
                exif_metadata=exif_meta,
                capture_timestamp=capture_dt,
                capture_latitude=gps_lat,
                capture_longitude=gps_lng,
                classification=classification,
            )
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Unable to decode image for analysis; file may be corrupted.") from exc
