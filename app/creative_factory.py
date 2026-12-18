"""Bounded private creative rendering. Outputs actual PNGs and H.264 motion video.
Deterministic compositor, not a neural video model. External image adapter is
separately gated. No customer data is transmitted, no publishing or charges.
"""
import io,json,math,os,re,subprocess,tempfile,zipfile,hashlib,threading
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import imageio_ffmpeg
from . import content_studio
SIZES={"square":(720,720),"portrait":(720,900),"landscape":(960,540),"vertical":(540,960)}
BRAND=Path(__file__).parent/"static"/"vayrai-official-brand.webp"
LIMIT=8_000_000
LOCK=threading.BoundedSemaphore(1)
def enabled():return os.getenv("CREATIVE_FACTORY_ENABLED","true")=="true"
def clean(s,n):
    if not isinstance(s,str) or not 1<=len(s.strip())<=n or any(ord(x)<32 for x in s):raise ValueError("Invalid creative text")
    return s.strip()
def font(n):return ImageFont.load_default(size=n)
def lines(d,text,width,size,limit):
    while size>=16:
        f=font(size);out=[];row=""
        for word in text.split():
            candidate=(row+" "+word).strip()
            if d.textlength(candidate,font=f)<=width:row=candidate
            else:
                if row:out.append(row)
                row=word
        if row:out.append(row)
        if len(out)<=limit and all(d.textlength(x,font=f)<=width for x in out):return out,f
        size-=2
    raise ValueError("Creative text exceeds safe layout")
def scene(size,brand,headline,sub,style=0,official=False,background=None):
    w,h=size
    im=Image.new("RGB",size,"#08182c")
    d=ImageDraw.Draw(im)
    for y in range(0,h,8):
        t=y/h;d.rectangle((0,y,w,y+7),fill=(7+int(t*12),22+int(t*17),39+int(t*23)))
    if background is not None:
        bg=ImageOps.fit(background.convert("RGB"),size)
        im=Image.blend(im,bg,0.26);d=ImageDraw.Draw(im)
    pad=max(24,w//14)
    for i in range(3):
        rad=int(w*(0.24+i*0.095));cx=w-int(w*.16);cy=int(h*.23)
        d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),outline=(18+i*8,75+i*12,95+i*11),width=2)
    d.rounded_rectangle((pad,pad,w-pad,h-pad),radius=24,outline="#277786",width=2)
    if official and BRAND.is_file():
        with Image.open(BRAND) as a:
            logo=ImageOps.contain(a.convert("RGB"),(int(w*.38),int(h*.22)))
            im.paste(logo,(pad+15,pad+12))
    else:
        txt,f=lines(d,brand,w-2*pad-30,max(24,w//23),2)
        d.multiline_text((pad+15,pad+18),"\n".join(txt),font=f,fill="#45ebde",spacing=4)
    d.rounded_rectangle((pad+12,int(h*.34),w-pad-12,int(h*.79)),radius=18,fill="#08182c")
    txt,f=lines(d,headline,w-2*pad-56,min(max(34,w//15),max(24,h//14)),3)
    y=int(h*.37);d.multiline_text((pad+28,y),"\n".join(txt),font=f,fill="#f4fbff",spacing=5)
    y+=len(txt)*(f.size+7)+18
    txt,f=lines(d,sub,w-2*pad-56,min(max(20,w//27),max(18,h//25)),3)
    if y+len(txt)*(f.size+5)>int(h*.79):raise ValueError("Creative copy exceeds layout")
    d.multiline_text((pad+28,y),"\n".join(txt),font=f,fill="#bddce4",spacing=5)
    d.rounded_rectangle((pad+25,int(h*.84),w-pad-25,int(h*.86)),radius=4,fill="#1bd9cc")
    d.text((pad+25,int(h*.89)),"REVIEW DRAFT" if not official else "AI-powered business growth",font=font(max(17,w//37)),fill="#70e7e0")
    return im
def plan(brand,topic,audience,official=False):
    brand=clean(brand,90);topic=clean(topic,130);audience=clean(audience,125)
    return {"brand":brand,"topic":topic,"audience":audience,"scenes":[(topic,"A practical starting point."),("Make a clear plan","Choose one measurable goal. Check the facts."),("Take the next step","Review the result before expanding.")],"official":official}
def png(im):
    b=io.BytesIO();im.save(b,format="PNG",optimize=True);return b.getvalue()
def motion(p,work,background=None):
    w,h=SIZES["vertical"]
    for i,(title,sub) in enumerate(p["scenes"]):
        scene((w,h),p["brand"],title,sub,i,p["official"],background).save(work/f"shot{i}.png")
    # Three individually animated shots, subtle zoom, hard cuts, no unlicensed audio.
    args=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin"]
    for i in range(3):args+=["-i",f"shot{i}.png"]
    filters=[]
    for i in range(3):
        filters.append(f"[{i}:v]scale={w*2}:{h*2},zoompan=z='min(zoom+0.001,1.05)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=48:s={w}x{h}:fps=24,setsar=1[v{i}]")
    filters.append("[v0][v1][v2]concat=n=3:v=1:a=0[out]")
    args+=["-filter_complex_threads","1","-filter_complex",";".join(filters),"-map","[out]","-t","6","-c:v","libx264","-threads","1","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-movflags","+faststart","-y","motion.mp4"]
    subprocess.run(args,cwd=work,check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    data=(work/"motion.mp4").read_bytes()
    if not 1024<len(data)<LIMIT or b"ftyp" not in data[:64]:raise ValueError("Invalid video output")
    return data
def render(p,background=None,background_source=None):
    if not LOCK.acquire(blocking=False):raise ValueError("Creative renderer busy")
    try:
        with tempfile.TemporaryDirectory() as td:
            work=Path(td);assets={}
            if p.get("official") and "story" in p:
                from . import brand_studio
                return brand_studio.pack(p["story"],work,background,background_source,LIMIT)
            for name,size in SIZES.items():
                assets[name+".png"]=png(scene(size,p["brand"],*p["scenes"][0],official=p["official"],background=background))
            assets["vertical-motion.mp4"]=motion(p,work,background)
            # Reviewable captions and accessible descriptions accompany every new pack.
            cues=["WEBVTT",""]
            for i,(title,sub) in enumerate(p["scenes"]):
                cues.extend([f"00:00:{i*2:02d}.000 --> 00:00:{(i+1)*2:02d}.000",title.replace("-->","—")+" — "+sub.replace("-->","—"),""])
            assets["motion-captions.vtt"]="\n".join(cues).encode("utf-8")
            assets["review-brief.json"]=json.dumps({"audience":p["audience"],"topic":p["topic"],"scenes":[{"start_seconds":i*2,"end_seconds":(i+1)*2,"headline":a,"supporting_text":b} for i,(a,b) in enumerate(p["scenes"])],"image_alt_text":p["brand"]+" — "+p["topic"],"audio":"none","review_required":True,"publish":False},ensure_ascii=False,indent=2).encode("utf-8")
            manifest={"production":"local motion compositor","image_background":background_source or "local graphics","video":"three animated scenes; not neural video synthesis","duration_seconds":6,"formats":SIZES,"review_required":True,"external_publication":False,"assets":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in assets.items()}}
            assets["manifest.json"]=json.dumps(manifest,indent=2).encode()
            out=io.BytesIO()
            with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
                for k,v in assets.items():z.writestr(k,v)
            if out.tell()>LIMIT:raise ValueError("Creative archive too large")
            return out.getvalue(),manifest
    finally:LOCK.release()
def private_plan(c,t,post):
    if not re.fullmatch(r"[a-f0-9]{32}",post):raise ValueError("Unknown draft")
    r=c.execute("SELECT topic,audience FROM studio_posts WHERE tenant_id=? AND id=? AND state IN ('draft','approved','calendar_planned')",(t["id"],post)).fetchone()
    if not r:raise ValueError("Unknown private draft")
    return plan(t["business"],r["topic"],r["audience"])
def brand_plan(day=None):
    from . import editorial, nextgen
    s = editorial.story(day or nextgen.day())
    return {**plan("VAYRAI",s["question"],"Small business owners",True), "story":s}

async def daily(db,day):
    """One private public-brand production pack per day; safe local fallback."""
    import asyncio
    from . import brand_media,neural_media,autonomy,commercial_growth
    from datetime import date
    if not enabled() or date.fromisoformat(day).isoformat()!=day: return None
    dest=brand_media.root()/day
    dest.mkdir(parents=True,exist_ok=True)
    target=dest/"creative-pack.zip"
    if target.is_file():return None
    with db() as c:
        if autonomy.emergency_stopped(c) or not commercial_growth.reserve_once(c,"creative:brand-pack:"+day):return None
    bg=None;source=None
    if neural_media.ready():
        try:bg=await neural_media.generate(db);source=neural_media.MODEL
        except (ValueError,OSError,RuntimeError,TimeoutError, __import__("httpx").HTTPError):
            print("VAYRAI_CREATIVE neural_background_unavailable",flush=True)
    data,manifest=await asyncio.to_thread(render,brand_plan(day),bg,source)
    with db() as c:
        if autonomy.emergency_stopped(c):return None
    with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
        tmp=Path(f.name);f.write(data)
    try:os.replace(tmp,target)
    finally:tmp.unlink(missing_ok=True)
    for p in sorted(brand_media.root().glob("????-??-??/creative-pack.zip"),reverse=True)[7:]:p.unlink(missing_ok=True)
    return manifest

async def verify_neural_upgrade(db):
    """Once per UTC day, verify neural media if today's local pack predates activation.
    Retain original pack and use the same durable neural request allowance.
    """
    import asyncio
    from datetime import datetime,timezone
    from . import brand_media,neural_media,autonomy,commercial_growth
    await asyncio.sleep(15)
    if not enabled() or not neural_media.ready():return
    day=datetime.now(timezone.utc).date().isoformat()
    dest=brand_media.root()/day
    original=dest/"creative-pack.zip"
    target=dest/"neural-creative-pack.zip"
    if not original.is_file() or target.is_file():return
    try:
        with zipfile.ZipFile(original) as z:
            with z.open("manifest.json") as f:
                info=json.loads(f.read(32768))
        if info.get("image_background")!="local graphics":return
        with db() as c:
            if autonomy.emergency_stopped(c) or not commercial_growth.reserve_once(c,"creative:upgrade:"+day):return
        bg=await neural_media.generate(db)
        data,manifest=await asyncio.to_thread(render,brand_plan(day),bg,neural_media.MODEL)
        with db() as c:
            if autonomy.emergency_stopped(c):return
        with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
            tmp=Path(f.name);f.write(data)
        try:os.replace(tmp,target)
        finally:tmp.unlink(missing_ok=True)
        for p in sorted(brand_media.root().glob("????-??-??/neural-creative-pack.zip"),reverse=True)[7:]:p.unlink(missing_ok=True)
        print("VAYRAI_NEURAL_MEDIA "+json.dumps({"status":"validated","background_dimensions":bg.size,"manifest":manifest},sort_keys=True),flush=True)
    except Exception as exc:
        print("VAYRAI_NEURAL_MEDIA status=not_verified reason="+type(exc).__name__,flush=True)
