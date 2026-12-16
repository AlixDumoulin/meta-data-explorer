"""Generate SYNTHETIC Instagram / Facebook exports for trying the app.

Every name here is invented. The folder layout mimics a JSON export closely
enough to exercise the parser; it is not a statement about what any real
export contains.

    python -m mde.synth            # writes into ./exports/
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

NOW = datetime(2026, 11, 8, tzinfo=timezone.utc)

MH_ADVERTISERS = ["MindEase Therapy", "CalmNest Counseling", "BrightPath Mental Health"]
MH_PROXY_ADVERTISERS = ["Stillwater Meditation", "Quiet Hours Sleep", "Daily Journaling Co"]
NEUTRAL_ADVERTISERS = ["Northwind Outfitters", "Pedal & Spoke Cycles", "Larkspur Home", "Driftwood Coffee",
                       "Harbor Books", "Atlas Luggage", "Fern & Stone", "Voltaic Audio", "Orchard Pantry",
                       "Kite Mobile", "Summit Trail Gear", "Fernwood Eyewear"]
OTHER_SENSITIVE = ["QuickCash Loans", "SlimPath Weight Loss", "LuckySpin Casino", "CareWell Rx Pharmacy",
                   "Bloom Fertility Clinic", "VoteFwd Political Action"]
ACCOUNTS_NEUTRAL = ["cyclingweekly_fake", "chessclub_fake", "bakewithme_fake", "citysketchers_fake",
                    "tinyhomes_fake", "vinylfinds_fake", "weekendhikes_fake", "ramenhunter_fake",
                    "bookstack_fake", "plantparenthood_fake", "streetphoto_fake", "pasta_daily_fake"]
ACCOUNTS_PROXY = ["morning_meditation_fake", "selfcare_sundays_fake", "sleepbetter_fake",
                  "journaling_prompts_fake", "mindful_moments_fake", "wellness_weekly_fake"]
ACCOUNTS_MH = ["therapy_notes_fake", "anxiety_support_fake"]
TOPICS_NEUTRAL = ["Kayaking", "Baking", "Hiking", "Gardening", "Interior design", "Coffee", "Books",
                  "Pottery", "Chess", "Vinyl records", "Houseplants", "Cooking"]
TOPICS_PROXY = ["Meditation", "Self-improvement", "Wellness", "Sleep", "Journaling", "Mindfulness"]
SEARCHES_NEUTRAL = ["sourdough starter", "gravel bike routes", "lisbon cafes", "film cameras",
                    "easy pasta", "pottery wheel beginner", "monstera care"]
SEARCHES_PROXY = ["how to sleep better", "guided meditation", "journaling prompts", "stress at work"]
SEARCHES_MH = ["online therapy", "anxiety symptoms"]
OFF_META_NEUTRAL = ["northwindoutfitters.example", "driftwoodcoffee.example", "harborbooks.example",
                    "atlasluggage.example", "kitemobile.example", "orchardpantry.example"]
OFF_META_MH = ["mindease-therapy.example", "calmnest-counseling.example"]
OFF_META_PROXY = ["stillwater-meditation.example", "quiethours-sleep.example"]
EVENT_TYPES = ["PAGE_VIEW", "VIEW_CONTENT", "SEARCH", "ADD_TO_CART", "PURCHASE", "CUSTOM", "LEAD"]


def _ts(rng: random.Random, days_back: int = 360, recent_bias: float = 1.0) -> int:
    d = (rng.random() ** recent_bias) * days_back
    return int((NOW - timedelta(days=d, seconds=rng.randint(0, 86400))).timestamp())


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=True, indent=1), encoding="utf8")


def make_instagram(root: Path, seed: int = 7, sensitive: bool = True) -> None:
    rng = random.Random(seed)
    accounts = ACCOUNTS_NEUTRAL + (ACCOUNTS_PROXY + ACCOUNTS_MH if sensitive else [])
    weights = [6] * len(ACCOUNTS_NEUTRAL) + ([5] * len(ACCOUNTS_PROXY) + [3] * len(ACCOUNTS_MH) if sensitive else [])

    # --- ads and topics
    ads = []
    pool = NEUTRAL_ADVERTISERS * 6
    if sensitive:
        pool += MH_ADVERTISERS * 5 + MH_PROXY_ADVERTISERS * 4 + OTHER_SENSITIVE
    for _ in range(420 if sensitive else 160):
        adv = rng.choice(pool)
        bias = 2.2 if adv in MH_ADVERTISERS else 1.0      # MH ads cluster in recent weeks
        ads.append({"string_map_data": {"Author": {"value": adv},
                                        "Time": {"timestamp": _ts(rng, 300, bias)}}})
    _dump(root / "ads_information/ads_and_topics/ads_viewed.json", {"impressions_history_ads_seen": ads})
    _dump(root / "ads_information/ads_and_topics/ads_clicked.json", {"impressions_history_ads_clicked": [
        {"title": rng.choice(pool), "string_list_data": [{"timestamp": _ts(rng, 200)}]} for _ in range(18)]})
    _dump(root / "ads_information/ads_and_topics/posts_viewed.json", {"impressions_history_posts_seen": [
        {"string_map_data": {"Author": {"value": rng.choices(accounts, weights)[0]},
                             "Time": {"timestamp": _ts(rng)}}} for _ in range(2400 if sensitive else 700)]})
    _dump(root / "ads_information/ads_and_topics/videos_watched.json", {"impressions_history_videos_watched": [
        {"string_map_data": {"Author": {"value": rng.choices(accounts, weights)[0]},
                             "Time": {"timestamp": _ts(rng)}}} for _ in range(1500 if sensitive else 400)]})

    # --- advertisers holding data
    advs = [{"advertiser_name": a, "has_data_file_custom_audience": rng.random() < 0.6,
             "has_remarketing_custom_audience": rng.random() < 0.5,
             "has_in_person_store_visit": rng.random() < 0.1} for a in NEUTRAL_ADVERTISERS]
    advs += [{"advertiser_name": f"Unfamiliar Data Partner {i:02d}", "has_data_file_custom_audience": True,
              "has_remarketing_custom_audience": False, "has_in_person_store_visit": False} for i in range(1, 41)]
    if sensitive:
        advs += [{"advertiser_name": "MindEase Therapy", "has_data_file_custom_audience": False,
                  "has_remarketing_custom_audience": True, "has_in_person_store_visit": False},
                 {"advertiser_name": "Stillwater Meditation", "has_data_file_custom_audience": True,
                  "has_remarketing_custom_audience": True, "has_in_person_store_visit": False},
                 {"advertiser_name": "QuickCash Loans", "has_data_file_custom_audience": True,
                  "has_remarketing_custom_audience": False, "has_in_person_store_visit": False}]
    _dump(root / "ads_information/instagram_ads_and_businesses/advertisers_using_your_activity_or_information.json",
          {"ig_custom_audiences_all_types": advs})
    _dump(root / "ads_information/instagram_ads_and_businesses/other_categories_used_to_reach_you.json",
          {"label_values": [{"label": "Name", "vec": [{"value": v} for v in
                                                         ["Early technology adopters", "Commuters",
                                                          "Engaged shoppers", "Recently moved",
                                                          "People who prefer high-value goods"]]}]})

    # --- topics Meta lists
    topics = TOPICS_NEUTRAL + (TOPICS_PROXY if sensitive else [])
    _dump(root / "preferences/your_topics/your_topics.json",
          {"topics_your_topics": [{"string_map_data": {"Name": {"value": t}}} for t in topics]})

    # --- off-Meta activity
    off = []
    sites = OFF_META_NEUTRAL + (OFF_META_MH + OFF_META_PROXY if sensitive else [])
    for s in sites:
        n = rng.randint(3, 25) if s not in OFF_META_MH else rng.randint(4, 9)
        off.append({"name": s, "events": [{"id": rng.randint(10**14, 10**15), "type": rng.choice(EVENT_TYPES),
                                            "timestamp": _ts(rng, 240)} for _ in range(n)]})
    _dump(root / "apps_and_websites_off_of_instagram/apps_and_websites/your_activity_off_meta_technologies.json",
          {"apps_and_websites_off_meta_activity": off})

    # --- on-platform behaviour
    _dump(root / "your_instagram_activity/likes/liked_posts.json", {"likes_media_likes": [
        {"title": rng.choices(accounts, weights)[0],
         "string_list_data": [{"href": "https://www.instagram.com/p/FAKE/", "value": "ð\u009f\u0091\u008d",
                               "timestamp": _ts(rng)}]} for _ in range(600 if sensitive else 150)]})
    _dump(root / "connections/followers_and_following/following.json", {"relationships_following": [
        {"title": "", "string_list_data": [{"href": f"https://www.instagram.com/{a}", "value": a,
                                            "timestamp": _ts(rng, 900)}]} for a in accounts]})
    _dump(root / "connections/followers_and_following/followers_1.json", [
        {"title": "", "string_list_data": [{"href": "https://www.instagram.com/x", "value": f"friend_{i:02d}_fake",
                                            "timestamp": _ts(rng, 900)}]} for i in range(30)])
    searches = SEARCHES_NEUTRAL * 3 + ((SEARCHES_PROXY * 2 + SEARCHES_MH) if sensitive else [])
    _dump(root / "logged_information/recent_searches/word_or_phrase_searches.json", {"searches_keyword": [
        {"string_map_data": {"Search": {"value": rng.choice(searches)}, "Time": {"timestamp": _ts(rng, 180)}}}
        for _ in range(60)]})
    _dump(root / "your_instagram_activity/saved/saved_posts.json", {"saved_saved_media": [
        {"title": rng.choices(accounts, weights)[0],
         "string_map_data": {"Saved on": {"href": "https://www.instagram.com/p/FAKE/", "timestamp": _ts(rng)}}}
        for _ in range(80)]})
    _dump(root / "personal_information/personal_information/personal_information.json", {"profile_user": [
        {"string_map_data": {"Username": {"value": "demo_user_fake"}, "Name": {"value": "Demo User"},
                             "Gender": {"value": "not specified"}, "Date of birth": {"value": "1990-01-01"}}}]})
    _dump(root / "security_and_login_information/login_and_profile_creation/login_activity.json",
          {"account_history_login_history": [
              {"title": "2026-10-01T10:00:00+00:00",
               "string_map_data": {"IP Address": {"value": "203.0.113.7"}, "Time": {"timestamp": _ts(rng, 60)},
                                   "User Agent": {"value": "Instagram 300 (Android)"}}} for _ in range(25)]})
    # private messages exist in real exports; the app must skip them
    _dump(root / "your_instagram_activity/messages/inbox/friend_fake_123/message_1.json",
          {"participants": [{"name": "Friend"}], "messages": [{"sender_name": "Friend", "content": "SHOULD NOT BE READ",
                                                               "timestamp_ms": 1790000000000}]})
    # a file the rules do not know, to show up under "Other"
    _dump(root / "preferences/media_settings/consents.json", {"consents": [
        {"title": "Use of partner data for ads", "string_map_data": {"Status": {"value": "Allowed"}}}]})


def make_facebook(root: Path, seed: int = 11) -> None:
    rng = random.Random(seed)
    pool = NEUTRAL_ADVERTISERS * 5 + MH_ADVERTISERS * 3 + MH_PROXY_ADVERTISERS * 3 + OTHER_SENSITIVE * 2
    advs = [{"advertiser_name": a, "has_data_file_custom_audience": rng.random() < 0.7,
             "has_remarketing_custom_audience": rng.random() < 0.4,
             "has_in_person_store_visit": rng.random() < 0.15}
            for a in NEUTRAL_ADVERTISERS + ["CalmNest Counseling", "SlimPath Weight Loss", "CareWell Rx Pharmacy"]]
    advs += [{"advertiser_name": f"Unfamiliar Data Partner {i:02d}", "has_data_file_custom_audience": True,
              "has_remarketing_custom_audience": False, "has_in_person_store_visit": False} for i in range(20, 95)]
    _dump(root / "ads_information/advertisers_using_your_activity_or_information.json",
          {"custom_audiences_all_types_v2": advs})
    _dump(root / "ads_information/advertisers_you've_interacted_with.json", {"history_v2": [
        {"title": f"{rng.choice(pool)}: limited offer", "action": "Clicked ad", "timestamp": _ts(rng, 300)}
        for _ in range(45)]})
    _dump(root / "ads_information/other_categories_used_to_reach_you.json",
          {"bcts": ["Gardening enthusiasts", "Commuters", "Facebook access (mobile): Android",
                    "Board game players", "Engaged shoppers"]})
    _dump(root / "ads_information/ad_preferences.json", [
        {"timestamp": _ts(rng, 400), "label_values": [{"label": "Topic name", "value": t},
                                                       {"label": "Preference", "value": "No preference set"}]}
        for t in TOPICS_NEUTRAL[:8] + ["Meditation", "Wellness", "Self-improvement", "Budgeting"]])
    off = []
    for s in OFF_META_NEUTRAL + OFF_META_MH + OFF_META_PROXY + ["quickcash-loans.example", "slimpath.example"]:
        off.append({"name": s, "events": [{"id": rng.randint(10**14, 10**15), "type": rng.choice(EVENT_TYPES),
                                            "timestamp": _ts(rng, 300)} for _ in range(rng.randint(2, 30))]})
    _dump(root / "apps_and_websites_off_of_facebook/your_activity_off_meta_technologies.json",
          {"off_facebook_activity_v2": off})
    _dump(root / "logged_information/search/your_search_history.json", {"searches_v2": [
        {"timestamp": _ts(rng, 300), "title": "You searched Facebook",
         "data": [{"text": rng.choice(SEARCHES_NEUTRAL + SEARCHES_PROXY)}]} for _ in range(40)]})
    _dump(root / "your_facebook_activity/pages/pages_you've_liked.json", {"page_likes_v2": [
        {"name": n, "timestamp": _ts(rng, 2000)} for n in
        ["Driftwood Coffee", "Harbor Books", "Weekend Hikes", "Stillwater Meditation", "Balcony Gardening Tips",
         "CafÃ© de la Gare", "City Sketchers"]]})
    _dump(root / "your_facebook_activity/pages/pages_and_profiles_you_follow.json", {"pages_followed_v2": [
        {"timestamp": _ts(rng, 1500), "title": n, "data": [{"name": n}]} for n in
        ["Summit Trail Gear", "Mindful Moments", "Local Chess Club"]]})
    _dump(root / "logged_information/interactions/recently_viewed.json", {"recently_viewed": [
        {"name": "Marketplace interactions", "description": "Items you viewed",
         "children": [{"name": "Marketplace items", "entries": [
             {"timestamp": _ts(rng, 90), "data": {"name": n, "uri": "https://www.facebook.com/x"}}
             for n in ["Road bike 54cm", "Standing desk", "Weighted blanket", "Film camera", "Espresso grinder"]]}]}]})
    _dump(root / "personal_information/profile_information/profile_information.json",
          {"profile_v2": {"name": {"full_name": "Demo User"}, "gender": {"gender_option": "NOT_SPECIFIED"},
                          "current_city": {"name": "Springfield, Example State"}}})
    _dump(root / "security_and_login_information/account_activity.json", {"account_activity_v2": [
        {"action": "Login", "timestamp": _ts(rng, 60), "ip_address": "203.0.113.9", "city": "Springfield"}
        for _ in range(20)]})
    _dump(root / "your_facebook_activity/messages/inbox/friend_fake/message_1.json",
          {"messages": [{"sender_name": "Friend", "content": "SHOULD NOT BE READ", "timestamp_ms": 1790000000000}]})


def write_demo(exports_dir: str | Path = "exports") -> list[Path]:
    exports_dir = Path(exports_dir)
    made = []
    for name, fn in (("demo_instagram", lambda p: make_instagram(p, 7, True)),
                     ("demo_facebook", make_facebook)):
        target = exports_dir / name
        fn(target)
        made.append(target)
    return made


if __name__ == "__main__":
    for p in write_demo():
        print("wrote", p)
