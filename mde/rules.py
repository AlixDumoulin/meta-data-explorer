"""Map each file in an export to a stage of the data flow.

Rules are matched in order against the lower-cased relative path. They are
deliberately loose (substring / regex) because Meta renames and moves files
between export versions. Anything unmatched lands in "Other" and still shows
up in the File inventory page, so nothing is silently dropped.
"""
from __future__ import annotations

import re

SKIP = "__skip__"

PROVIDED = "You provided"
ON_PLATFORM = "Your activity on Meta"
OFF_PLATFORM = "Activity off Meta"
ADVERTISER = "Advertisers holding your data"
TECHNICAL = "Device, login and location"
INFERRED = "Categories Meta shows you"
AD_DELIVERY = "Ads delivered"
OTHER = "Other"

# order used in charts: inputs first, outputs last
STAGES = [PROVIDED, ON_PLATFORM, OFF_PLATFORM, ADVERTISER, TECHNICAL, INFERRED, AD_DELIVERY, OTHER]
INPUT_STAGES = [PROVIDED, ON_PLATFORM, OFF_PLATFORM, ADVERTISER, TECHNICAL]
OUTPUT_STAGES = [INFERRED, AD_DELIVERY]

STAGE_ORIGIN = {
    PROVIDED: "You",
    ON_PLATFORM: "You",
    TECHNICAL: "Your devices",
    OFF_PLATFORM: "Other businesses",
    ADVERTISER: "Advertisers",
    INFERRED: "Meta",
    AD_DELIVERY: "Meta",
    OTHER: "Unclassified",
}

STAGE_HELP = {
    PROVIDED: "Things you typed or uploaded: profile details, posts, comments.",
    ON_PLATFORM: "What you did on Instagram or Facebook: views, likes, follows, searches, saves.",
    OFF_PLATFORM: "Events other businesses sent to Meta about you (pixels, SDKs, uploads).",
    ADVERTISER: "Advertisers that uploaded a list containing you, or retargeted you.",
    TECHNICAL: "Logins, devices, IP addresses and locations.",
    INFERRED: "Interests, topics and categories that Meta lists as associated with you.",
    AD_DELIVERY: "Ads you were shown or clicked.",
    OTHER: "Files this tool does not recognise yet.",
}

# (regex, stage, kind) - first match wins
RULES: list[tuple[str, str, str]] = [
    (r"(^|/)messages/|/inbox/|message_requests|archived_threads|filtered_threads|e2ee", SKIP, "messages"),
    (r"off.?meta|off.?facebook.?activity|off_of_(facebook|instagram)", OFF_PLATFORM, "off-Meta event"),
    (r"advertisers_using_your", ADVERTISER, "advertiser with your data"),
    # (^|/) so that "threads_viewed" (Threads posts you saw) is not read as "ads_viewed"
    (r"(^|/)ads_viewed", AD_DELIVERY, "ad viewed"),
    (r"(^|/)ads_clicked|advertisers_you.?ve_interacted|(^|/)ads_you.?ve", AD_DELIVERY, "ad clicked"),
    (r"other_categories_used_to_reach", INFERRED, "reach category"),
    (r"ad_preferences|ads_interests|ad_interests|ads_about_meta", INFERRED, "ad preference"),
    # Meta's AI-inferred interests ("The user might be interested in ...") are an output
    (r"interest_categories", INFERRED, "AI-inferred interest"),
    # personal data given to businesses or synced from the phone: inputs, but never usage text
    (r"information_you.?ve_submitted_to_advertisers", PROVIDED, "submitted to advertisers"),
    (r"synced_contacts|contacts/", PROVIDED, "contacts"),
    # feedback on recommendations ("not interested", "see less") is not viewing history
    (r"not_interested|interested_or_not_interested|see_less|see_more|hide_story_from|"
     r"removed_suggestions", ON_PLATFORM, "feedback"),
    (r"in.?app_message", ON_PLATFORM, "in-app message"),
    # story stickers you answered
    (r"polls|quizzes|questions\.json|emoji_sliders", ON_PLATFORM, "story interaction"),
    (r"posts_viewed|videos_watched|stories_viewed|threads_viewed|suggested_(profiles|accounts)_viewed|"
     r"recently_viewed|link_history|in.?app_browser", ON_PLATFORM, "content viewed"),
    (r"your_topics|recommended_topics|(^|/)topics", INFERRED, "topic"),
    (r"ads_and_topics", ON_PLATFORM, "content viewed"),
    (r"followers[^/]*\.json$", ON_PLATFORM, "follower"),
    (r"following[^/]*\.json$|pages_and_profiles_you_follow|followed|friends[^/]*\.json$",
     ON_PLATFORM, "follow"),
    (r"liked_|likes_|likes/|reactions|pages_you.?ve_liked|story_likes", ON_PLATFORM, "like"),
    (r"search", ON_PLATFORM, "search"),
    (r"saved", ON_PLATFORM, "save"),
    (r"comments", PROVIDED, "comment"),
    (r"personal_information|profile_information|account_information|professional_information",
     PROVIDED, "profile"),
    (r"login|logout|security|device|ip_address|where_you.?re_logged|session|cookies",
     TECHNICAL, "login or device"),
    (r"location|places", TECHNICAL, "location"),
    (r"posts|stories|reels|/content/", PROVIDED, "post"),
]

# Files reviewed by hand and deliberately not used in the analysis. They stay in the "Other"
# stage, but with a kind that says why, so the inventory does not flag them as unrecognised.
NOT_USED: list[tuple[str, str]] = [
    (r"follow_requests_you.?ve_received|recent_follow_requests", "not used: follow requests"),
    (r"past_instagram_insights/(audience_insights|content_interactions|profiles_reached)",
     "not used: insights about your own audience"),
    (r"notification_of_privacy_policy_updates", "not used: policy notices"),
    (r"stars_transfers|gifts/", "not used: gifts and payments"),
    (r"monetization", "not used: monetization eligibility"),
    (r"other_activity/surveys", "not used: Meta surveys"),
    (r"checkout_payment_information", "not used: payment details"),
    (r"media/(other_content|profile_photos|recently_deleted_content)", "not used: your own media"),
]
_NOT_USED = [(re.compile(p), k) for p, k in NOT_USED]
NOT_USED_PREFIX = "not used:"
_COMPILED = [(re.compile(p), s, k) for p, s, k in RULES]


def classify(rel_path_lower: str) -> tuple[str, str]:
    for rx, stage, kind in _COMPILED:
        if rx.search(rel_path_lower):
            return stage, kind
    for rx, kind in _NOT_USED:
        if rx.search(rel_path_lower):
            return OTHER, kind
    stem = rel_path_lower.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return OTHER, stem.replace("_", " ")


def detect_platform(paths: list[str]) -> str:
    joined = " ".join(p.lower() for p in paths[:4000])
    ig = sum(joined.count(m) for m in ("instagram", "your_instagram_activity"))
    fb = sum(joined.count(m) for m in ("facebook", "your_facebook_activity"))
    if ig > fb:
        return "Instagram"
    if fb > ig:
        return "Facebook"
    return "Unknown"
