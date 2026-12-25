"""채널 프로필(800x800)·YouTube 배너(2560x1440)를 테마 A 팝 색으로 만든다. python tools/channel_art.py OUT_DIR"""
import sys
from PIL import Image, ImageDraw, ImageFont
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
F="video/public/fonts/BlackHanSans-Regular.ttf"; P="video/public/fonts/Pretendard-Bold.otf"
BG=(0xFF,0xF4,0xE2); GRID=(0xF2,0xE3,0xC8); INK=(0x22,0x18,0x0F); AC=(0xFF,0x5A,0x36); MK=(0x9B,0xF0,0xC9); W=(255,255,255)
def grid(d,w,h,step):
    for x in range(0,w,step): d.line([(x,0),(x,h)],fill=GRID,width=2)
    for y in range(0,h,step): d.line([(0,y),(w,y)],fill=GRID,width=2)
def center(d,cx,y,text,font,fill):
    b=d.textbbox((0,0),text,font=font); d.text((cx-(b[2]-b[0])/2-b[0],y-b[1]),text,font=font,fill=fill)
    return b[2]-b[0], b[3]-b[1]
# profile 800x800
im=Image.new("RGB",(800,800),BG); d=ImageDraw.Draw(im); grid(d,800,800,50)
d.ellipse([90,90,710,710],fill=AC)
f1=ImageFont.truetype(F,150); f2=ImageFont.truetype(F,120)
fa=ImageFont.truetype(F,150); aw=d.textbbox((0,0),"AI",font=fa)[2]; d.rectangle([400-aw/2-24,440,400+aw/2+24,500],fill=MK)
center(d,400,250,"오늘의",ImageFont.truetype(F,110),W)
center(d,400,385,"AI",f1,W)
center(d,400,545,"한 장",f2,W)
im.save(OUT + "/profile_800.png")
# banner 2560x1440, safe 1546x423 centered
B=Image.new("RGB",(2560,1440),BG); d=ImageDraw.Draw(B); grid(d,2560,1440,64)
cx,cy=1280,720
title=ImageFont.truetype(F,170); sub=ImageFont.truetype(P,64)
tw,th=d.textbbox((0,0),"오늘의 AI 한 장",font=title)[2:]
d.rectangle([cx-tw/2-10,cy-60,cx+tw/2+10,cy+10],fill=MK)
center(d,cx,cy-150,"오늘의 AI 한 장",title,INK)
sw=d.textbbox((0,0),"해외 AI 소식, 공식 출처로 확인해 한 장에",font=sub)[2]; d.rounded_rectangle([cx-sw/2-50,cy+75,cx+sw/2+50,cy+180],radius=52,fill=AC)
center(d,cx,cy+97,"해외 AI 소식, 공식 출처로 확인해 한 장에",sub,W)
B.save(OUT + "/youtube_banner_2560x1440.png")
