"""Render Grad-CAM for a frozen Phase 2 torchvision classifier."""
import argparse
from pathlib import Path

from PIL import Image


def render_torch(checkpoint, image_path, output):
    import torch
    from torchvision import transforms
    from torchvision.transforms.functional import to_pil_image
    from train_phase2 import model_for

    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model = model_for(state["model"], len(state["classes"]), pretrained=False)
    model.load_state_dict(state["weights"])
    model.eval()
    with Image.open(image_path) as source:
        original = source.convert("RGB")
    size = state.get("size", 224)
    prepare = transforms.Compose([
        transforms.Grayscale(num_output_channels=3), transforms.Resize((size, size)),
        transforms.ToTensor(), transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ])
    activation = None
    def capture(_, inputs, outputs):
        nonlocal activation
        activation = outputs

    with torch.enable_grad():
        hook = model.features.register_forward_hook(capture)
        try:
            logits = model(prepare(original).unsqueeze(0))
            label = int(logits.argmax(1).item())
            gradient, = torch.autograd.grad(logits[0, label], activation)
        finally:
            hook.remove()
        importance = gradient.mean(dim=(2, 3), keepdim=True)
        heat = (importance * activation).sum(dim=1).clamp_min(0)
        scale = heat.max()
        if not scale.isfinite() or scale <= 0:
            raise ValueError("No positive finite saliency for this image")
        alpha = to_pil_image((0.55 * heat.detach()[0] / scale).clamp(0, 1))
    alpha = alpha.resize(original.size, Image.Resampling.BILINEAR)
    tint = Image.new("RGB", original.size, (250, 80, 30))
    Image.composite(tint, original, alpha).save(output)
    return state["classes"][label]


def render_keras(checkpoint, image_path, output):
    import numpy as np
    import tensorflow as tf

    model = tf.keras.models.load_model(checkpoint, compile=False)
    layers = model.layers
    backbone_index = next(i for i, layer in enumerate(layers) if isinstance(layer, tf.keras.Model))
    backbone = layers[backbone_index]
    with Image.open(image_path) as source:
        original = source.convert("RGB")
    height, width = model.input_shape[1:3]
    fitted = tf.image.resize_with_pad(np.asarray(original), height, width)
    if backbone_index != 1:
        raise ValueError("Grad-CAM requires a directly nested Phase 2 backbone")
    features = backbone(fitted[None, ...], training=False)
    with tf.GradientTape() as tape:
        tape.watch(features)
        logits = features
        for layer in layers[backbone_index + 1:]:
            logits = layer(logits)
        label = int(tf.argmax(logits[0]))
        relevance = logits[0, label]
    gradients = tape.gradient(relevance, features)
    importance = tf.reduce_mean(gradients, axis=(1, 2), keepdims=True)
    heatmap = tf.nn.relu(tf.reduce_sum(importance * tf.cast(features, importance.dtype), axis=-1))[0]
    maximum = float(tf.reduce_max(heatmap))
    if not np.isfinite(maximum) or maximum <= 0:
        raise ValueError("No positive finite saliency for this image")
    resized = tf.image.resize(heatmap[..., None], (height, width))[..., 0].numpy()
    scale = min(width / original.width, height / original.height)
    valid_h, valid_w = int(original.height * scale), int(original.width * scale)
    top, left = (height - valid_h) // 2, (width - valid_w) // 2
    alpha = Image.fromarray(np.uint8(140 * resized[top:top + valid_h, left:left + valid_w] / maximum))
    alpha = alpha.resize(original.size, Image.Resampling.BILINEAR)
    tint = Image.new("RGB", original.size, (250, 80, 30))
    Image.composite(tint, original, alpha).save(output)
    return label


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("checkpoint", "image", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    render = render_keras if args.checkpoint.suffix == ".keras" else render_torch
    print(render(args.checkpoint, args.image, args.output))
