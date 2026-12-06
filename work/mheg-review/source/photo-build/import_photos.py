"""Deterministic crops of user-owned originals. Build-time Pillow only; no image generation."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
from PIL import Image, ImageOps

def main():
    parser=argparse.ArgumentParser();parser.add_argument('archive');args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];out=root/'web/backgrounds'
    recipes=json.loads(Path(__file__).with_name('crops.json').read_text());records=[]
    with zipfile.ZipFile(args.archive) as archive:
        for recipe in recipes:
            number=recipe['number'];target=out/f'{number}.jpg'
            if target.exists():raise SystemExit(f'Refusing to overwrite {target}')
            image=ImageOps.exif_transpose(Image.open(io.BytesIO(archive.read(recipe['source'])))).convert('RGB')
            w,h=image.size;cw=min(w,round(h*16/9));ch=min(h,round(w*9/16));cx,cy=recipe['center']
            left=max(0,min(w-cw,round(cx*w-cw/2)));top=max(0,min(h-ch,round(cy*h-ch/2)));box=(left,top,left+cw,top+ch)
            image=image.crop(box).resize((1920,1080),Image.Resampling.LANCZOS)
            image.save(target,quality=88,optimize=True,progressive=True)
            records.append({**recipe,'crop':box,'size':[1920,1080],'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
            if (number-7)%24==0:print('Exported through',number,flush=True)
    (out/'photo-import.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    print('New photographs:',len(records),flush=True)
if __name__=='__main__':main()
