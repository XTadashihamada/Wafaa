#!/usr/bin/env python3
"""Al-Wafa motion-graphics reel template: 1080x1920, ~24s, Arabic text, logo, navy/red.
Usage: make-reel.py out.mp4 'question' 'info line1|line2' 'cta' [music.m4a]
Scenes: question (0-8s, visible from first 2s), info (8-16s), CTA (16-24s).
Audio: calm background music, never silent. Default rotates calm-music-1/2/3.m4a
(original synthesized tracks, see make-calm-music.py) by output name; pass a
5th argument to force a track. Umrah reels use make-umrah-reel*.py instead,
which carries Abdelrhman's chosen Umrah music."""
import subprocess, sys, math, hashlib, os
from PIL import Image, ImageDraw, ImageFont

W,H,FPS,DUR=1080,1920,24,24
NAVY=(10,31,68); RED=(200,30,45); WHITE=(255,255,255); GOLD=(245,197,66)
FONT="/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
LOGO="/home/hatch/workspace/alwafa-marketing/logo.jpg"
logo=Image.open(LOGO).convert("RGB"); logo.thumbnail((340,340))

def wrap(draw,text,font,maxw):
    words=text.split(); lines=[]; cur=""
    for w in words:
        t=(cur+" "+w).strip()
        if draw.textlength(t,font=font)<=maxw or not cur: cur=t
        else: lines.append(cur); cur=w
    if cur: lines.append(cur)
    return lines

def clean(text):
    # NotoKufiArabic lacks « » : - / ! . ( ) glyphs (render as tofu boxes); strip/replace them
    for a,b in [('«',''),('»',''),(':','،'),('-',' '),('/',' '),('!',''),('(',' '),(')',' ')]:
        text=text.replace(a,b)
    return ' '.join(text.split())

def draw_center(draw,lines,font,y,color,alpha=255,spacing=1.35,rtl=True):
    lh=int(font.size*spacing)
    for ln in lines:
        draw.text((W//2,y),ln,font=font,fill=color+(alpha,),anchor="ma",direction="rtl" if rtl else "ltr",language="ar" if rtl else None)
        y+=lh
    return y

def frame(t,q,info,cta):
    img=Image.new("RGB",(W,H),NAVY); d=ImageDraw.Draw(img,"RGBA")
    # moving diagonal bands
    off=int((t*40)%400)-400
    for i in range(-2,8):
        x=i*300+off
        d.polygon([(x,H),(x+140,H),(x+700,0),(x+560,0)],fill=(16,48,102,255))
    d.rectangle([0,H-260,W,H],fill=RED)
    d.ellipse([-220,-220,320,320],fill=(200,30,45,90))
    # logo card
    card=Image.new("RGBA",(380,380),(255,255,255,255))
    card.paste(logo,((380-logo.width)//2,(380-logo.height)//2))
    img.paste(card,(W//2-190,70))
    d=ImageDraw.Draw(img,"RGBA")
    f_small=ImageFont.truetype(FONT,52); f_big=ImageFont.truetype(FONT,92); f_med=ImageFont.truetype(FONT,68)
    draw_center(d,["وكالة الوفاء للسفر والسياحة"],f_small,500,GOLD)
    scene=int(t//8); local=t-scene*8
    alpha=int(255*min(1,local/0.6)) if local<7.4 else int(255*max(0,(8-local)/0.6))
    slide=int(60*(1-min(1,local/0.6)))
    if scene==0:
        lines=wrap(d,q,f_big,920)
        draw_center(d,lines,f_big,760+slide,WHITE,alpha)
    elif scene==1:
        y=720+slide
        for part in info.split("|"):
            lines=wrap(d,part.strip(),f_med,920)
            y=draw_center(d,lines,f_med,y,WHITE,alpha)+50
    else:
        lines=wrap(d,cta,f_big,920)
        draw_center(d,lines,f_big,760+slide,WHITE,alpha)
    draw_center(d,["0550234928"],f_med,H-190,WHITE,rtl=False)
    # progress bar
    d.rectangle([0,H-18,int(W*t/DUR),H],fill=GOLD)
    return img

def main():
    out=sys.argv[1]; q,cta=clean(sys.argv[2]),clean(sys.argv[4]); info="|".join(clean(p) for p in sys.argv[3].split("|"))
    here=os.path.dirname(os.path.abspath(__file__))
    if len(sys.argv)>5:
        music=sys.argv[5]
    else:
        n=int(hashlib.md5(os.path.basename(out).encode()).hexdigest(),16)%3+1
        music=os.path.join(here,f"calm-music-{n}.m4a")
    p=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),
        "-i","-","-stream_loop","-1","-i",music,
        "-filter_complex","[1:a]volume=0.85,afade=t=in:st=0:d=0.8,afade=t=out:st=21.8:d=2.2[a]",
        "-map","0:v","-map","[a]",
        "-t",str(DUR),"-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","23",
        "-c:a","aac","-b:a","160k","-shortest",out],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for i in range(FPS*DUR):
        p.stdin.write(frame(i/FPS,q,info,cta).tobytes())
    p.stdin.close(); p.wait()
    print(out,p.returncode)
if __name__=="__main__": main()
