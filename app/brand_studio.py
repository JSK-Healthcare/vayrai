"""Local VAYRAI brand compositor. No network, private client data or voice service."""
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import time
import zipfile
from functools import lru_cache

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import editorial

SIZES = {"square": (1080, 1080), "portrait": (1080, 1350),
         "landscape": (1920, 1080), "vertical": (1080, 1920)}
FPS = 24
BEAT = 5
LENGTH = BEAT * 4
BRAND = Path(__file__).parent / "static" / "vayrai-official-brand.webp"
WHITE, MINT, SOFT = "#f6fbff", "#4ff4e3", "#c1daeb"


@lru_cache(maxsize=80)
def font(size, heavy=False):
    for family in ("DejaVuSans", "LiberationSans", "OpenSans"):
        try:
            return ImageFont.truetype(family + ("-Bold.ttf" if heavy else ".ttf"), size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def lines(draw, value, width, height, size, bold=False):
    split_hook = value.endswith(".") and ". " in value
    for n in range(size, 25, -2):
        face = font(n, bold)
        result = []
        for word in (value[:-1].split(". ") if split_hook else value.split()):
            if split_hook:
                result.append(word+".")
                continue
            if not result or draw.textlength(result[-1] + " " + word, font=face) > width:
                result.append(word)
            else:
                result[-1] += " " + word
        if result and len(result) * n * 1.19 <= height and all(
                draw.textlength(row, font=face) <= width for row in result):
            return face, result
    raise ValueError("Unsafe typography")


def scenes(s):
    return [
        ("WORKED EXAMPLE", s["hook"], s["question"]),
        ("ONE CHANGE", s["question"], s["change"]),
        ("THE MEASURE", "Did it work?", s["metric"]),
        ("YOUR BUSINESS", "Find your next move.", "Take the free VAYRAI business assessment."),
    ]


def path(size, scene, angle):
    w, h = size
    wide = w > h
    rx = 478 if wide else 638
    ry = 248 if wide else 118
    cx = 1520 if wide else 550
    cy = 520 if wide else h * (.699 if h > 1600 else .765)
    x, y = rx * math.cos(angle), ry * math.sin(angle)
    theta = (-.52 if wide else -.19) + scene * .037
    return (round(cx + x * math.cos(theta) - y * math.sin(theta)),
            round(cy + x * math.sin(theta) + y * math.cos(theta)))


def plate(s, size, scene=0, background=None, still=False):
    w, h = size
    wide, tall = w > h, h > 1600
    small = Image.new("RGB", (w // 8, h // 8))
    px = small.load()
    for x in range(small.width):
        for y in range(small.height):
            u, v = x / small.width, y / small.height
            a = math.exp(-7*((u-1.0)**2+(v-.22)**2))
            b = math.exp(-13*((u-.2)**2+(v-.95)**2))
            px[x, y] = (4+int(6*b), 13+int(40*a+21*b), 32+int(47*a+45*b))
    im = small.resize(size, Image.Resampling.BICUBIC)
    if background is not None:
        im = Image.blend(im, ImageOps.fit(background.convert("RGB"), size), .095)
    d = ImageDraw.Draw(im)
    pad = 110 if wide else 84
    top = 194 if tall else 64
    # A graduated, tilted family of orbits, drawn in the brand palette.
    for j in range(-6, 7):
        ring = [path(size, scene + j*.95, i*math.pi/276) for i in range(553)]
        d.line(ring, fill=("#249caa" if j == 0 else "#114457"), width=3 if not j else 1)
    label, heading, sub = scenes(s)[scene]
    logo_size = 306 if wide else (205 if tall else 150)
    logo_xy = (1367, 367) if wide else (pad, top)
    with Image.open(BRAND) as mark:
        tile = mark.convert("RGB").resize((logo_size, logo_size), Image.Resampling.LANCZOS)
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, logo_size-1, logo_size-1), radius=logo_size//7, fill=255)
    im.paste(tile, logo_xy, mask)
    lx, ly = logo_xy
    d.rounded_rectangle((lx, ly, lx+logo_size, ly+logo_size), radius=logo_size//7, outline="#246376", width=2)
    right = w - (138 if tall else pad)
    d.text((right, top+16), f"FIELD NOTES    /    {s['edition']:02d}", font=font(26, True), fill=SOFT, anchor="rt")
    if wide:
        d.text((pad, top+10), "VAYRAI", font=font(46, True), fill=WHITE, anchor="lt")
    else:
        d.text((right, top+66), "VAYRAI", font=font(36, True), fill=WHITE, anchor="rt")
    ey = 486 if tall else (268 if wide or h==1080 else 318)
    d.rounded_rectangle((pad, ey, pad+10, ey+30), 4, fill=MINT)
    d.text((pad+29, ey+2), label, fill=MINT, font=font(28, True), anchor="lt")
    width = 950 if wide else right-pad
    y = ey + (91 if tall else 70)
    face, rows = lines(d, heading, width, 403 if tall else (300 if h>1100 else 235), 123 if tall or wide else 102, True)
    for i, row in enumerate(rows):
        col = MINT if i and i == len(rows)-1 else WHITE
        d.text((pad-3, y), row, font=face, anchor="lt", fill=col, stroke_width=1, stroke_fill=col)
        y += round(face.size*1.13)
    y += 16 if tall else 5
    face, rows = lines(d, sub, width-10, (1180 if tall else (830 if h>1100 else 775))-y, 51 if tall else 41)
    for row in rows:
        d.text((pad, y), row, font=face, anchor="lt", fill=SOFT)
        y += round(face.size*1.19)
    bottom = (h-347 if tall else h-98)
    d.rectangle((pad-14, bottom-56, w-pad+12, bottom+65), fill="#071d32")
    d.line((pad-14,bottom-56,w-pad+12,bottom-56),fill="#266071",width=2)
    footer = "vayrai.com/assessment" if still or scene==3 else "AI-powered business growth"
    d.text((pad, bottom), footer, font=font(38 if tall or wide else 31, True),
           fill=MINT if still or scene==3 else WHITE, anchor="lm")
    d.text((right, bottom), "FREE" if still or scene==3 else f"0{scene+1} / 04",
           font=font(27, True), fill=SOFT, anchor="rm")
    return im


@lru_cache(maxsize=1)
def flare():
    spot = Image.new("RGBA", (144,144))
    ImageDraw.Draw(spot).ellipse((47,47,97,97), fill=(40,247,255,235))
    return spot.filter(ImageFilter.GaussianBlur(20))


def accent(im, scene, t):
    w,h = im.size
    # Follow the foreground arc. The endpoint and trail are redrawn each frame.
    end = (math.pi*1.01 + 2*math.pi*t) if w>h else (math.pi*1.09 + 2.52*t)
    d = ImageDraw.Draw(im)
    for i in range(48):
        a = end + (-.014)*(48-i)
        b = a + (.014)
        d.line((path(im.size,scene,a),path(im.size,scene,b)),
                                fill=(25+i,94+3*i,108+3*i),width=4)
    x,y = path(im.size,scene,end)
    im.paste(flare(),(x-72,y-72),flare())
    d = ImageDraw.Draw(im)
    d.ellipse((x-8,y-8,x+8,y+8),fill=WHITE)
    return im


def score(work):
    """Original, quiet bell arpeggios at 96 bpm. A new chord for each shot."""
    import array
    import wave
    rate = 24000
    data = array.array("h")
    for chord in ((50,57,64,66), (47,54,61,62), (43,50,57,59), (45,52,59,62)):
        freqs = [2*math.pi*440*2**((n-69)/12) for n in chord]
        for i in range(BEAT*rate):
            t = i/rate
            step = int(t/.625)
            x = t - step*.625
            pulse = (1-math.exp(-36*x))*math.exp(-6*x)*math.sin(2*freqs[(0,1,2,3,1,2,3,2)[step]]*x)
            env = min(1,t*4,(BEAT-t)*2)
            pad = sum(math.sin(f*t) for f in freqs)
            data.append(int(env*(1400*pad+4300*pulse)))
    with wave.open(str(work/"score.wav"),"wb") as stream:
        stream.setparams((1,2,rate,0,"NONE","NONE"))
        stream.writeframes(data.tobytes())


def check_memory_headroom(root=Path("/sys/fs/cgroup")):
    """Abort only the current render before the container's hard memory limit.
    Linux cgroup v2 and v1 are supported; other hosts can render normally.
    """
    for current, maximum in (
        (root / "memory.current", root / "memory.max"),
        (root / "memory" / "memory.usage_in_bytes", root / "memory" / "memory.limit_in_bytes"),
    ):
        try:
            limit = int(maximum.read_text().strip())
            used = int(current.read_text().strip())
        except (OSError, ValueError):
            continue
        if 0 < limit < (1 << 60) and used * 100 >= limit * 85:
            raise MemoryError("Creative render stopped: container memory pressure")
        return


def movie(s, size, work, background=None):
    check_memory_headroom()
    file = work / "film.mp4"
    if not (work/"score.wav").is_file():
        score(work)
    args = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size, "-r", str(FPS), "-i", "-",
            "-i", str(work/"score.wav"), "-filter_threads","1", "-threads","1", "-c:v", "libx264",
            # Full resolution and FPS, but no x264 lookahead queue or B-frame buffering.
            "-preset", "veryfast", "-tune", "zerolatency",
            "-x264-params", "rc-lookahead=0:sync-lookahead=0:ref=1:bframes=0:lookahead-threads=1",
            "-crf", "19", "-pix_fmt","yuv420p", "-movflags","+faststart",
            "-c:a","aac", "-b:a", "96k", str(file)]
    deadline = time.monotonic()+115
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as encoder:
        try:
            for scene in range(4):
                base = plate(s, size, scene, background)
                for frame in range(FPS*BEAT):
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Video time budget exceeded")
                    if frame % 6 == 0:
                        check_memory_headroom()
                    t = frame/(FPS*BEAT)
                    im = accent(base.copy(), scene, t)
                    start = 110 if size[0]>size[1] else 84
                    y = 142 if size[1]>1600 else 40
                    span = (size[0] - 2*start) // 4
                    d = ImageDraw.Draw(im)
                    for j in range(4):
                        x = start + span*j
                        d.line((x, y, x+span-12, y), fill="#255467", width=5)
                        if j<=scene:
                            d.line((x,y,x+(span-12)*(t if j==scene else 1),y),fill=MINT,width=5)
                    if scene and frame<9:
                        # A clean panel wipe. Never stretch text or morph the artwork.
                        edge = round(im.width * (1-frame/9)**2)
                        im.paste(last.crop((0,0,edge,im.height)),(0,0))
                        d.line((edge,0,edge,im.height),fill=MINT,width=4)
                    encoder.stdin.write(im.tobytes())
                    if frame != FPS*BEAT-1:
                        im.close()
                base.close()
                if scene:
                    last.close()
                last = im
            last.close()
            encoder.stdin.close()
            if encoder.wait(timeout=12):
                raise ValueError("Encoding failed")
        finally:
            if encoder.poll() is None:
                encoder.kill()
                encoder.wait()
    data = file.read_bytes()
    if not 5000 < len(data) < 6_000_000 or b"ftyp" not in data[:64] or b"avc1" not in data:
        raise ValueError("Invalid film")
    return data


def still(s, size, background=None):
    im = accent(plate(s,size,background=background,still=True), 0, .51)
    out = io.BytesIO()
    im.save(out,"PNG")
    return out.getvalue()


def pack(s, work, background, source, limit):
    captions = {ch:editorial.caption(s,ch) for ch in editorial.CHANNELS}
    if any(editorial.review(copy, ch) for ch, copy in captions.items()):
        raise ValueError("Caption review required")
    assets = {name+".png":still(s,size,background) for name,size in SIZES.items()}
    assets["vertical-motion.mp4"] = movie(s,SIZES["vertical"],work,background)
    cues = ["WEBVTT",""]
    for i,(_,a,b) in enumerate(scenes(s)):
        cues += [f"00:00:{i*BEAT:02d}.000 --> 00:00:{(i+1)*BEAT:02d}.000",a,b,""]
    assets["motion-captions.vtt"] = "\n".join(cues).encode()
    brief = {"story":s, "captions":captions, "review_required":True, "publish":False,
             "audio":"Original instrumental, no speech", "image_alt_text":"VAYRAI worked example. "+s["hook"]+" "+s["question"],
             "scenes":[dict(start_seconds=i*BEAT, end_seconds=(i+1)*BEAT, label=k, headline=h,
                            supporting_text=t) for i,(k,h,t) in enumerate(scenes(s))]}
    assets["review-brief.json"] = json.dumps(brief,ensure_ascii=False,indent=2).encode()
    manifest = {"production":"VAYRAI local motion studio", "image_background":source or "local graphics",
                "video":"Four scenes, H.264 with AAC and WebVTT sidecar", "duration_seconds":LENGTH,
                "formats":SIZES, "review_required":True, "external_publication":False,
                "assets":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in assets.items()}}
    assets["manifest.json"] = json.dumps(manifest,indent=2).encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for k,v in assets.items():
            z.writestr(k,v)
    if archive.tell()>limit:
        raise ValueError("Creative archive too large")
    return archive.getvalue(),manifest

