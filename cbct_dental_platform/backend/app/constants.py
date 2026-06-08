"""DentalSegmentator nnU-Net label indices (dataset.json)."""
from enum import IntEnum


class DentalSegmentatorLabels(IntEnum):
    BACKGROUND = 0
    UPPER_SKULL = 1
    MANDIBLE = 2
    UPPER_TEETH = 3
    LOWER_TEETH = 4
    MANDIBULAR_CANAL = 5


LABEL_NAMES: dict[int, str] = {
    0: "background",
    1: "upper_skull",
    2: "mandible",
    3: "upper_teeth",
    4: "lower_teeth",
    5: "mandibular_canal",
}

JAW_MAXILLA_MASK_LABELS = (DentalSegmentatorLabels.UPPER_SKULL,)
JAW_MANDIBLE_MASK_LABELS = (DentalSegmentatorLabels.MANDIBLE,)
