"""Opt-in inference for frozen research artifacts. Results never authorize verification."""
from time import perf_counter

import cv2
import numpy as np
from PIL import Image

from .model_registry import MODELS, records
from radverify.biometry import get_biometry_extractor


def _torch_model(path, spec):
    import torch
    from torchvision.models import efficientnet_v2_s

    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["classes"] != spec["classes"] or state["size"] != spec["input_resolution"]:
        raise ValueError("Checkpoint input or label contract mismatch")
    model = efficientnet_v2_s(weights=None, num_classes=len(spec["classes"]))
    model.load_state_dict(state["weights"], strict=True)
    return model.eval()


def _keras_model(path, spec):
    import tensorflow as tf
    return tf.keras.models.load_model(path, compile=False, safe_mode=True)


def classify(image, device="auto", heatmap=False):
    if image is None:
        return {"status":"rejected","reason":"uniform_or_invalid_image"}
    try:
        image_array = np.asarray(image)
    except Exception:
        return {"status":"rejected","reason":"uniform_or_invalid_image"}
    if image_array.ndim not in (2, 3) or image_array.size == 0:
        return {"status":"rejected","reason":"uniform_or_invalid_image"}
    if image_array.ndim == 3 and image_array.shape[2] not in (1, 3, 4):
        return {"status":"rejected","reason":"uniform_or_invalid_image"}
    try:
        finite = np.isfinite(image_array).all()
    except TypeError:
        finite = False
    if not finite or np.ptp(image_array) == 0:
        return {"status":"rejected","reason":"uniform_or_invalid_image"}

    import torch
    from torchvision.transforms.functional import affine

    spec = records()["phase3"]
    cuda_available = torch.cuda.is_available()
    wanted = "cuda" if cuda_available and device != "cpu" else "cpu"
    fallback_reason = "cuda_unavailable" if device == "cuda" and not cuda_available else None
    with MODELS.lock:
        start = perf_counter()
        model = MODELS.get("phase3", _torch_model)
        checkpoint_ms = (perf_counter()-start)*1000
        size = spec["input_resolution"]
        frame = Image.fromarray(image_array).convert("L").resize((size,size),Image.Resampling.BILINEAR)
        pixels = torch.from_numpy(np.array(frame)).float()[None,None].expand(1,3,-1,-1)/255
        views = torch.cat([pixels, affine(pixels,0,[-3,0],1,[0,0]),
                           affine(pixels,0,[3,0],1,[0,0])])
        mean = torch.tensor([.485,.456,.406])[None,:,None,None]
        sd = torch.tensor([.229,.224,.225])[None,:,None,None]
        batch = (views-mean)/sd
        def infer(target):
            model.to(target)
            if target=="cuda":
                torch.cuda.reset_peak_memory_stats()
            with torch.inference_mode(), torch.autocast(target,enabled=target=="cuda",dtype=torch.float16):
                logits = model(batch.to(target)).float().cpu()
            probability = (logits.softmax(1).mean(0).clamp_min(1e-10).log()/spec["temperature"]).softmax(0)
            index = int(probability.argmax())
            attention = None
            if heatmap:
                activation = model.features(batch[:1].to(target))
                scores = model.classifier(model.avgpool(activation).flatten(1))
                derivative, = torch.autograd.grad(scores[0,index], activation)
                attention = (activation * derivative.mean((2,3),keepdim=True)).sum(1).relu()[0].detach().cpu().numpy()
            return probability, index, attention
        retry_cpu = False
        try:
            prob, index, attention = infer(wanted)
        except torch.cuda.OutOfMemoryError:
            if wanted != "cuda":
                raise
            wanted = "cpu"
            retry_cpu = True
            fallback_reason = "cuda_out_of_memory"
        if retry_cpu:
            model.to("cpu")
            torch.cuda.empty_cache()
            prob, index, attention = infer(wanted)
        result={"status":"research_only","label":spec["classes"][index],"confidence":float(prob[index]),
                "probabilities":dict(zip(spec["classes"],prob.tolist())),
                "model_sha256":spec["sha256"],"device":wanted,
                "requested_device":device,
                "checkpoint_access_ms":round(checkpoint_ms,2),
                "latency_ms":round((perf_counter()-start)*1000,2),
                "peak_cuda_allocated_mib":torch.cuda.max_memory_allocated()/2**20 if wanted=="cuda" else None}
        if fallback_reason:
            result["device_fallback_reason"] = fallback_reason
        if attention is not None and attention.max()>0:
            attention=cv2.resize(attention/attention.max(),(image.shape[1],image.shape[0]))
            result["grad_cam"]=cv2.applyColorMap(np.uint8(attention*255),cv2.COLORMAP_VIRIDIS)[:,:,::-1]
        return result


def head_circumference(image, spacing, *, plane_reviewed=False):
    if spacing is None:
        return {"status":"unverifiable","reason":"missing_calibration"}
    if not plane_reviewed:
        return {"status":"unverifiable","reason":"researcher_plane_review_required"}
    gray=Image.fromarray(image).convert("L")
    spec=records()
    estimates=[]
    geometry=[]
    checkpoint_ms = 0.0
    with MODELS.lock:
        start=perf_counter()
        for key in ("hc-primary","hc-secondary"):
            access_started = perf_counter()
            model=MODELS.get(key,_keras_model)
            checkpoint_ms += (perf_counter()-access_started)*1000
            size=spec[key]["input_resolution"]
            frame=np.asarray(gray.resize((size,size),Image.Resampling.BILINEAR),dtype=np.float32)/255
            score=model(frame[None,...,None],training=False).numpy()[0,...,0]
            mask=(cv2.resize(score,gray.size,interpolation=cv2.INTER_LINEAR)>=spec[key]["mask_threshold"]).astype(np.uint8)
            n,ids,stats,_=cv2.connectedComponentsWithStats(mask)
            if n<2:
                return {"status":"unverifiable","reason":"empty_segmentation"}
            mask=ids==(1+int(stats[1:,cv2.CC_STAT_AREA].argmax()))
            estimate=get_biometry_extractor().measure(image,spacing,masks={"head":mask})["HC"]["value"]
            if estimate is None:
                return {"status":"unverifiable","reason":"invalid_or_truncated_contour"}
            estimates.append(estimate)
            geometry.append(mask)
    mask=geometry[0]
    contours,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    contour=contours[0]
    contour_points=contour.reshape(-1,2)
    # Fit on the same dense contour as the measurement, then map the physical ellipse back to pixels.
    dense,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    spacing_xy=np.asarray(spacing,dtype=np.float32)
    center,axes,angle=cv2.fitEllipse(dense[0].reshape(-1,2).astype(np.float32)*spacing_xy)
    arc=np.linspace(0,2*np.pi,121)
    radians=np.deg2rad(angle)
    rotation=np.array([[np.cos(radians),-np.sin(radians)],[np.sin(radians),np.cos(radians)]])
    ellipse_points=(np.column_stack((axes[0]*np.cos(arc),axes[1]*np.sin(arc)))/2@rotation.T+center)/spacing_xy
    overlay=np.asarray(gray.convert("RGB")).copy()
    overlay[mask]=(overlay[mask]*.55+np.array([30,220,135])*.45).astype(np.uint8)
    cv2.drawContours(overlay,[contour],0,(255,255,255),1)
    cv2.polylines(overlay,[ellipse_points.round().astype(np.int32)],True,(255,183,50),2)
    delta=abs(estimates[0]-estimates[1])
    accepted=delta<=spec["hc-primary"]["disagreement_mm"]
    half=spec["hc-primary"]["interval_scale"]*(1+delta)
    return {"status":"research_estimate" if accepted else "unverifiable",
            "reason":"disagreement_within_research_gate" if accepted else "model_disagreement",
            "estimate_mm":estimates[0] if accepted else None,
            "interval_mm":[max(0.,estimates[0]-half),estimates[0]+half] if accepted else None,
            "model_disagreement_mm":delta,"spacing_mm_xy":list(spacing),
            "contour_xy":contour_points.tolist(),"ellipse_xy":ellipse_points.round(3).tolist(),
            "mask":mask.astype(np.uint8)*255,"overlay":overlay,
            "latency_ms":round((perf_counter()-start)*1000,2),
            "checkpoint_access_ms":round(checkpoint_ms,2),
            "model_sha256":[spec[key]["sha256"] for key in ("hc-primary","hc-secondary")]}
