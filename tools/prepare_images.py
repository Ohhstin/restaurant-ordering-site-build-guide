"""Shrinks rendered plates into images/ and images/thumbs/.
usage: python tools/prepare_images.py <folder with the rendered PNGs>
needs: pip install pillow imagequant"""
import os, sys
from pathlib import Path
from PIL import Image
import imagequant
ROOT=Path(__file__).resolve().parent.parent
src=sys.argv[1]
for d in 'burrata margherita tagliatelle risotto beet torta'.split():
    im=Image.open(f'{src}/{d}.png').convert('RGBA')
    q=imagequant.quantize_pil_image(im,dithering_level=1.0,max_colors=256,min_quality=0,max_quality=100)
    o=ROOT/'images'/f'{d}.png'; q.save(o,optimize=True)
    im.resize((144,144),Image.LANCZOS).save(ROOT/'images'/'thumbs'/f'{d}.png',optimize=True)
    print(d,im.size,os.path.getsize(o)//1024,'KB')
