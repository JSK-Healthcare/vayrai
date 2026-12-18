"""Template-based brand media. No external AI media fees or customer data."""
import os, re, subprocess, tempfile
from pathlib import Path
from datetime import datetime, timezone

def root():
    return Path(os.getenv("VAYRAI_PERSISTENT_MOUNT","/var/data"))/"brand-campaign-media"

def render(directory, day=None):
    if day is not None:
        return render_daily(directory, day)
    from PIL import Image, ImageDraw, ImageFont
    import imageio_ffmpeg
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        work=Path(temp)
        cards=(("AI-supported growth","Find your next business opportunity."),("Plan smarter","Start with one practical workflow."),("Explore VAYRAI","Free assessment | Professional: $300/month"))
        for i,(headline,sub) in enumerate(cards):
            im=Image.new("RGB",(640,360),"#071b30")
            draw=ImageDraw.Draw(im)
            for x in range(0,640,8):
                draw.rectangle((x,0,x+7,360),fill=(7+int(x/640*8),27+int(x/640*29),48+int(x/640*25)))
            draw.rounded_rectangle((25,25,615,335),radius=22,outline="#35dfb3",width=2)
            draw.text((48,53),"VAYRAI",font=ImageFont.load_default(size=29),fill="#35dfb3")
            draw.text((48,145),headline,font=ImageFont.load_default(size=37),fill="#f2fbff")
            draw.text((48,208),sub,font=ImageFont.load_default(size=20),fill="#d4e9f2")
            draw.text((48,285),"www.vayrai.com",font=ImageFont.load_default(size=20),fill="#35dfb3")
            im.save(work/f"slide{i}.png")
        manifest="".join(f"file slide{i}.png\nduration 2\n" for i in range(3))+"file slide2.png\n"
        (work/"slides.txt").write_text(manifest,encoding="ascii")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-f","concat","-safe","1","-i","slides.txt","-t","6","-r","15","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-movflags","+faststart","-y","campaign.mp4"],cwd=work,check=True,timeout=45,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if not 1000<(work/"campaign.mp4").stat().st_size<2_000_000:raise ValueError("Unexpected video size")
        os.replace(work/"slide0.png",directory/"campaign.png")
        os.replace(work/"campaign.mp4",directory/"campaign.mp4")
    return {"image":"campaign.png","video":"campaign.mp4","production":"local branded templates","duration_seconds":6}
def render_daily(directory, day):
    from . import brand_studio, creative_factory, editorial
    story = editorial.story(day)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with creative_factory.LOCK, tempfile.TemporaryDirectory(dir=directory) as td:
        work = Path(td)
        size = brand_studio.SIZES["landscape"]
        (work/"campaign.png").write_bytes(brand_studio.still(story, size))
        (work/"campaign.mp4").write_bytes(brand_studio.movie(story, size, work))
        for name in ("campaign.png","campaign.mp4"):
            os.replace(work/name, directory/name)
    return {"image":"campaign.png","video":"campaign.mp4","duration_seconds":brand_studio.LENGTH}


def daily(day):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",day):raise ValueError("Invalid media day")
    base=root();target=base/day
    if all((target/name).is_file() for name in ("campaign.png","campaign.mp4")):
        from PIL import Image
        with Image.open(target/"campaign.png") as im:
            duration=20 if im.width==1920 else 6
        return {"image":"campaign.png","video":"campaign.mp4","duration_seconds":duration}
    result=render(target,day)
    for directory in sorted((p for p in base.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}",p.name)),key=lambda x:x.name,reverse=True)[7:]:
        for name in ("campaign.png","campaign.mp4"):
            (directory/name).unlink(missing_ok=True)
        try:directory.rmdir()
        except OSError:pass
    return result
