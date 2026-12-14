"""Register client renderers here. Each returns output paths and validated text."""

from . import clash, shadowrocket
from .config import load_shared

RENDERERS = {"clash": clash.outputs, "shadowrocket": shadowrocket.outputs}


def render_all():
    shared = load_shared()
    outputs = {}
    for client, render in RENDERERS.items():
        for path, content in render(shared).items():
            if path in outputs:
                raise ValueError(f"{client}: duplicate output {path}")
            outputs[path] = content
    return outputs
