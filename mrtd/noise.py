"""ATLAS-compatible display-grain seed, tile size, LCG and nominal refresh rate."""
import numpy as np
from PIL import Image

NOISE_RATE_HZ = 12
NOISE_WIDTH = 36
NOISE_HEIGHT = 32


def noise_offsets(seed, frame, strength_pct, size=384):
    state=(int(seed)+int(frame)*0x9E3779B9)&0xFFFFFFFF
    samples=[]
    for _ in range(NOISE_WIDTH*NOISE_HEIGHT):
        state=(1664525*state+1013904223)&0xFFFFFFFF
        samples.append(((state>>24)-128)/128*strength_pct/100)
    tile=np.asarray(samples,dtype=np.float32).reshape(NOISE_HEIGHT,NOISE_WIDTH)
    return np.asarray(Image.fromarray(tile).resize((size,size),Image.Resampling.NEAREST))
