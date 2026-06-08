"""Invoke nnU-Net v2 predict_entry_point with argv forwarding (Windows-safe)."""
import sys

from nnunetv2.inference.predict_from_raw_data import predict_entry_point


def main() -> None:
    sys.argv = ["nnUNetv2_predict", *sys.argv[1:]]
    predict_entry_point()


if __name__ == "__main__":
    main()
