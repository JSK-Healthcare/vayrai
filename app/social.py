"""Social links: never invent VAYRAI profiles or present sharing as following."""
import os
from urllib.parse import quote,urlparse

PLATFORMS=(
 ("Facebook","SOCIAL_FACEBOOK_URL",("facebook.com","fb.com")),
 ("Instagram","SOCIAL_INSTAGRAM_URL",("instagram.com",)),
 ("LinkedIn","SOCIAL_LINKEDIN_URL",("linkedin.com",)),
 ("X","SOCIAL_X_URL",("x.com","twitter.com")),
 ("TikTok","SOCIAL_TIKTOK_URL",("tiktok.com",)),
 ("YouTube","SOCIAL_YOUTUBE_URL",("youtube.com","youtu.be")),
 ("Threads","SOCIAL_THREADS_URL",("threads.net","threads.com")),
 ("Pinterest","SOCIAL_PINTEREST_URL",("pinterest.com",)),
 ("WhatsApp","SOCIAL_WHATSAPP_URL",("wa.me","api.whatsapp.com")),
 ("Reddit","SOCIAL_REDDIT_URL",("reddit.com",)),
 ("Bluesky","SOCIAL_BLUESKY_URL",("bsky.app",)),
 ("Snapchat","SOCIAL_SNAPCHAT_URL",("snapchat.com",)),
)

def valid_profile(url,hosts):
    if not isinstance(url,str) or len(url)>500 or any(c in url for c in "\r\n\t"):
        return False
    try:
        u=urlparse(url);host=(u.hostname or "").lower()
        return (u.scheme=="https" and u.username is None and u.password is None
                and u.port in (None,443)
                and any(host==h or host.endswith("."+h) for h in hosts))
    except ValueError:
        return False

def configured_profiles():
    profiles=[]
    for name,key,hosts in PLATFORMS:
        url=os.getenv(key,"").strip()
        if valid_profile(url,hosts):
            profiles.append({"name":name,"url":url})
    return profiles

def sharing_links(site_url):
    """These are website share actions, not links to owned social accounts."""
    site_url=site_url if site_url.startswith("https://") else "https://vayrai.com"
    link=quote(site_url.rstrip("/"),safe="")
    title=quote("VAYRAI — Your Growth. Automated.",safe="")
    message=quote("VAYRAI — Your Growth. Automated. "+site_url.rstrip("/"),safe="")
    return [
      {"name":"LinkedIn","url":f"https://www.linkedin.com/sharing/share-offsite/?url={link}"},
      {"name":"Facebook","url":f"https://www.facebook.com/sharer/sharer.php?u={link}"},
      {"name":"X","url":f"https://twitter.com/intent/tweet?url={link}&text={title}"},
      {"name":"WhatsApp","url":f"https://wa.me/?text={message}"},
      {"name":"Telegram","url":f"https://t.me/share/url?url={link}&text={title}"},
      {"name":"Pinterest","url":f"https://pinterest.com/pin/create/button/?url={link}&description={title}"},
      {"name":"Reddit","url":f"https://www.reddit.com/submit?url={link}&title={title}"},
    ]
