"""Owned editorial calendar. One consistent story per UTC day, no customer input."""
from datetime import date
from difflib import SequenceMatcher
import re
import unicodedata

# Hook, question, one change and the outcome to count. Numbers are always examples.
STORIES = (
    ("12 quotes. 3 replies.", "Which quotes went quiet?", "Put one clear decision and a reply date at the top of each quote.", "Count replies within seven days of sending each quote."),
    ("5 bookings. 2 empty slots.", "Which slots went unused?", "Give customers a simple way to reschedule when they confirm.", "Compare attended visits with confirmed bookings."),
    ("8 messages. 3 inboxes.", "Who owns the next reply?", "Give every new enquiry one named owner before changing shifts.", "Count open enquiries with no owner at the end of the day."),
    ("40 clicks. 1 enquiry.", "Is the next step clear?", "Use a button that says exactly what the visitor will receive.", "Compare completed enquiries per visit to the same page."),
    ("6 orders. 4 questions.", "What did buyers miss?", "Move the delivery estimate next to the checkout button.", "Count delivery questions per completed order."),
    ("3 offers. 1 decision.", "Where should a buyer start?", "Put a short line about who each option suits beside its price.", "Count how many visitors choose a plan and open checkout."),
    ("14 calls. 4 missed.", "Who calls back first?", "Reserve one daily slot to return requested calls, oldest first.", "Count how many missed calls still need a reply after one day."),
    ("10 leads. 2 meetings.", "Is booking a chore?", "Offer two clear time slots when a prospect asks for a meeting.", "Count accepted meetings per invitation over the next week."),
    ("9 fields. 2 essential.", "Could the form be shorter?", "Ask for only the details needed to answer the first question.", "Compare completed forms per start before and after the edit."),
    ("7 demos. 1 next step.", "What happens after a demo?", "Agree on one action and a date before each demo ends.", "Check how many agreed actions are complete a week later."),
    ("3 pages. 3 prices.", "Which price can buyers trust?", "Check one offer across your site, quote and checkout.", "Count price mismatches and verify each correction."),
    ("15 visits. 4 searches.", "What did people look for?", "Put the most requested product category in the main menu.", "Compare visits to that category per home page visit."),
    ("4 posts. 1 question.", "Which post earned a reply?", "Answer one specific buyer question in the first two lines.", "Count relevant replies for each post after seven days."),
    ("8 trials. 2 first tasks.", "Where do new users stop?", "Show one short example next to the first task in the product.", "Count first tasks completed within a day of signup."),
    ("2 branches. 1 map.", "Can visitors find the door?", "Put the correct map link beside each local booking option.", "Count calls asking for directions per booking."),
    ("30 views. 6 starts.", "Does the headline fit?", "Repeat the offer from the post in the landing page headline.", "Compare form starts per visit from that post."),
    ("5 requests. 2 repeats.", "Why ask the same thing twice?", "State the expected reply time when a request is received.", "Count repeated requests before the promised reply time."),
    ("10 items. 3 sold out.", "Can shoppers see stock?", "Show current availability before the product is added to a cart.", "Count failed checkouts caused by stock changes."),
    ("4 referrals. 1 source.", "Where did buyers find you?", "Offer an optional source question after a completed booking.", "Count answers by source and keep skipped answers separate."),
    ("6 signups. 2 returns.", "What brings someone back?", "Give new users a saved example they can revisit in one step.", "Compare return visits within a week of signup."),
    ("7 jobs. 3 handovers.", "Where is work waiting?", "Set a clear handover time and record who accepts the next step.", "Count jobs still waiting at the next shift change."),
)
CHANNELS = ("linkedin", "facebook", "instagram", "x", "threads", "tiktok", "youtube", "pinterest", "bluesky")
SOURCES = frozenset((*CHANNELS, "insights", "short_video", "email"))


def story(day):
    index = (date.fromisoformat(day) - date(2026, 12, 18)).days
    hook, question, change, metric = STORIES[index % len(STORIES)]
    return {"day": day, "hook": hook, "question": question, "change": change, "metric": metric,
            "edition": index % len(STORIES) + 1}


def link(channel):
    if channel not in SOURCES:
        raise ValueError("Unknown organic source")
    return "https://www.vayrai.com/assessment?src=" + channel


def caption(s, channel):
    example = "Example: " + s["hook"]
    question, action, metric = s["question"], s["change"], s["metric"]
    copy = {
        "linkedin": f"{question}\n\n{example}\n\n{action} {metric}\n\nWhat would you change first?",
        "facebook": f"{question} {example} Try one small change this week. {action} How would this work for your team?",
        "instagram": f"{example}\n{question}\n\nSave this for your next review.\n1. {action}\n2. {metric}",
        "x": f"{question} {action} {metric}",
        "threads": f"{question} {example} I'd start here. {action} What would you try?",
        "tiktok": f"{example} Try this with your next customer. {action} Then check the difference. {metric}",
        "youtube": f"{question} A worked example for a small business.\n{example}\nThe test: {action}\nThe measure: {metric}",
        "pinterest": f"Small business checklist | {question}\nSave this two-step test.\n1. {action}\n2. {metric}",
        "bluesky": f"{example} {question} One idea for the week ahead. {action}",
    }
    return copy[channel] + "\n\nFree assessment: " + link(channel)


def normal(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"https?://\S+", " ", text)
    return " ".join(re.findall(r"\w+", text))


def review(text, channel, history=()):
    """Conservative copy checks, not a fact check or external plagiarism search."""
    flags = []
    key = normal(text)
    if not key or len(text) > {"x": 280, "bluesky": 300}.get(channel, 3000):
        flags.append("length")
    if re.search(r"\b(guaranteed?|risk free|instant results|double your revenue|draft only|lorem ipsum|todo)\b", key):
        flags.append("claim_or_placeholder")
    if re.search(r"\b\d+\s*%|\$\s*\d+", text) and "example" not in key.split():
        flags.append("check_figures")
    for old in history:
        other = normal(old)
        if key == other or (min(len(key), len(other)) >= 60 and
                            SequenceMatcher(None, key, other, autojunk=False).ratio() >= .91):
            flags.append("repeated_copy")
            break
    return flags


def drafts(day):
    s = story(day)
    question, example = s["question"], "Example: " + s["hook"]
    action, metric = s["change"], s["metric"]
    body = (f"{example} {action} {metric} Write down the starting count and the size of the group. "
            "Change just one step. Compare two similar periods and check whether the mix of customers "
            "changed before attributing an improvement to the test.")
    return [
        ("website", question, body),
        ("linkedin", question, caption(s, "linkedin")),
        ("youtube", question, caption(s, "youtube")),
        ("short_video", s["hook"], f"{example}\n{question}\n{action}\n{metric}\nFree assessment: " + link("short_video")),
        ("email", question, f"{example} {action} {metric}\nFree assessment: " + link("email") +
         "\nFor opted-in recipients only. Verify the unsubscribe method before sending."),
    ]
