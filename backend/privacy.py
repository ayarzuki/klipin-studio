"""Disable optional model-library usage reporting before any model session."""
import os

os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
os.environ["DO_NOT_TRACK"]="1"


def disable_onnx_telemetry():
    try:
        import onnxruntime as ort
        ort.disable_telemetry_events()
    except ImportError:
        pass
