"""Collect validation predictions and frozen OOD features one checkpoint at a time."""
import argparse
from pathlib import Path
import time

import numpy as np
import torch
from PIL import Image
from torchvision.datasets import ImageFolder
from torchvision.transforms import functional as TF

from train_phase2 import model_for


class Cases(ImageFolder):
    def __init__(self, root, size):
        self.size = size
        super().__init__(root)

    def __getitem__(self, index):
        path, label = self.samples[index]
        with Image.open(path) as original:
            gray = original.convert("L")
            rgb = gray.resize((self.size,self.size),Image.Resampling.BILINEAR).convert("RGB")
            x = TF.pil_to_tensor(rgb)
            array = np.asarray(gray.resize((128,128),Image.Resampling.BILINEAR),dtype=np.float32)/255
        differences = np.concatenate((np.diff(array,axis=0).ravel(),np.diff(array,axis=1).ravel()))
        quality = np.array([array.mean(),array.std(),(array<.05).mean(),(array>.95).mean(),
                            np.abs(differences).mean(),differences.std(), np.quantile(np.abs(differences),.95)],dtype=np.float32)
        return x, label, quality


@torch.inference_mode()
def collect(checkpoint, groups, destination, tta_groups):
    state = torch.load(checkpoint,map_location="cpu",weights_only=True)
    device = torch.device("cuda")
    model = model_for(state["model"], len(state["classes"]), False).to(device).eval()
    model.load_state_dict(state["weights"])
    vectors = None

    def capture(_, inputs, output):
        nonlocal vectors
        vectors = output.float().mean(dim=(2,3))

    hook = model.features.register_forward_hook(capture)
    size = state.get("size",224)
    for group,path in groups:
        cache = destination/f"{group}.npz"
        if cache.exists():
            continue
        data = Cases(path,size)
        batches = torch.utils.data.DataLoader(data,batch_size=12,num_workers=2,persistent_workers=True)
        logits, augmented, feats, labels, quality = [], [], [], [], []
        mean = torch.tensor([.485,.456,.406],device=device).reshape(1,3,1,1)
        std = torch.tensor([.229,.224,.225],device=device).reshape(1,3,1,1)
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        for x,y,q in batches:
            x = x.to(device,dtype=torch.float32)/255
            with torch.autocast("cuda",dtype=torch.float16):
                raw = model((x-mean)/std).float()
                feature = vectors.cpu().numpy()
                if group in tta_groups:
                    shifted_left = TF.affine(x,angle=0,translate=[-3,0],scale=1,shear=[0,0])
                    shifted_right = TF.affine(x,angle=0,translate=[3,0],scale=1,shear=[0,0])
                    views = [raw,*[model((view-mean)/std).float() for view in (shifted_left,shifted_right)]]
                    augmented.extend(torch.stack(views).transpose(0,1).cpu().numpy())
            logits.extend(raw.cpu().numpy())
            feats.extend(feature)
            quality.extend(q.numpy())
            labels.extend(y.numpy())
        elapsed = time.perf_counter()-start
        np.savez_compressed(cache,logits=logits,views=augmented,features=feats,quality=quality,
                            labels=labels,classes=data.classes,paths=[path for path,_ in data.samples],
                            latency_ms=elapsed*1000/len(labels),
                            peak_mib=torch.cuda.max_memory_allocated()/2**20)
        print(group,len(labels),round(elapsed,1),flush=True)
    hook.remove()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--group",action="append",required=True)
    parser.add_argument("--tta",action="append",default=[])
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    collect(args.checkpoint,[(key,Path(path)) for key,path in (item.split("=",1) for item in args.group)],
            args.output,args.tta)
