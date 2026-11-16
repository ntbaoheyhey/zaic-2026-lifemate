"""Bind full OCI configuration bytes to the unchanged raw-scan summary."""
import hashlib
import json
import re
from pathlib import Path


def bound_config(path, raw):
    payload = Path(path).read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    assert digest == raw['image_config']['sha256']
    assert raw['manifest']['Config'].endswith(digest)
    parsed = json.loads(payload)
    assert parsed['architecture'] == raw['image_config']['architecture'] == 'amd64'
    assert parsed['os'] == raw['image_config']['os'] == 'linux'
    assert parsed['rootfs']['type'] == 'layers'
    layers = parsed['rootfs']['diff_ids']
    assert len(layers) == raw['layer_count']
    assert all(re.fullmatch(r'sha256:[0-9a-f]{64}', pin) for pin in layers)
    assert isinstance(parsed['config'], dict)
    return parsed


def verify_loaded_config(image, config):
    assert image['Architecture'] == config['architecture']
    assert image['Os'] == config['os']
    assert image['RootFS']['Layers'] == config['rootfs']['diff_ids']
    assert image['Config'] == config['config']
