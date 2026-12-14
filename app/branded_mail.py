"""One common, privacy-preserving branded mail layout for VAYRAI SMTP messages."""
import html,io,re
from functools import lru_cache
from email.message import EmailMessage
from email.utils import parseaddr,formataddr
from PIL import Image
from pathlib import Path

@lru_cache(maxsize=1)
def logo_png():
    with Image.open(Path(__file__).resolve().parent / "static" / "vayrai-official-brand.webp") as image:
        out=io.BytesIO()
        image.convert("RGB").resize((480,480),Image.Resampling.LANCZOS).save(out,format="PNG")
        return out.getvalue()

def build(sender,dest,subject,content):
    msg=EmailMessage()
    msg["From"]=formataddr(("VAYRAI",parseaddr(sender)[1]));msg["To"]=dest;msg["Subject"]=subject
    msg["Reply-To"]="support@vayrai.com"
    msg.set_content(content)
    # Escape the full original message. Only fixed first-party HTTPS links become links.
    body=html.escape(str(content))
    body=re.sub(r'https://(?:www\.)?vayrai\.com(?:/[A-Za-z0-9_./?=%&;#-]*)?',lambda m:'<a style="color:#087c76;word-break:break-all" href="'+m.group(0)+'">'+m.group(0)+'</a>',body)
    body=body.replace("\n","<br>")
    title=html.escape(str(subject))
    action=""
    link=re.search(r"https://(?:www\.)?vayrai\.com/portal\?token=[A-Za-z0-9_-]{32,256}(?=\s|$)",str(content))
    if link:
        action='<p style="margin:24px 0"><a href="'+html.escape(link.group(0),quote=True)+'" style="display:inline-block;background:#087c76;color:white;padding:14px 22px;border-radius:9px;text-decoration:none;font-weight:bold">Open my VAYRAI workspace</a></p>'
    markup=f"""<!doctype html><html lang="en"><body style="margin:0;background:#eef3f6;font-family:Arial,sans-serif;color:#183341">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#eef3f6"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#fff;border:1px solid #dce6ec;border-radius:16px;overflow:hidden">
<tr><td style="background:#071a2c;padding:25px 30px"><table role="presentation" cellspacing="0" cellpadding="0"><tr><td style="padding-right:12px"><img src="cid:vayrai-logo" width="112" height="112" alt="VAYRAI" style="display:block"></td><td><span style="font-size:25px;font-weight:bold;letter-spacing:2px;color:#fff">VAYR<span style="color:#00d5e8">AI</span></span><br><span style="color:#b6d6df;font-size:12px">AI-powered business growth</span></td></tr></table></td></tr>
<tr><td style="height:4px;background:#00d5e8"></td></tr>
<tr><td style="padding:30px;font-size:15px;line-height:1.75"><h1 style="font-size:23px;line-height:1.3;color:#102e3c;margin:0 0 20px">{title}</h1>{action}{body}</td></tr>
<tr><td style="padding:22px 30px;background:#f1f7f8;color:#4b6573;font-size:12px;line-height:1.6"><strong>VAYRAI · AI-powered business growth</strong><br><a href="https://www.vayrai.com" style="color:#087c76">www.vayrai.com</a> · <a href="mailto:support@vayrai.com" style="color:#087c76">support@vayrai.com</a><br>Private access links are confidential. No tracking pixel is included.</td></tr></table></td></tr></table></body></html>"""
    msg.add_alternative(markup,subtype="html")
    msg.get_payload()[-1].add_related(logo_png(),maintype="image",subtype="png",cid="<vayrai-logo>",disposition="inline",filename="vayrai-logo.png")
    return msg

def self_check():
    sample="https://www.vayrai.com/portal?token="+"x"*43
    msg=build("support@example.com","test@example.com","Test <safe>","Open "+sample+"\n<unsafe>")
    plain=msg.get_body(preferencelist=("plain",)).get_content()
    rich=msg.get_body(preferencelist=("html",)).get_content()
    assert sample in plain and sample in rich and "&lt;unsafe&gt;" in rich
    assert any(p.get_content_type()=="image/png" and p.get("Content-ID")=="<vayrai-logo>" for p in msg.walk())
    assert "Open my VAYRAI workspace" in rich
    assert "Operated by JSK Healthcare (Pty) Ltd." not in rich
    return True
