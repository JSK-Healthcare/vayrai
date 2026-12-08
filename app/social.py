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
 ("Telegram","SOCIAL_TELEGRAM_URL",("t.me","telegram.org")),
 ("Discord","SOCIAL_DISCORD_URL",("discord.com","discord.gg")),
 ("Mastodon","SOCIAL_MASTODON_URL",("mastodon.social",)),
 ("Twitch","SOCIAL_TWITCH_URL",("twitch.tv",)),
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


# Platform directory identifies services, not partnerships or verified accounts.
BRANDS={
 "Facebook":("facebook","#1877f2","https://www.facebook.com/","Community and local business"),
 "Instagram":("instagram","#e4405f","https://www.instagram.com/","Visual campaigns and Reels"),
 "LinkedIn":("linkedin","#0a66c2","https://www.linkedin.com/","B2B and professional outreach"),
 "X":("x-twitter","#ffffff","https://x.com/","Public updates and conversations"),
 "TikTok":("tiktok","#69f8f1","https://www.tiktok.com/","Short-form video concepts"),
 "YouTube":("youtube","#ff0033","https://www.youtube.com/","Video education and Shorts"),
 "Threads":("threads","#ffffff","https://www.threads.com/","Conversation-led content"),
 "Pinterest":("pinterest","#e60023","https://www.pinterest.com/","Visual discovery"),
 "WhatsApp":("whatsapp","#25d366","https://www.whatsapp.com/","Customer messaging and follow-up"),
 "Reddit":("reddit","#ff4500","https://www.reddit.com/","Community research and helpful discussion"),
 "Bluesky":("bluesky","#1185fe","https://bsky.app/","Public updates and conversation"),
 "Snapchat":("snapchat","#fffc00","https://www.snapchat.com/","Short-form visual storytelling"),
 "Telegram":("telegram","#26a5e4","https://telegram.org/","Community and opted-in updates"),
 "Discord":("discord","#5865f2","https://discord.com/","Community and support"),
 "Mastodon":("mastodon","#9b8bff","https://joinmastodon.org/","Decentralized community engagement"),
 "Twitch":("twitch","#9146ff","https://www.twitch.tv/","Live stream planning"),
}
def directory():
    profiles={p["name"]:p["url"] for p in configured_profiles()}
    return [{"name":name,"icon":v[0],"color":v[1],"site":v[2],"purpose":v[3],
             "profile":profiles.get(name),"connection":"Account link configured; publishing unverified" if name in profiles else "Account not connected"} for name,v in BRANDS.items()]
