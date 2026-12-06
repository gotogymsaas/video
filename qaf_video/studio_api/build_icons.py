from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from ..core import ASSETS
def main():
    dest=Path(__file__).parent/"web"
    for name,size in (("icon-192.png",192),("icon-512.png",512),("maskable-512.png",512),("apple-180.png",180)):
        im=Image.new("RGB",(size,size),"#101012");d=ImageDraw.Draw(im)
        pad=round(size*.2);d.rounded_rectangle((pad,pad,size-pad,size-pad),radius=round(size*.12),fill="#0fbfb0")
        font=ImageFont.truetype(str(ASSETS/"fonts/DejaVuSans-Bold.ttf"),round(size*.42))
        d.text((size/2,size/2),"G",font=font,fill="#071b19",anchor="mm")
        im.save(dest/name)
if __name__=="__main__":main()
