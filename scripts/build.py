#!/usr/bin/env python3
import argparse
import html
import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

if __package__:
    from . import road_sign_classroom_content as classroom
    from .published_links import clean_links
else:
    import road_sign_classroom_content as classroom
    from published_links import clean_links

ROOT = Path(__file__).resolve().parents[1]


def versioned_script(path):
    version = sha256((ROOT / path).read_bytes()).hexdigest()[:12]
    return f"{path}?v={version}"


def reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


DATA = json.loads(
    (ROOT / "content" / "site_data.json").read_text(),
    object_pairs_hook=reject_duplicate_json_keys,
)
ROAD_SIGN_RECALL_CUES = json.loads(
    (ROOT / "content" / "road_sign_recall_cues.json").read_text(),
    object_pairs_hook=reject_duplicate_json_keys,
)
SITE = DATA["site"]
ARCHIVED_SLUGS = frozenset("""
    ap-tools ap-score-release-date-2026 ap-scores-delayed-missing-2026
    ap-credit-after-scores-guide 2026-ap-exam-schedule ap-exam-day-checklist
    sat-tools sat-test-dates-2026-2027 sat-august-22-2026-planning
    digital-sat-checklist digital-sat-bluebook-checklist sat-score-release-guide
    digital-sat-score-calculator digital-sat-scoring-explained sat-score-goal-planner
    sat-reading-writing-score-guide sat-math-score-guide sat-superscore-guide
    sat-practice-test-review-template sat-test-day-timing-guide
    sat-device-troubleshooting-guide sat-study-plan-by-score-gap
    skills-practice clerical-checking-practice filing-practice
""".split())
ARCHIVED_STATES = frozenset("""
    arizona-mvd-road-signs-practice georgia-dds-road-signs-practice
    north-carolina-dmv-road-signs-practice ohio-bmv-road-signs-practice
    virginia-dmv-road-signs-practice
""".split())
UNPUBLISHED_SNAPSHOTS = frozenset({"illinois-dmv-permit-practice-test", "texas-dmv-permit-practice-test"})
MERGED_SLUGS = {
    f"{state}-permit-practice-test": f"{state}-road-signs-practice"
    for state in (
        "new-york-dmv", "florida-dmv", "new-jersey-mvc", "california-dmv", "pennsylvania-dmv",
    )
}
STATE_GUIDES = {
    guide["slug"]: guide
    for guide in json.loads((ROOT / "content/dmv_state_guides.json").read_text())
}
TOOL_BY_SLUG = {tool["slug"]: tool for tool in DATA["tools"]}
for slug, guide in STATE_GUIDES.items():
    tool = TOOL_BY_SLUG[slug]
    tool["title"] = f"{guide['state']} {guide['agency']} Permit Practice Test and Road Signs"
    tool["description"] = (
        f"Study {guide['state']} permit-test facts and local driving rules, then practice with original scenarios "
        "and illustrated road signs."
    )
    tool["lastUpdated"] = "December 13, 2026"
HUBS = [hub for hub in DATA.get("hubs", []) if hub["slug"] not in ARCHIVED_SLUGS]
DMV_REQUIREMENTS_SLUG = "dmv-permit-test-requirements-by-state"
DMV_REQUIREMENTS_PAGE = {
    "slug": DMV_REQUIREMENTS_SLUG,
    "category": "DMV",
    "title": "DMV Permit Test Requirements by State",
    "description": "Compare DMV permit test format, passing score, official source, documents, road signs, and practice links by state.",
    "lastUpdated": "November 24, 2026",
}
TOOL_BY_SLUG[DMV_REQUIREMENTS_SLUG] = DMV_REQUIREMENTS_PAGE
DMV_SCORE_SLUG = "dmv-permit-test-passing-score-calculator"
DMV_SCORE_PAGE = {
    "slug": DMV_SCORE_SLUG,
    "category": "DMV",
    "title": "How Many Questions Can You Miss on the Permit Test? (By State)",
    "description": "See permit test question counts, passing scores, and how many you can miss by state, with official sources and a practice score calculator.",
    "lastUpdated": "November 24, 2026",
}
TOOL_BY_SLUG[DMV_SCORE_SLUG] = DMV_SCORE_PAGE
MERGED_SLUGS[DMV_REQUIREMENTS_SLUG] = DMV_SCORE_SLUG
ROAD_SIGN_SHAPES_SLUG = "road-sign-shapes-and-colors-finder"
ROAD_SIGN_SHAPES_PAGE = {
    "slug": ROAD_SIGN_SHAPES_SLUG,
    "category": "DMV",
    "title": "Road Sign Shapes and Colors: DMV Meaning Finder",
    "description": "Search road sign shapes and colors by meaning, action, and category, including yellow warning signs, red regulatory signs, brown guide signs, and DMV examples.",
    "lastUpdated": "December 13, 2026",
}
TOOL_BY_SLUG[ROAD_SIGN_SHAPES_SLUG] = ROAD_SIGN_SHAPES_PAGE
ROAD_SIGN_FLASHCARDS_SLUG = "dmv-road-sign-flashcards"
ROAD_SIGN_FLASHCARDS_PAGE = {
    "slug": ROAD_SIGN_FLASHCARDS_SLUG,
    "category": "DMV",
    "title": "Road Sign Flashcards: DMV Pictures for Fast Review",
    "description": "Flip DMV road sign flashcards for regulatory, warning, school, work-zone, and service signs. Save review cards in your browser. No signup.",
    "lastUpdated": "November 23, 2026",
}
TOOL_BY_SLUG[ROAD_SIGN_FLASHCARDS_SLUG] = ROAD_SIGN_FLASHCARDS_PAGE
ROAD_SIGN_CHEAT_SHEET_SLUG = "dmv-road-signs-cheat-sheet"
ROAD_SIGN_PICTURE_SLUG = "road-signs-practice-test"
ROAD_SIGN_LEARNING_LOOP_SLUG = "road-sign-learning-loop"
ROAD_SIGN_PICTURE_PREVIEW = "assets/road-signs-practice-test-preview.png"
ROAD_SIGN_CHEAT_SHEET_PAGE = {
    "slug": ROAD_SIGN_CHEAT_SHEET_SLUG,
    "category": "DMV",
    "title": "Free DMV Road Signs Cheat Sheet: Printable Signs and Meanings",
    "description": "Print a free DMV road signs cheat sheet with 31 original sign pictures, plain-English meanings, shape and color cues, and links to a no-signup practice test.",
    "lastUpdated": "December 13, 2026",
}
TOOL_BY_SLUG[ROAD_SIGN_CHEAT_SHEET_SLUG] = ROAD_SIGN_CHEAT_SHEET_PAGE
DMV_STUDY_PLAN_SLUG = "dmv-permit-test-study-plan"
DMV_STUDY_PLAN_PAGE = {
    "slug": DMV_STUDY_PLAN_SLUG,
    "category": "DMV",
    "title": "DMV Permit Test Study Plan",
    "description": "Build a DMV permit test study plan by state, timeline, and weak area with practice, road-sign, checklist, and official-source links.",
    "lastUpdated": "November 23, 2026",
}
TOOL_BY_SLUG[DMV_STUDY_PLAN_SLUG] = DMV_STUDY_PLAN_PAGE
DMV_DAILY_SLUG = "dmv-permit-test-question-of-the-day"
DMV_DAILY_PAGE = {
    "slug": DMV_DAILY_SLUG,
    "category": "DMV",
    "title": "DMV Permit Test Question of the Day",
    "description": "Answer a free daily DMV permit test question with state filters, instant explanation, road-sign images, and links to picture drills and official sources.",
    "lastUpdated": "November 24, 2026",
}
TOOL_BY_SLUG[DMV_DAILY_SLUG] = DMV_DAILY_PAGE
DMV_MISTAKE_LOG_SLUG = "dmv-permit-test-mistake-log"
DMV_MISTAKE_LOG_PAGE = {
    "slug": DMV_MISTAKE_LOG_SLUG,
    "category": "DMV",
    "title": "DMV Permit Test Mistake Log",
    "description": "Save missed DMV permit-test questions by state and weak area, then turn them into a focused road-sign, rules, score, or checklist review path.",
    "lastUpdated": "November 23, 2026",
}
TOOL_BY_SLUG[DMV_MISTAKE_LOG_SLUG] = DMV_MISTAKE_LOG_PAGE

SCHOOL_WARNING_GREEN = "#c7e644"
SIGN_SEARCH_ALIASES = {
    "four-way-stop": "all way stop four-way stop 4-way stop",
    "deer-crossing": "animal crossing wildlife",
}
ROUNDABOUT_ARROW = '<path d="M126 107 A31 31 0 0 0 136 65" fill="none" stroke="#111" stroke-width="8"/><polygon points="130,55 145,65 127,74" fill="#111"/>'
ROUNDABOUT_SYMBOL = "".join(f'<g transform="rotate({angle} 110 80)">{ROUNDABOUT_ARROW}</g>' for angle in (0, 120, 240))
SIGN_SVGS = {
    "curb-white": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect width="220" height="92" fill="#48515b"/><rect y="92" width="220" height="22" fill="#fff" stroke="#aeb7c2" stroke-width="4"/><rect y="114" width="220" height="46" fill="#d9dde2"/><path d="M20 58 H82 M138 58 H200" stroke="#f3c64d" stroke-width="6" stroke-linecap="round"/></svg>',
    "curb-green": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect width="220" height="92" fill="#48515b"/><rect y="92" width="220" height="22" fill="#2f8f5b"/><rect y="114" width="220" height="46" fill="#d9dde2"/><path d="M20 58 H82 M138 58 H200" stroke="#f3c64d" stroke-width="6" stroke-linecap="round"/></svg>',
    "curb-yellow": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect width="220" height="92" fill="#48515b"/><rect y="92" width="220" height="22" fill="#f3c64d"/><rect y="114" width="220" height="46" fill="#d9dde2"/><path d="M20 58 H82 M138 58 H200" stroke="#f3c64d" stroke-width="6" stroke-linecap="round"/></svg>',
    "curb-red": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect width="220" height="92" fill="#48515b"/><rect y="92" width="220" height="22" fill="#c7312f"/><rect y="114" width="220" height="46" fill="#d9dde2"/><path d="M20 58 H82 M138 58 H200" stroke="#f3c64d" stroke-width="6" stroke-linecap="round"/></svg>',
    "curb-blue": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect width="220" height="92" fill="#48515b"/><rect y="92" width="220" height="22" fill="#1469aa"/><rect y="114" width="220" height="46" fill="#d9dde2"/><path d="M20 58 H82 M138 58 H200" stroke="#f3c64d" stroke-width="6" stroke-linecap="round"/></svg>',
    "stop": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="83,14 137,14 176,53 176,107 137,146 83,146 44,107 44,53" fill="#c7312f" stroke="#981f1d" stroke-width="2"/><polygon points="85,19 135,19 171,55 171,105 135,141 85,141 49,105 49,55" fill="none" stroke="#fff" stroke-width="3"/><text x="110" y="93" text-anchor="middle" fill="#fff" font-size="35" font-weight="900" font-family="Arial, sans-serif">STOP</text></svg>',
    "yield": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="30,11 190,11 110,150" fill="#c7312f" stroke="#981f1d" stroke-width="2" stroke-linejoin="round"/><polygon points="37,15 183,15 110,142" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/><polygon points="50,23 170,23 110,127" fill="#fff"/><text x="110" y="66" text-anchor="middle" fill="#c7312f" font-size="25" font-weight="900" font-family="Arial, sans-serif">YIELD</text></svg>',
    "do-not-enter": '<svg viewBox="0 0 220 160" aria-hidden="true"><circle cx="110" cy="80" r="62" fill="#c7312f"/><rect x="54" y="69" width="112" height="22" rx="3" fill="#fff"/><text x="110" y="57" text-anchor="middle" fill="#fff" font-size="18" font-weight="900" font-family="Arial, sans-serif">DO NOT</text><text x="110" y="119" text-anchor="middle" fill="#fff" font-size="18" font-weight="900" font-family="Arial, sans-serif">ENTER</text></svg>',
    "wrong-way": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="40" y="42" width="140" height="76" rx="5" fill="#c7312f" stroke="#981f1d" stroke-width="5"/><text x="110" y="74" text-anchor="middle" fill="#fff" font-size="26" font-weight="900" font-family="Arial, sans-serif">WRONG</text><text x="110" y="104" text-anchor="middle" fill="#fff" font-size="26" font-weight="900" font-family="Arial, sans-serif">WAY</text></svg>',
    "no-u-turn": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="38" y="20" width="144" height="120" rx="8" fill="#fff" stroke="#222" stroke-width="4"/><path d="M140 112 V76 C140 38 90 38 90 76 V89" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/><path d="M74 82 L90 108 L106 82 Z" fill="#111"/><circle cx="110" cy="80" r="58" fill="none" stroke="#c7312f" stroke-width="11"/><line x1="69" y1="39" x2="151" y2="121" stroke="#c7312f" stroke-width="11"/></svg>',
    "four-way-stop": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="88,8 132,8 165,41 165,85 132,118 88,118 55,85 55,41" fill="#c7312f" stroke="#c7312f" stroke-width="5"/><polygon points="89,11 131,11 162,42 162,84 131,115 89,115 58,84 58,42" fill="none" stroke="#fff" stroke-width="2"/><text x="110" y="73" text-anchor="middle" fill="#fff" font-size="31" font-weight="900" font-family="Arial, sans-serif">STOP</text><rect x="67" y="126" width="86" height="28" rx="3" fill="#c7312f"/><rect x="69" y="128" width="82" height="24" rx="2" fill="none" stroke="#fff" stroke-width="1.5"/><text x="110" y="145" text-anchor="middle" fill="#fff" font-size="14" font-weight="900" font-family="Arial, sans-serif">ALL WAY</text></svg>',
    "no-right-turn": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="38" y="20" width="144" height="120" rx="8" fill="#fff" stroke="#222" stroke-width="4"/><path d="M88 112 V80 Q88 62 106 62 H140" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/><path d="M134 46 L160 62 L134 78 Z" fill="#111"/><circle cx="110" cy="80" r="58" fill="none" stroke="#c7312f" stroke-width="11"/><line x1="69" y1="39" x2="151" y2="121" stroke="#c7312f" stroke-width="11"/></svg>',
    "no-left-turn": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="38" y="20" width="144" height="120" rx="8" fill="#fff" stroke="#222" stroke-width="4"/><path d="M132 112 V80 Q132 62 114 62 H80" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/><path d="M86 46 L60 62 L86 78 Z" fill="#111"/><circle cx="110" cy="80" r="58" fill="none" stroke="#c7312f" stroke-width="11"/><line x1="69" y1="39" x2="151" y2="121" stroke="#c7312f" stroke-width="11"/></svg>',
    "no-turn-on-red": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="63" y="15" width="94" height="130" rx="4" fill="#fff" stroke="#222" stroke-width="4"/><g text-anchor="middle" fill="#111" font-weight="900" font-family="Arial, sans-serif"><text x="110" y="44" font-size="24">NO</text><text x="110" y="68" font-size="20">TURN</text><text x="110" y="91" font-size="17">ON RED</text></g><circle cx="110" cy="118" r="13" fill="#c7312f"/></svg>',
    "keep-right": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="58" y="14" width="104" height="132" rx="5" fill="#fff" stroke="#222" stroke-width="4"/><path d="M70 34 H104 C103 49 98 83 88 90 C78 95 71 59 70 34 Z" fill="#111"/><path d="M106 133 V125 C106 106 122 100 128 82 C131 73 132 63 132 52" fill="none" stroke="#111" stroke-width="17"/><path d="M132 26 L154 61 L140 56 H125 L110 61 Z" fill="#111" stroke-linejoin="round"/></svg>',
    "one-way": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="12" y="47" width="196" height="66" rx="6" fill="#111"/><rect x="15" y="50" width="190" height="60" rx="4" fill="none" stroke="#fff" stroke-width="2"/><path d="M28 65 H150 V56 L194 80 L150 104 V95 H28 Z" fill="#fff"/><text x="89" y="87" text-anchor="middle" fill="#111" font-size="21" font-weight="900" font-family="Arial, sans-serif">ONE WAY</text></svg>',
    "right-turn-only": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="44" y="18" width="132" height="124" rx="6" fill="#fff" stroke="#222" stroke-width="4"/><path d="M89 104 V72 Q89 49 112 49 H143" fill="none" stroke="#111" stroke-width="13" stroke-linecap="round"/><path d="M136 32 L160 49 L136 66 Z" fill="#111"/><text x="110" y="130" text-anchor="middle" fill="#111" font-size="23" font-weight="900" font-family="Arial, sans-serif">ONLY</text></svg>',
    "speed-limit": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="66" y="16" width="88" height="128" rx="4" fill="#fff" stroke="#222" stroke-width="4"/><text x="110" y="48" text-anchor="middle" fill="#111" font-size="17" font-weight="900" font-family="Arial, sans-serif">SPEED</text><text x="110" y="68" text-anchor="middle" fill="#111" font-size="17" font-weight="900" font-family="Arial, sans-serif">LIMIT</text><text x="110" y="118" text-anchor="middle" fill="#111" font-size="48" font-weight="900" font-family="Arial, sans-serif">35</text></svg>',
    "school-crossing": f'<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,12 190,54 172,142 48,142 30,54" fill="{SCHOOL_WARNING_GREEN}" stroke="#222" stroke-width="5"/><circle cx="84" cy="55" r="9" fill="#111"/><circle cx="130" cy="53" r="9" fill="#111"/><path d="M82 68 l-18 38 M82 68 l24 18 M130 66 l-18 42 M130 66 l26 18" stroke="#111" stroke-width="8" stroke-linecap="round"/><path d="M92 108 h56" stroke="#111" stroke-width="8" stroke-linecap="round"/></svg>',
    "pedestrian-crossing": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><circle cx="112" cy="50" r="10" fill="#111"/><path d="M108 65 l-20 32 M109 66 l28 22 M92 98 l-8 16 M100 96 l27 20" stroke="#111" stroke-width="9" stroke-linecap="round"/></svg>',
    "merge": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M131 110 C116 95 111 81 110 61" fill="none" stroke="#111" stroke-width="11"/><path d="M110 37 L130 64 L117 60 V116 H103 V60 L90 64 Z" fill="#111"/></svg>',
    "lane-ends": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M87 117 V43 M132 117 V88 L118 67 V43" stroke="#111" stroke-width="10" fill="none"/><path d="M110 116 V83" fill="none" stroke="#111" stroke-width="4" stroke-dasharray="6 4"/></svg>',
    "slippery": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M84 65 L92 43 H128 L136 65 L141 72 V88 H79 V72 Z" fill="#111"/><path d="M96 49 H124 L128 62 H92 Z" fill="#f6d54a"/><path d="M84 85 V94 M136 85 V94" stroke="#111" stroke-width="8"/><path d="M89 96 C71 104 108 106 88 116 L97 124 M123 96 C105 104 142 106 122 116 L131 124" fill="none" stroke="#111" stroke-width="5" stroke-linecap="round"/></svg>',
    "railroad": '<svg viewBox="0 0 220 160" aria-hidden="true"><circle cx="110" cy="80" r="64" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M88 48 L132 112 M132 48 L88 112" stroke="#111" stroke-width="9" stroke-linecap="round"/><text x="63" y="91" text-anchor="middle" fill="#111" font-size="31" font-weight="900" font-family="Arial, sans-serif">R</text><text x="157" y="91" text-anchor="middle" fill="#111" font-size="31" font-weight="900" font-family="Arial, sans-serif">R</text></svg>',
    "work-zone": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f59e2e" stroke="#222" stroke-width="5"/><circle cx="103" cy="48" r="9" fill="#111"/><path d="M96 60 L87 83 L79 105 M87 83 L100 91 L100 105 M97 61 L113 69 L124 70 M94 70 L107 80 L131 82" fill="none" stroke="#111" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M116 56 L143 105" stroke="#111" stroke-width="4" stroke-linecap="round"/><path d="M136 99 L147 96 L150 108 Q142 113 137 108 Z M111 108 Q120 96 128 100 Q134 101 139 108 Z" fill="#111"/></svg>',
    "signal-ahead": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><rect x="88" y="36" width="44" height="88" rx="8" fill="#222"/><circle cx="110" cy="58" r="11" fill="#e53935"/><circle cx="110" cy="82" r="11" fill="#f4c430"/><circle cx="110" cy="106" r="11" fill="#22a35a"/></svg>',
    "divided-highway": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M99 43 H121 C121 63 117 76 110 76 C103 76 99 63 99 43 Z" fill="#111"/><g><path d="M81 57 V65 C81 80 96 88 96 105 V114" stroke="#111" stroke-width="10" fill="none"/><polygon points="96,127 82,109 110,109" fill="#111"/></g><g><path d="M124 115 V105 C124 88 139 80 139 65 V57" stroke="#111" stroke-width="10" fill="none"/><polygon points="139,45 125,63 153,63" fill="#111"/></g></svg>',
    "divided-highway-ends": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M99 117 H121 C121 97 117 84 110 84 C103 84 99 97 99 117 Z" fill="#111"/><g><path d="M96 45 V55 C96 72 81 80 81 95 V103" stroke="#111" stroke-width="10" fill="none"/><polygon points="81,115 67,97 95,97" fill="#111"/></g><g><path d="M139 103 V95 C139 80 124 72 124 55 V46" stroke="#111" stroke-width="10" fill="none"/><polygon points="124,33 110,51 138,51" fill="#111"/></g></svg>',
    "hill-ahead": (
        '<svg viewBox="0 0 220 160" aria-hidden="true">'
        '<polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/>'
        '<path d="M74 108 L147 70 V108 Z" fill="#111"/>'
        '<g transform="translate(110 84) rotate(-27)" fill="#111">'
        '<path d="M-12 -36 H32 V-11 H-12 Z M-40 -16 L-32 -30 H-16 V-14 H29 V-7 H-40 Z"/>'
        '<circle cx="-30" cy="-8" r="6"/><circle cx="21" cy="-8" r="6"/>'
        '</g></svg>'
    ),
    "no-passing": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="69" y="13" width="82" height="134" rx="3" fill="#fff" stroke="#222" stroke-width="4"/><text x="110" y="51" text-anchor="middle" fill="#111" font-size="24" font-weight="900" font-family="Arial, sans-serif">DO</text><text x="110" y="91" text-anchor="middle" fill="#111" font-size="24" font-weight="900" font-family="Arial, sans-serif">NOT</text><text x="110" y="131" text-anchor="middle" fill="#111" font-size="24" font-weight="900" font-family="Arial, sans-serif">PASS</text></svg>',
    "roundabout": f'<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/>{ROUNDABOUT_SYMBOL}</svg>',
    "hospital": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="48" y="26" width="124" height="108" rx="8" fill="#0f5fa8"/><text x="110" y="108" text-anchor="middle" fill="#fff" font-size="76" font-weight="900" font-family="Arial, sans-serif">H</text></svg>',
    "hospital-right": '<svg viewBox="0 0 220 160" aria-hidden="true"><rect x="38" y="24" width="144" height="112" rx="8" fill="#0f5fa8"/><text x="82" y="105" text-anchor="middle" fill="#fff" font-size="68" font-weight="900" font-family="Arial, sans-serif">H</text><path d="M116 80 h38" stroke="#fff" stroke-width="11" stroke-linecap="round"/><path d="M146 58 174 80 146 102z" fill="#fff"/></svg>',
    "deer-crossing": (
        '<svg viewBox="0 0 220 160" aria-hidden="true">'
        '<polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/>'
        '<g transform="translate(13 10) scale(.88)">'
        '<path d="M80 56 L88 51 L94 51 L99 47 L98 55 C100 62 97 68 105 74 C114 80 122 79 132 81 '
        'C136 81 138 84 140 84 L146 78 L143 88 C145 93 140 96 140 99 L146 109 L145 114 L140 113 '
        'L140 109 L134 102 L128 97 L129 104 L135 110 L133 114 L128 110 L121 101 L118 94 C111 94 104 92 99 89 '
        'L90 84 L84 88 L91 96 L88 100 L80 92 L78 85 L85 79 L79 79 L79 83 L83 89 L80 92 L74 83 L75 76 '
        'L87 74 C92 68 88 63 89 59 L83 60 Z" fill="#111"/>'
        '<path d="M93 53 Q90 46 92 37 M91 45 L86 42 M92 42 L96 39 M96 52 Q101 46 101 40 M100 46 L105 43" '
        'fill="none" stroke="#111" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></g></svg>'
    ),
    "curve": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M103 124 V103 Q103 76 127 65 L137 60" fill="none" stroke="#111" stroke-width="12"/><path d="M126 51 L149 54 L138 74 Z" fill="#111"/></svg>',
    "winding-road": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M110 128 C68 109 151 92 105 74 C67 59 132 48 112 34" fill="none" stroke="#111" stroke-width="11" stroke-linecap="round"/><path d="M97 43 l14-20 16 18z" fill="#111"/></svg>',
    "crossroad": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M110 125 V36 M68 80 H152" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/></svg>',
    "side-road": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M104 121 V39 M104 80 H145" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/></svg>',
    "t-intersection": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M110 125 V65 M73 65 H147" fill="none" stroke="#111" stroke-width="12" stroke-linecap="round"/></svg>',
    "two-way-traffic": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M92 53 V105 M128 107 V55" fill="none" stroke="#111" stroke-width="10"/><path d="M92 122 L77 100 H107 Z M128 38 L143 60 H113 Z" fill="#111"/></svg>',
    "stop-ahead": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><path d="M110 25 L137 52 H118 V64 H102 V52 H83 Z" fill="#111"/><polygon points="98,74 122,74 137,89 137,111 122,126 98,126 83,111 83,89" fill="#c7312f" stroke="#fff" stroke-width="2"/></svg>',
    "bicycle-crossing": '<svg viewBox="0 0 220 160" aria-hidden="true"><polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/><circle cx="82" cy="87" r="15" fill="none" stroke="#111" stroke-width="5"/><circle cx="138" cy="87" r="15" fill="none" stroke="#111" stroke-width="5"/><path d="M82 87 L97 63 L111 87 H138 L126 69 L111 87 M94 69 H126 L123 57 M119 57 H134 M97 63 L91 52 H101" fill="none" stroke="#111" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
}


def esc(value):
    return html.escape(str(value), quote=True)


def url_for(path):
    return SITE["url"].rstrip("/") + path


def href_for(path):
    if path == "/":
        return "index.html"
    return path.lstrip("/")


def is_external_url(path):
    return str(path).startswith(("http://", "https://"))


def road_sign_image_records():
    records = {}
    for group in TOOL_BY_SLUG[ROAD_SIGN_PICTURE_SLUG]["signLibrary"]["groups"]:
        for sign in group["signs"]:
            if sign["image"] not in SIGN_SVGS:
                raise ValueError(f"Missing road sign artwork: {sign['image']}")
            records.setdefault(sign["image"], sign)
    return list(records.values())


def road_sign_image_path(key):
    if key not in SIGN_SVGS:
        raise ValueError(f"Missing road sign artwork: {key}")
    return f"assets/road-signs/{key}-road-sign.svg"


def render_road_sign_image(key, label, lazy=True):
    loading = ' loading="lazy"' if lazy else ""
    return (
        f'<img src="{esc(road_sign_image_path(key))}" alt="{esc(label)} road sign" '
        f'width="220" height="160" decoding="async"{loading}>'
    )


def write_road_sign_images(output=None):
    output = output or write
    for sign in road_sign_image_records():
        root = ElementTree.fromstring(SIGN_SVGS[sign["image"]])
        root.attrib.pop("aria-hidden", None)
        root.set("xmlns", "http://www.w3.org/2000/svg")
        root.set("width", "220")
        root.set("height", "160")
        title = ElementTree.Element("title")
        title.text = f"{sign['title']} road sign"
        root.insert(0, title)
        output(road_sign_image_path(sign["image"]), ElementTree.tostring(root, encoding="unicode") + "\n")


def road_sign_materials():
    return json.loads((ROOT / "content/road_sign_lessons.json").read_text(), object_pairs_hook=reject_duplicate_json_keys)


def render_material_review():
    material = road_sign_materials()
    sources = "".join(f'<li><a href="{esc(s["url"])}">{esc(s["label"])}</a></li>' for s in material["sources"])
    followup = material["artFollowup"]
    figures = " and ".join(f'<a href="{esc(figure["url"])}">{esc(figure["label"])}</a>' for figure in followup["figures"])
    control = material["controlArtCheck"]
    direction = material["directionArtCheck"]
    animal = material["animalArtCheck"]
    return f'''<section class="material-review" id="material-review">
  <h2>Material check: {esc(material["checkedOn"])}</h2>
  <p>{esc(material["scope"])}</p><p>{esc(material["corrections"])}</p>
  <p>{esc(material["responsibility"])}</p><ul>{sources}</ul>
  <p><strong>{esc(followup["date"])}:</strong> {esc(followup["change"])} {figures}.</p>
  <p><strong>{esc(control["date"])}:</strong> {esc(control["change"])} <a href="{esc(control["url"])}">{esc(control["label"])}</a>.</p>
  <p><strong>{esc(direction["date"])}:</strong> {esc(direction["change"])} <a href="{esc(direction["url"])}">{esc(direction["label"])}</a>.</p>
  <p><strong>{esc(animal["date"])}:</strong> {esc(animal["change"])} <a href="{esc(animal["url"])}">{esc(animal["label"])}</a>.</p>
</section>'''


def render_material_links():
    links = "".join(f'<li><a href="road-sign-learning-loop.html#lesson-{esc(x["id"])}">{esc(x["title"])}</a></li>' for x in road_sign_materials()["lessons"])
    links += '<li><a href="road-sign-learning-loop.html#direction-sign-comparison">Compare ONE WAY and KEEP RIGHT</a></li>'
    links += '<li><a href="road-sign-learning-loop.html#deer-warning-decisions">Decide what to do at a Deer Crossing sign</a></li>'
    return f'<section class="content-section"><h2>Understand the distinctions behind a missed sign</h2><ul class="material-links">{links}</ul></section>'


def speed_sign_comparison_link():
    return '<a href="road-sign-learning-loop.html#speed-sign-comparison">Compare posted and advisory speeds with pictures</a>'


def render_contrast_practice_links(return_page):
    links = []
    for lesson in road_sign_materials()["lessons"]:
        query = urlencode({"concept": lesson["id"], "return": return_page})
        label = lesson["title"].split(":", 1)[0]
        links.append(f'<li><a href="road-sign-learning-loop.html?{esc(query)}">{esc(label)}</a></li>')
    sheet = "" if return_page == f"{ROAD_SIGN_CHEAT_SHEET_SLUG}.html" else f"{ROAD_SIGN_CHEAT_SHEET_SLUG}.html"
    links.append(f'<li><a href="{sheet}#advance-control">Stop Ahead, Signal Ahead or STOP?</a></li>')
    links.append(f'<li><a href="{sheet}#traction-check">Slippery When Wet or Winding Road?</a></li>')
    curves_href = sheet + "#curve-warning-check"
    return f'''<section class="content-section" aria-labelledby="contrast-practice-heading">
  <h2 id="contrast-practice-heading">Compare signs that look alike</h2>
  <p>Choose the signs you mix up and check how each picture changes the driver's decision.</p>
  <ul class="material-links">{"".join(links)}</ul>
  <p>{speed_sign_comparison_link()}</p>
  <p><a href="{esc(curves_href)}">Compare curve warnings</a></p>
  <p><a href="{ROAD_SIGN_SHAPES_SLUG}.html#intersection-warning-check">Compare intersection warnings</a></p>
  <p><a href="{ROAD_SIGN_PICTURE_SLUG}.html#roundabout-entry-case">Try the roundabout entry case</a></p>
  <p><a href="road-sign-shapes-and-colors-finder.html#school-crossing-location">Compare school crossing plaques with pictures</a></p>
</section>'''


def render_picture_review_return():
    return ('<p data-picture-review-return hidden><a class="info-card-link" '
            'href="road-signs-practice-test.html#practice">Retry saved questions in this round</a></p>')


# Use the same destinations on the reference cards and in saved-question review.
SIGN_LESSONS = {
    sign: (page + ".html#" + anchor, label)
    for signs, page, anchor, label in [
        (("stop-ahead", "signal-ahead"), ROAD_SIGN_CHEAT_SHEET_SLUG, "advance-control", "Where do you stop?"),
        (("slippery",), ROAD_SIGN_CHEAT_SHEET_SLUG, "traction-check", "Skid marks or bends?"),
        (("curve", "winding-road"), ROAD_SIGN_CHEAT_SHEET_SLUG, "curve-warning-check", "Trace the bends"),
        (("stop", "yield"), ROAD_SIGN_LEARNING_LOOP_SLUG, "lesson-stop-yield", "When is a stop required?"),
        (("do-not-enter", "wrong-way"), ROAD_SIGN_LEARNING_LOOP_SLUG, "lesson-do-not-enter-wrong-way", "Before or after entry?"),
        (("merge", "lane-ends"), ROAD_SIGN_LEARNING_LOOP_SLUG, "lesson-merge-lane-ends", "Which lane continues?"),
        (("speed-limit",), ROAD_SIGN_LEARNING_LOOP_SLUG, "speed-sign-comparison", "Limit or advice?"),
        (("keep-right", "one-way"), ROAD_SIGN_LEARNING_LOOP_SLUG, "direction-sign-comparison", "Read the arrow"),
        (("deer-crossing",), ROAD_SIGN_LEARNING_LOOP_SLUG, "deer-warning-decisions", "After the first deer"),
        (("school-crossing", "pedestrian-crossing"), ROAD_SIGN_SHAPES_SLUG, "crossing-shape-check", "Compare crossings"),
        (("side-road", "crossroad", "t-intersection"), ROAD_SIGN_SHAPES_SLUG, "intersection-warning-check", "Trace the junction"),
        (("railroad",), ROAD_SIGN_SHAPES_SLUG, "railroad-crossing-check", "Ahead or at the tracks?"),
        (("no-passing",), ROAD_SIGN_SHAPES_SLUG, "passing-sign-check", "Rectangle or pennant?"),
        (("divided-highway",), ROAD_SIGN_SHAPES_SLUG, "divided-highway-check", "Where is the median?"),
        (("roundabout",), ROAD_SIGN_PICTURE_SLUG, "roundabout-entry-case", "Who enters first?"),
    ]
    for sign in signs
}


def render_decision_checks():
    manual = "https://www.pa.gov/agencies/dmv/driver-services/pennsylvania-drivers-manual/online-drivers-manual/"
    def check(anchor, title, images, cue, prompt, choices, change, response, source, section):
        pictures = "".join(
            f'<div>{render_road_sign_image(key, label + ". " + ROAD_SIGN_RECALL_CUES[key].rstrip("."), lazy=False)}<b>{label}</b></div>'
            for label, key in zip("ABC", images)
        )
        options = "".join(
            f'<details name="{anchor}-choice"><summary>{esc(choice)}</summary>'
            f'<p><strong>{"Correct." if correct else "Try again."}</strong> {esc(why)}</p></details>'
            for choice, correct, why in choices
        )
        return f"""<section class="content-section shape-crossing-drill decision-check" id="{anchor}" aria-labelledby="{anchor}-title">
  <h2 id="{anchor}-title">{esc(title)}</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-trio">{pictures}</div>
      <figcaption>{esc(cue)}</figcaption>
    </figure>
    <div>
      <h3>{esc(prompt)}</h3>
      <div class="decision-options">{options}</div>
      <details class="contrast-transfer"><summary>{esc(change)}</summary><p>{esc(response)}</p></details>
      {render_picture_review_return()}
      <p class="contrast-source">PennDOT · <a href="{manual}signs">Road signs</a> · <a href="{manual}{source}">{esc(section)}</a></p>
    </div>
  </div>
</section>"""

    return check(
        "advance-control", "Which sign tells you where to stop?",
        ("stop-ahead", "signal-ahead", "stop"),
        "Look at the outer shape first. A red symbol can be part of a yellow warning.",
        "You pass A before a hill. Beyond it, C stands beside a stop line. The road is empty. Choose your move.",
        [
            ("Stop at A, then roll past C.", False, "The arrow above the octagon warns of a stop farther ahead. An early stop cannot replace the stop at the intersection."),
            ("Slow at A and stop before the line at C.", True, "The hill can hide a queue. Approach ready to stop sooner for traffic, then make your own full stop at the line and yield before entering."),
            ("Wait until C is visible to start slowing.", False, "The sign may come into view too late to stop safely. The warning gives you time to slow before you can see the line."),
        ],
        "Now B replaces A. Beyond the hill the light is green, but cars are still stopped. Can you keep going?",
        "Slow and stop behind the queue. The three painted lights warn of a signal without telling you its current color. Even a live green light cannot clear the cars in your path.",
        "signals", "Traffic signals",
    ) + check(
        "traction-check", "Do the lines show the road or the tires?",
        ("winding-road", "slippery", "curve"),
        "Start at the ends of the lines. Look for an arrowhead or a pair of tracks behind a car.",
        "Rain starts on a straight bridge. Which sign warns of reduced grip here?",
        [
            ("A · The line bends several times.", False, "One arrow traces a series of curves. Its bends describe the road layout. Look for the picture that explains a loss of grip even on a straight road."),
            ("C · The arrow turns sharply to one side.", False, "The single bend warns of a curve. The arrow shows where the road goes, without telling you whether the tires may slide."),
            ("B · Two trails follow the car.", True, "The trails show tires slipping. Reduce speed, leave more space and avoid sudden braking or acceleration on the wet surface."),
        ],
        "You see A just beyond the bridge. If the road dries out, can you ignore A?",
        "The pavement may have dried, but the curves remain. Slow before the first bend and look through it for the next one. With C alone, the picture describes just one bend.",
        "everyday-driving-skills/negotiating-curves", "Negotiating curves",
    )


def render_curve_warning_check():
    reverse = (
        '<svg viewBox="0 0 220 160" aria-hidden="true">'
        '<polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/>'
        '<path d="M104 124 C104 108 128 99 128 81 C128 65 116 58 105 47" fill="none" stroke="#111" stroke-width="12"/>'
        '<path d="M92 54 L99 35 L120 40 Z" fill="#111"/></svg>'
    )
    focus = urlencode({"mode": "road-signs-core", "focus": "Alignment warning signs"})
    return f'''<section class="content-section shape-crossing-drill" id="curve-warning-check" aria-labelledby="curve-warning-heading">
  <h2 id="curve-warning-heading">One curve, reverse curves, or a winding road?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-trio">
        <div>{render_road_sign_image("curve", "A: yellow diamond with a single right-bending arrow", lazy=False)}<b>A</b></div>
        <div><span role="img" aria-label="B: yellow diamond with an arrow curving right, then left">{reverse}</span><b>B</b></div>
        <div>{render_road_sign_image("winding-road", "C: yellow diamond with an arrow showing several bends", lazy=False)}<b>C</b></div>
      </div>
      <figcaption><strong>A:</strong> Curve (W1-2). <strong>B:</strong> Reverse Curve (W1-4). <strong>C:</strong> Winding Road (W1-5). Read the arrow from its tail toward its point.</figcaption>
    </figure>
    <div>
      <details class="contrast-transfer">
        <summary>On sign B, the arrow tip points left. Which way does the road bend first?</summary>
        <p>It bends <strong>right first, then left</strong>. The tip shows the direction after the second bend. Sign A warns of one bend ahead; sign C warns of a series, so be ready for more bends after the first one.</p>
      </details>
      <details class="contrast-transfer">
        <summary>The road is wet and you see a winding-road sign. When should you reduce speed?</summary>
        <p><strong>Slow before the first bend and stay in your lane.</strong> Adjust for traction and visibility before the next bend too. Do not wait until you are already turning to find out whether your approach speed was safe.</p>
      </details>
      <p><a class="info-card-link" href="road-signs-practice-test.html?{esc(focus)}#practice">Practice curve warning signs</a></p>
      {render_picture_review_return()}
      <p class="contrast-source">Sources: <a href="https://mutcd.fhwa.dot.gov/kno-shs_2024-release-status/index.htm">FHWA sign designations W1-2, W1-4 and W1-5</a>; <a href="https://www.pa.gov/agencies/dmv/driver-services/pennsylvania-drivers-manual/online-drivers-manual/signs">PennDOT warning signs</a> and <a href="https://www.pa.gov/agencies/dmv/driver-services/pennsylvania-drivers-manual/online-drivers-manual/everyday-driving-skills/negotiating-curves">PennDOT guidance on driving through curves</a>.</p>
    </div>
  </div>
</section>'''


def render_speed_sign_comparison():
    posted = road_sign_image_path("speed-limit")
    return f'''<section class="contrast-lessons speed-sign-lesson" id="speed-sign-comparison" aria-labelledby="speed-sign-comparison-heading">
  <h2 id="speed-sign-comparison-heading">Speed limit vs. advisory speed: the number alone is not enough</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <img src="{esc(posted)}" width="220" height="160" alt="White rectangular sign reading SPEED LIMIT 35">
        <span aria-hidden="true">vs.</span>
        <img src="assets/road-sign-materials/curve-with-advisory-speed.svg" width="220" height="160" alt="Yellow right-curve diamond with a separate yellow 35 MPH plaque underneath">
      </div>
      <figcaption>Both signs show 35. On the left, read the words SPEED LIMIT. On the right, read the curve warning and the separate MPH plaque together.</figcaption>
    </figure>
    <div>
      <h3>Which 35 sets the posted limit?</h3>
      <p>On an unfamiliar road you see these signs at different locations. Which sign establishes the posted maximum, and which gives advice for a specific condition ahead?</p>
      <details class="contrast-transfer">
        <summary>Check which sign sets the limit</summary>
        <p>The white sign sets the posted limit for its road segment. The yellow plaque advises a speed for the curve; it does not replace the posted limit. Neither sign means you must drive exactly 35.</p>
      </details>
      <h3>What if it is raining?</h3>
      <p>Now a white sign posts 50 on the approach, and the same yellow 35 MPH plaque appears below the curve warning. The road is wet and visibility is poor. Does either number tell you a safe speed for every condition?</p>
      <details class="contrast-transfer">
        <summary>Check what changes in rain</summary>
        <p>No. Slow before the curve and go below 35 when traction or visibility requires it. The 50 sign is not a target, and the advisory speed does not guarantee the curve is safe at 35 in rain.</p>
      </details>
    </div>
  </div>
  <p class="contrast-source">Teaching illustrations checked November 23, 2026 against <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=22">FHWA Figure 2B-3 (R2-1)</a> and <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=12">Figure 2C-2 (W1-2 and W13-1P)</a>. This comparison is separate from the scored practice above.</p>
</section>'''


def render_direction_sign_comparison():
    one_way = road_sign_image_path("one-way")
    keep_right = road_sign_image_path("keep-right")
    return f'''<section class="contrast-lessons speed-sign-lesson" id="direction-sign-comparison" aria-labelledby="direction-sign-heading">
  <h2 id="direction-sign-heading">ONE WAY vs. KEEP RIGHT: what is the arrow controlling?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <img src="{esc(one_way)}" width="220" height="160" alt="{esc(ROAD_SIGN_RECALL_CUES['one-way'])}">
        <span aria-hidden="true">vs.</span>
        <img src="{esc(keep_right)}" width="220" height="160" alt="{esc(ROAD_SIGN_RECALL_CUES['keep-right'])}">
      </div>
      <figcaption>ONE WAY governs travel along the marked roadway. The KEEP RIGHT arrow bends around an island and then points forward.</figcaption>
    </figure>
    <div>
      <h3>At the cross street</h3>
      <p>You want to turn left onto a street marked with the ONE WAY arrow shown here. Is a left turn onto that street allowed?</p>
      <details class="contrast-transfer"><summary>Check the street direction</summary><p>No. A left turn would put you against the marked direction. Choose a legal route. The arrow does not give you priority over other traffic or cancel a stop signal.</p></details>
      <h3>At the island</h3>
      <p>KEEP RIGHT sits on the nose of a traffic island. The marked lane bends right around it, then continues ahead. Does the sign require a right turn off the road?</p>
      <details class="contrast-transfer"><summary>Check which side to pass</summary><p>No. Pass to the right of the island and follow the traffic lane ahead. The arrow describes the side of the obstruction to pass, not a turn into a different street.</p></details>
      <p><a href="regulatory-traffic-signs-practice-test.html?mode=regulatory-signs-core&amp;focus=Lane+and+direction+signs#practice">Practice the lane and direction signs</a></p>
    </div>
  </div>
  <p class="contrast-source">FHWA MUTCD: <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=39">KEEP RIGHT drawing (Figure 2B-10)</a> and <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=38">KEEP RIGHT use (Section 2B.39)</a>; <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=45">ONE WAY drawing (Figure 2B-13)</a> and <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=50">ONE WAY use (Section 2B.49)</a>. Original teaching situations, not official test questions.</p>
</section>'''


def render_deer_warning_decisions():
    return f'''<section class="contrast-lessons speed-sign-lesson" id="deer-warning-decisions" aria-labelledby="deer-warning-heading">
  <h2 id="deer-warning-heading">Deer Crossing: what changes before and after you see one?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      {render_road_sign_image("deer-crossing", ROAD_SIGN_RECALL_CUES["deer-crossing"], lazy=False)}
      <figcaption>The yellow diamond warns that deer can enter unexpectedly. It can mark a stretch of road, not a particular marked crossing.</figcaption>
    </figure>
    <div>
      <h3>At the sign</h3>
      <p>At dusk, you pass this sign on a wooded road. Nothing is in your lane or on the shoulder yet. Do you need to wait until you see an animal to change how you drive?</p>
      <details class="contrast-transfer"><summary>Check the response before a crossing</summary><p>No. Reduce speed for the limited visibility and scan both roadsides. Give yourself time to react without treating the sign as a required stop.</p></details>
      <h3>After the first crossing</h3>
      <p>One deer runs across and disappears into the trees. Your lane is clear again. Should you immediately return to your previous speed?</p>
      <details class="contrast-transfer"><summary>Check the response after a crossing</summary><p>Stay slow and keep scanning: another deer may follow the first. One clear lane is not evidence that the crossing activity has ended.</p></details>
      <p><a href="road-signs-practice-test.html?mode=road-signs-core&amp;focus=sheet-warning#practice">Practice warning signs</a></p>
    </div>
  </div>
  <p class="contrast-source">Sources: <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=49">FHWA MUTCD Figure 2C-15 and Section 2C.55</a> for the warning sign; <a href="https://dmv.ny.gov/new-york-state-drivers-manual-and-practice-tests/chapter-10-special-driving-conditions">New York DMV: Special Driving Conditions</a> for the driving response. These are original practice situations, not official test questions.</p>
</section>'''


def render_contrast_lessons():
    material = road_sign_materials()
    sources = {s["id"]: s for s in material["sources"]}
    records = {s["image"]: s for s in road_sign_image_records()}
    lessons = []
    for lesson in material["lessons"]:
        pictures = '<span>vs.</span>'.join(render_road_sign_image(key, records[key]["title"], lazy=False) for key in lesson["signs"])
        source = sources[lesson["source"]]
        transfer = lesson.get("transferSign")
        if transfer:
            transfer_block = f'''<section aria-label="{esc(transfer["heading"])}">
    <h4>{esc(transfer["heading"])}</h4>
    <img src="{esc(transfer["image"])}" width="220" height="160" alt="{esc(transfer["alt"])}">
    <p>{esc(lesson["transfer"])}</p>
    <details class="contrast-transfer"><summary>{esc(transfer["answerLabel"])}</summary><p>{esc(lesson["explanation"])}</p></details>
    <p class="contrast-source"><a href="{esc(transfer["sourceUrl"])}">{esc(transfer["sourceLabel"])}</a></p>
  </section>'''
        else:
            transfer_block = f'''<details class="contrast-transfer"><summary>Explain a changed situation</summary><p>{esc(lesson["transfer"])}</p><p>{esc(lesson["explanation"])}</p></details>'''
        checks = "".join(
            f'<details class="contrast-transfer"><summary>{esc(check["question"])}</summary><p>{esc(check["answer"])}</p></details>'
            for check in lesson.get("checks", [])
        )
        lessons.append(f'''<article class="contrast-lesson" id="lesson-{esc(lesson["id"])}">
  <h3>{esc(lesson["title"])}</h3><div class="contrast-lesson-grid">
    <figure class="contrast-scene"><div class="contrast-sign-pair">{pictures}</div><figcaption>{esc(lesson["scene"])}</figcaption></figure>
    <dl class="contrast-reasoning"><dt>The distinction</dt><dd>{esc(lesson["cue"])}</dd><dt>The decision</dt><dd>{esc(lesson["decision"])}</dd></dl>
  </div>
  <div class="contrast-trap"><h4>A tempting mistake</h4><p>{esc(lesson["mistake"])}</p><h4>Why that reasoning fails</h4><p>{esc(lesson["reason"])}</p></div>
  {transfer_block}{checks}
  <p class="contrast-source">Source comparison: <a href="{esc(source["url"])}">{esc(source["label"])}</a> - {esc(lesson["sourceSections"])}. Checked {esc(material["checkedOn"])}.</p>
  <p><a hidden data-loop-start="{esc(lesson["id"])}" href="?{esc(urlencode({"concept": lesson["id"]}))}#learning-loop">Practice this distinction</a></p>
</article>''')
    return (
        '<noscript><nav class="lesson-index" aria-label="Illustrated comparisons">'
        '<a href="#lesson-stop-yield">Stop and Yield</a>'
        '<a href="#lesson-do-not-enter-wrong-way">Do Not Enter and Wrong Way</a>'
        '<a href="#lesson-merge-lane-ends">Merge and Lane Ends</a>'
        '<a href="#speed-sign-comparison">Speed limits and advisory speeds</a>'
        '<a href="#direction-sign-comparison">One Way and Keep Right</a>'
        '<a href="#deer-warning-decisions">Deer Crossing</a></nav></noscript>'
        '<section class="contrast-lessons" aria-labelledby="contrast-lessons-title"><h2 id="contrast-lessons-title">Three distinctions, with the reason behind the action</h2>'
        + "".join(lessons) + "</section>" + render_speed_sign_comparison()
        + render_direction_sign_comparison() + render_deer_warning_decisions() + render_material_review()
    )


def write_contrast_lessons(output=None):
    output = output or write
    filename = f"{ROAD_SIGN_LEARNING_LOOP_SLUG}.html"
    text = (ROOT / filename).read_text()
    start, end = "<!-- CONTRAST SCRIPT START -->", "<!-- CONTRAST SCRIPT END -->"
    before, remainder = text.split(start)
    _, after = remainder.split(end)
    src = versioned_script("assets/road-sign-learning.js")
    text = f'{before}{start}\n  <script src="{src}" defer></script>\n  {end}{after}'
    start, end = "<!-- CORE MATERIAL LESSONS START -->", "<!-- CORE MATERIAL LESSONS END -->"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Expected one bounded lesson region in the existing contrast lab")
    before, remainder = text.split(start)
    _, after = remainder.split(end)
    text = before + start + "\n" + render_contrast_lessons() + "\n" + end + after
    start, end = '<!-- CASE DATA START -->', '<!-- CASE DATA END -->'
    if start in text:
        before, rest = text.split(start, 1)
        _, after = rest.split(end, 1)
        text = before + start + '\n' + render_case_data() + '\n' + end + after
    output(filename, text)


def render_case_data():
    data = json.loads((ROOT / 'content/road_sign_cases.json').read_text(), object_pairs_hook=reject_duplicate_json_keys)
    material = road_sign_materials()
    sources = {x['id']: x for x in material['sources']}
    lessons = {x['id']: x for x in material['lessons']}
    records = {x['image']: x for x in road_sign_image_records()}
    used_signs = {key for lesson in data['lessons'] for question in [lesson['diagnosis'], *lesson['applications']] for key in question['images']}
    data['signs'] = {
        key: {
            'label': records[key]['title'],
            'clue': ROAD_SIGN_RECALL_CUES[key],
            'image': f'assets/road-signs/{key}-road-sign.svg',
        }
        for key in sorted(used_signs)
    }
    for case in data['lessons']:
        lesson = lessons[case['id']]
        case.update({key: lesson[key] for key in ['title', 'scene', 'cue', 'decision', 'reason']})
        case['sourceUrl'] = sources[lesson['source']]['url']
        case['sourceLabel'] = sources[lesson['source']]['label']
    payload = json.dumps(data).replace('<', '\\u003c')
    return f'<script type="application/json" data-loop-curriculum>{payload}</script>'


def road_sign_images_for_page(path):
    if path not in {f"/{ROAD_SIGN_PICTURE_SLUG}.html", f"/{ROAD_SIGN_CHEAT_SHEET_SLUG}.html"}:
        return []
    return [road_sign_image_path(sign["image"]) for sign in road_sign_image_records()]


def sitemap_lastmod():
    return format_lastmod(SITE["lastUpdated"])


def format_lastmod(value):
    try:
        return datetime.strptime(value, "%B %d, %Y").date().isoformat()
    except ValueError:
        return ""


def lastmod_for_path(path):
    if path == "/":
        return format_lastmod(DATA.get("home", {}).get("lastUpdated", SITE["lastUpdated"]))
    slug = path.strip("/").removesuffix(".html")
    if slug == ROAD_SIGN_LEARNING_LOOP_SLUG:
        return format_lastmod("November 24, 2026")
    if slug in TOOL_BY_SLUG:
        return format_lastmod(TOOL_BY_SLUG[slug].get("lastUpdated", SITE["lastUpdated"]))
    for hub in HUBS:
        if hub.get("slug") == slug:
            return format_lastmod(hub.get("lastUpdated", SITE["lastUpdated"]))
    for page in DATA["trustPages"]:
        if page.get("slug") == slug:
            return format_lastmod(page.get("lastUpdated", SITE["lastUpdated"]))
    return sitemap_lastmod()


def sitemap_priority(path):
    if path == "/":
        return "1.0", "daily"
    high_value = {
        "/dmv-practice.html",
        "/florida-dmv-permit-practice-test.html",
        "/florida-dmv-road-signs-practice.html",
        "/florida-class-e-knowledge-exam-tlsae.html",
        "/florida-dmv-permit-documents-checklist.html",
        "/dmv-test-day-checklist.html",
        "/dmv-permit-test-mistake-log.html",
        "/dmv-permit-test-requirements-by-state.html",
        "/dmv-permit-test-question-of-the-day.html",
        "/regulatory-traffic-signs-practice-test.html",
        "/road-signs-practice-test.html",
        "/dmv-road-signs-cheat-sheet.html",
    }
    if path in high_value:
        return "0.9", "daily"
    if path.startswith("/dmv") or "dmv-" in path or "road-sign" in path:
        return "0.8", "weekly"
    if path in {"/about.html", "/editorial-policy.html", "/privacy.html", "/accessibility.html", "/contact.html", "/disclaimer.html"}:
        return "0.4", "monthly"
    return "0.6", "weekly"


def sitemap_entry(path, lastmod, *, priority=None):
    default_priority, changefreq = sitemap_priority(path)
    priority = priority or default_priority
    lastmod_line = f"\n    <lastmod>{esc(lastmod)}</lastmod>" if lastmod else ""
    image_lines = "".join(
        f"\n    <image:image><image:loc>{esc(url_for('/' + image))}</image:loc></image:image>"
        for image in road_sign_images_for_page(path)
    )
    return (
        "  <url>\n"
        f"    <loc>{esc(url_for(path))}</loc>"
        f"{lastmod_line}\n"
        f"    <changefreq>{esc(changefreq)}</changefreq>\n"
        f"    <priority>{esc(priority)}</priority>{image_lines}\n"
        "  </url>"
    )


def render_analytics_tag():
    measurement_id = SITE.get("analytics", {}).get("ga4MeasurementId", "").strip()
    if not measurement_id.startswith("G-"):
        return ""
    escaped_id = esc(measurement_id)
    json_id = json.dumps(measurement_id)
    return f"""  <script async src="https://www.googletagmanager.com/gtag/js?id={escaped_id}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', {json_id});
  </script>"""


def render_adsense_verification_tag():
    publisher_id = SITE.get("adsenseVerification", {}).get("publisherId", "").strip()
    if not publisher_id:
        return ""
    number = publisher_id.removeprefix("ca-pub-")
    if not publisher_id.startswith("ca-pub-") or len(number) != 16 or not number.isascii() or not number.isdigit():
        raise ValueError("Invalid AdSense verification publisher ID")
    return f'  <meta name="google-adsense-account" content="{esc(publisher_id)}">\n'


def page_shell(title, description, path, body, extra_class="", structured_data=None,
               social_image=None, indexable=True, extra_head="", *, app_src="assets/app.js"):
    nav = "".join(
        f'<a href="{esc(href_for(item["href"]))}">{esc(item["label"])}</a>'
        for item in DATA["navigation"]
    )
    canonical = url_for(path)
    schemas = structured_data or page_schema(title, description, canonical)
    schema_scripts = "\n  ".join(
        f'<script type="application/ld+json">{json.dumps(item, separators=(",", ":"))}</script>'
        for item in schemas
    )
    analytics_tag = render_analytics_tag()
    analytics_block = f"{analytics_tag}\n" if analytics_tag else ""
    robots_meta = "" if indexable else '  <meta name="robots" content="noindex,follow">\n'
    adsense_verification_meta = render_adsense_verification_tag()
    social_image_url = url_for(f"/{social_image.lstrip('/')}") if social_image else ""
    social_meta = ""
    if social_image_url:
        social_meta = f"""  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{esc(SITE['name'])}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(social_image_url)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{esc(title)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(social_image_url)}">
  <meta name="twitter:image:alt" content="{esc(title)}">
"""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
{adsense_verification_meta}\
{robots_meta}\
{social_meta}\
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="assets/styles.css">
{analytics_block}\
{extra_head}\
  <script src="{esc(app_src)}" defer></script>
  {schema_scripts}
</head>
<body class="{esc(extra_class)}">
  <a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header">
    <a class="brand" href="index.html" aria-label="TestDayTools home">
      <span class="brand-mark">T</span>
      <span>{esc(SITE["name"])}</span>
    </a>
    <nav aria-label="Main navigation">{nav}</nav>
  </header>
  <main id="main">
    {body}
  </main>
  <footer class="site-footer">
    <p>{esc(SITE["disclaimer"])}</p>
    <p><a href="about.html">About</a> <a href="editorial-policy.html">Editorial Policy</a> <a href="privacy.html">Privacy</a> <a href="accessibility.html">Accessibility</a> <a href="contact.html">Contact</a> <a href="disclaimer.html">Disclaimer</a> <a href="terms.html">Terms</a></p>
  </footer>
</body>
</html>
"""


def schema(title, description, canonical, page_type="WebPage", *, resource_type=None, educational_use=None):
    base = {
        "@context": "https://schema.org",
        "@type": page_type,
        "name": title,
        "description": description,
        "url": canonical,
        "publisher": {"@type": "Organization", "name": SITE["name"]},
        "isAccessibleForFree": True
    }
    if page_type == "LearningResource":
        if resource_type:
            base["learningResourceType"] = resource_type
        if educational_use:
            base["educationalUse"] = educational_use
        base["audience"] = {"@type": "EducationalAudience", "educationalRole": "student"}
    if page_type == "WebApplication":
        base["applicationCategory"] = "EducationalApplication"
        base["operatingSystem"] = "Any"
        base["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
    return base


def breadcrumb_schema(title, canonical):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE["name"], "item": url_for("/")},
            {"@type": "ListItem", "position": 2, "name": title, "item": canonical},
        ],
    }


def page_schema(title, description, canonical, page_type="WebPage", *, resource_type=None, educational_use=None):
    return [
        schema(title, description, canonical, page_type,
               resource_type=resource_type, educational_use=educational_use),
        breadcrumb_schema(title, canonical),
    ]


def render_last_updated(value=None):
    updated = value or SITE["lastUpdated"]
    return f'<p class="last-updated">Last updated: <time>{esc(updated)}</time></p>'


def render_ad(label="future ad"):
    return f"<!-- Reserved {esc(label).lower()} slot. Real ads are intentionally disabled for the static launch. -->"


def render_sign_preview_strip(external_images=False):
    signs = []
    for key, label in [("stop", "Stop"), ("yield", "Yield"), ("merge", "Merge")]:
        svg = SIGN_SVGS.get(key, "")
        if svg:
            if external_images:
                signs.append(f'<div class="preview-sign">{render_road_sign_image(key, label, lazy=False)}</div>')
            else:
                signs.append(f'<div class="preview-sign" role="img" aria-label="{esc(label)} road sign">{svg}</div>')
    return f'<div class="hero-sign-strip" aria-label="Road sign practice preview">{"".join(signs)}</div>'


def render_mini_sign_drill():
    items = [
        {
            "image": "stop",
            "alt": "Stop sign",
            "prompt": "What is the required action?",
            "choices": ["Slow and continue", "Stop completely, then yield", "Only stop for trucks"],
            "answer": 1,
            "focus": "Regulatory signs",
            "explanation": "Stop signs require a complete stop before you yield and move when safe.",
        },
        {
            "image": "yield",
            "alt": "Yield sign",
            "prompt": "What does this sign ask you to do?",
            "choices": ["Give right of way when needed", "Stop every time", "Speed up to merge"],
            "answer": 0,
            "focus": "Regulatory signs",
            "explanation": "Yield means slow down and let traffic or pedestrians go first when they have priority.",
        },
        {
            "image": "do-not-enter",
            "alt": "Do not enter sign",
            "prompt": "What should you avoid?",
            "choices": ["Changing lanes", "Entering this road or ramp", "Parking near a curb"],
            "answer": 1,
            "focus": "Regulatory signs",
            "explanation": "Do Not Enter tells you not to drive into that roadway, ramp, or direction.",
        },
        {
            "image": "speed-limit",
            "alt": "Speed limit sign",
            "prompt": "What does this sign set?",
            "choices": ["Suggested speed", "Legal maximum speed", "Minimum passing speed"],
            "answer": 1,
            "focus": "Speed signs",
            "explanation": "A speed limit sign states the legal maximum speed under normal conditions.",
        },
    ]
    cards = []
    for index, item in enumerate(items):
        svg = SIGN_SVGS.get(item["image"], "")
        choices = "".join(
            f'<button type="button" data-mini-choice="{choice_index}">{esc(choice)}</button>'
            for choice_index, choice in enumerate(item["choices"])
        )
        cards.append(f"""<article class="mini-question" data-mini-question data-mini-answer="{item["answer"]}" data-mini-focus="{esc(item["focus"])}" data-mini-explanation="{esc(item["explanation"])}">
  <div class="mini-sign" role="img" aria-label="{esc(item["alt"])}">{svg}</div>
  <div>
    <span>Question {index + 1} of {len(items)}</span>
    <strong tabindex="-1" data-mini-prompt>{esc(item["prompt"])}</strong>
    <div class="mini-choices">{choices}</div>
  </div>
</article>""")
    return f"""<div class="mini-sign-drill" data-mini-sign-drill>
  <div class="mini-drill-head">
    <span>Quick diagnostic</span>
    <strong data-mini-drill-score>0/{len(items)}</strong>
  </div>
  <div class="mini-question-stage">{"".join(cards)}</div>
  <p class="mini-drill-feedback" data-mini-drill-feedback role="status">Choose the driver's action.</p>
  <div class="mini-drill-actions">
    <button type="button" data-mini-drill-next disabled>Next sign</button>
    <a href="road-signs-practice-test.html?mode=road-signs-core#practice" data-mini-drill-focus-link>Full road signs test</a>
    <a href="road-sign-learning-loop.html#speed-sign-comparison" data-mini-drill-speed-link hidden>Compare posted and advisory speeds</a>
  </div>
</div>"""


def find_state_sign_href(state_label):
    state_key = state_label.lower()
    for tool in DATA["tools"]:
        title = tool.get("title", "").lower()
        slug = tool.get("slug", "")
        if state_key in title and "road-signs-practice" in slug:
            return f"{slug}.html"
    return "road-signs-practice-test.html"


def resolve_internal_href(value):
    href = str(value or "")
    path = href
    suffix = ""
    for separator in ("?", "#"):
        if separator in path:
            path, remainder = path.split(separator, 1)
            suffix = f"{separator}{remainder}"
            break
    if not path.endswith(".html"):
        return href
    slug = path.removesuffix(".html")
    tool = TOOL_BY_SLUG.get(slug)
    if not tool or tool.get("indexable") is not False:
        return href
    replacement = tool.get("replacementSlug")
    return f"{replacement}.html{suffix}" if replacement else href


def get_dmv_checklist_states():
    checklist = TOOL_BY_SLUG.get("dmv-test-day-checklist", {})
    states = checklist.get("toolWidget", {}).get("states", [])
    return [
        {**state, "permitUrl": resolve_internal_href(state.get("permitUrl", "dmv-practice.html"))}
        for state in states
    ]


def find_dmv_state_by_label(state_label):
    state_key = state_label.lower()
    for state in get_dmv_checklist_states():
        if state.get("label", "").lower() == state_key:
            return state
    return None


def find_dmv_state_for_tool(tool):
    if tool.get("category") != "DMV" or tool.get("slug") == "dmv-test-day-checklist":
        return None
    slug = tool.get("slug", "").lower()
    title = tool.get("title", "").lower()
    for state in get_dmv_checklist_states():
        label = state.get("label", "").lower()
        value = state.get("value", "").lower()
        label_slug = label.replace(" ", "-")
        if value in slug or label_slug in slug or label in title:
            return state
    return None


def find_dmv_permit_tool_for_state(state):
    state_label = state.get("label", "").lower()
    state_value = state.get("value", "").lower()
    for tool in DATA["tools"]:
        slug = tool.get("slug", "").lower()
        title = tool.get("title", "").lower()
        if tool.get("category") != "DMV":
            continue
        if "permit-practice-test" not in slug and "mvc-permit-practice-test" not in slug:
            continue
        if state_value in slug or state_label in title:
            return tool
    return None


def dmv_mixed_practice(state, permit=None):
    permit = permit or find_dmv_permit_tool_for_state(state) or {}
    if not permit.get("indexable", True):
        return {}
    mode = next((item for item in permit.get("quizModes", []) if item["id"] == "mock"), None)
    if not mode:
        return {}
    page = f'{permit["slug"]}.html'
    total = len(quiz_questions(mode["quiz"], mode))
    if not total:
        return {}
    pass_score = mode.get("passScore") or mode.get("pass_score") or max(total - 2, 1)
    return {
        "page": page,
        "href": f"{page}?mode=mock#practice",
        "target": f"{pass_score} of {total} in the full mixed set",
        "total": total,
        "correct": pass_score,
    }


def detail_by_label(tool, labels):
    wanted = {label.lower() for label in labels}
    for item in tool.get("examDetails", {}).get("items", []):
        if item.get("label", "").lower() in wanted:
            return item
    for item in tool.get("quickFacts", []):
        if item.get("label", "").lower() in wanted:
            return item
    return {}


def dmv_requirement_records():
    records = []
    for state in get_dmv_checklist_states():
        tool = find_dmv_permit_tool_for_state(state) or {}
        format_item = detail_by_label(tool, ["Official format", "Common format", "Class D format"])
        pass_item = detail_by_label(tool, ["Official pass rule", "Pass rule"])
        source_item = detail_by_label(tool, ["Official source", "Official agency"])
        mixed = dmv_mixed_practice(state, tool)
        format_value = format_item.get("value") or state.get("format", "Confirm with official source")
        pass_value = pass_item.get("value") or ("See official source" if not format_value else format_value)
        records.append({
            "label": state.get("label", ""),
            "value": state.get("value", ""),
            "agency": state.get("agency", "State agency"),
            "manualLabel": state.get("manualLabel", "Official source"),
            "manualUrl": state.get("manualUrl", "#"),
            "permitUrl": state.get("permitUrl", "dmv-practice.html"),
            "signUrl": state.get("signUrl", find_state_sign_href(state.get("label", ""))),
            "checklistUrl": checklist_href_for_state(state),
            "scoreUrl": f"{DMV_SCORE_SLUG}.html?state={state.get('value', '')}#score-calculator",
            "format": format_value,
            "formatText": format_item.get("text") or state.get("format", ""),
            "passRule": pass_value,
            "passText": pass_item.get("text") or "Confirm the current passing rule with the official agency before test day.",
            "source": source_item.get("value") or state.get("manualLabel", "Official source"),
            "documents": state.get("documents", ""),
            "focus": state.get("focus", ""),
            "mixedPracticeUrl": mixed.get("href", ""),
            "practiceTarget": mixed.get("target", "No full mixed practice set here"),
            "mixedQuestions": mixed.get("total", ""),
            "mixedCorrect": mixed.get("correct", ""),
        })
    return records


def dmv_score_records(include_supplemental=False):
    nc_class_c_rule = next(
        source for source in TOOL_BY_SLUG["north-carolina-dmv-road-signs-practice"]["sources"]
        if source.get("id") == "regular-class-c-exam-rule"
    )
    score_facts = {
        "california": {
            "questions": "",
            "correct": "",
            "percent": 80,
            "rule": "80% or better",
            "miss": "Depends on current test length",
            "note": "California DMV currently publishes an 80% passing score. Enter the question count shown for your test path to calculate the miss limit.",
            "ruleUrl": "https://www.dmv.ca.gov/portal/driver-licenses-identification-cards/learners-permits/",
            "ruleLabel": "California DMV instruction permit requirements",
        },
        "new-york": {
            "questions": 20,
            "correct": 14,
            "percent": 70,
            "rule": "14 correct out of 20, including at least 2 road-sign questions",
            "miss": "6 overall",
            "note": "New York has a separate road-sign condition: at least 2 of the 4 sign questions must be correct.",
            "sectionQuestions": 4,
            "sectionCorrect": 2,
            "sectionIncluded": True,
            "ruleUrl": "https://dmv.ny.gov/new-york-state-drivers-manual-and-practice-tests/chapter-1-driver-licenses",
            "ruleLabel": "New York DMV Chapter 1: Vision and Knowledge Tests",
        },
        "texas": {
            "questions": "",
            "correct": "",
            "percent": 70,
            "rule": "70% or better",
            "miss": "Depends on test length",
            "note": "Texas DPS publishes the passing percentage. Enter your test length to calculate the needed correct answers.",
        },
        "florida": {
            "questions": 50,
            "correct": 40,
            "percent": 80,
            "rule": "40 correct out of 50 questions",
            "miss": "10",
            "note": "Florida lists 50 multiple-choice questions and 40 correct answers as the passing score.",
        },
        "illinois": {
            "questions": 35,
            "minimumLength": True,
            "correct": 28,
            "percent": 80,
            "rule": "80% correct; at least 35 questions",
            "miss": "7 if the test has 35 questions",
            "note": "Enter the actual question count to calculate the 80% target. Round the number needed up to the next whole answer when necessary.",
            "answer": "Illinois Class D requires at least 35 questions and at least 80% correct. If your test has 35 questions, you need 28 correct and can miss 7. For a longer test, use the actual question count.",
            "ruleUrl": "https://www.ilga.gov/commission/jcar/admincode/092/092010300000800R.html",
            "ruleLabel": "Illinois Administrative Code, Section 1030.80",
            "officialPracticeUrl": "https://www.ilsos.gov/content/dam/publications/pdf_publications/dsd_a112.pdf#page=39",
        },
        "pennsylvania": {
            "questions": 18,
            "correct": 15,
            "percent": 83.4,
            "rule": "15 correct out of 18 questions",
            "miss": "3",
            "note": "PennDOT states that 15 correct answers are required on the 18-question knowledge test.",
        },
        "new-jersey": {
            "questions": 50,
            "correct": 40,
            "percent": 80,
            "rule": "40 correct out of 50 questions",
            "miss": "10",
            "note": "New Jersey MVC describes a 50-question knowledge test with an 80% passing standard.",
            "ruleUrl": "https://www.nj.gov/mvc/license/sample_knowledge_test.htm",
            "ruleLabel": "New Jersey MVC sample test and pass rule",
        },
        "georgia": {
            "questions": 20,
            "correct": 15,
            "percent": 75,
            "rule": "15 correct out of 20 on each part",
            "miss": "5 on each part",
            "note": "Georgia uses separate 20-question Road Rules and Road Signs tests. You need at least 15 correct on each part.",
            "answer": "Georgia's knowledge exam has two 20-question parts. You need 15 correct on Road Rules and 15 correct on Road Signs, so you can miss up to 5 in each part.",
            "sectionQuestions": 20,
            "sectionCorrect": 15,
            "primaryScoreLabel": "Road rules correct",
            "primaryTotalLabel": "Road rules questions",
            "primaryTopic": "road rules",
            "officialPracticeUrl": "https://dds.georgia.gov/testing-and-training/practice-test",
        },
        "ohio": {
            "questions": 40,
            "correct": 30,
            "percent": 75,
            "rule": "30 correct out of 40 questions",
            "miss": "10",
            "note": "Ohio BMV lists 40 multiple-choice questions and requires 75% correct, which means 30 correct answers.",
            "officialPracticeUrl": "https://www.bmv.ohio.gov/dl-sample-test.aspx",
        },
        "virginia": {
            "questions": 30,
            "correct": 24,
            "percent": 80,
            "rule": "10 of 10 signs, then 24 of 30 general questions",
            "miss": "0 signs; 6 general",
            "note": "Virginia requires all 10 road-sign questions correct before the 30-question general section, where 24 correct are required.",
            "answer": "Virginia has two parts. You cannot miss any of the 10 road-sign questions, then you can miss up to 6 of the 30 general-knowledge questions.",
            "sectionQuestions": 10,
            "sectionCorrect": 10,
            "primaryScoreLabel": "General knowledge correct",
            "primaryTotalLabel": "General knowledge questions",
            "primaryTopic": "general knowledge",
            "officialPracticeUrl": "https://www.dmv.virginia.gov/licenses-ids/exams/practice-exam",
        },
        "arizona": {
            "questions": 30,
            "correct": 24,
            "percent": 80,
            "rule": "24 correct out of 30 questions",
            "miss": "6",
            "note": "Arizona MVD lists a 30-question written permit test and requires a score of 80% or higher.",
            "officialPracticeUrl": "https://azdot.gov/mvd/services/driver-services/tests-manuals-and-driving-schools/practice-tests",
        },
        "north-carolina": {
            "percent": 80,
            "rule": "80% on knowledge and 9 of 12 signs for regular Class C",
            "miss": "Depends on knowledge length; 3 signs",
            "note": "The regular Class C rule sets separate results for knowledge and signs. The cited rule does not give a fixed knowledge question count. Use the count for the knowledge round you actually took.",
            "answer": "For regular Class C, you can miss up to 3 of 12 road signs. The separate knowledge score must be at least 80%. To find the knowledge miss limit, multiply your question count by 0.8, round up, then subtract from the total.",
            "sectionQuestions": 12,
            "sectionCorrect": 9,
            "primaryScoreLabel": "Knowledge questions correct",
            "primaryTotalLabel": "Knowledge questions total",
            "primaryTopic": "knowledge",
            "officialPracticeUrl": "https://www.ncdot.gov/dmv/license-id/driver-licenses/new-drivers/Pages/test.aspx",
        },
    }
    supplemental_requirements = [
        {
            "label": "Georgia",
            "value": "georgia",
            "agency": "Georgia DDS",
            "manualLabel": "Georgia DDS Test and Exams Information",
            "manualUrl": "https://dds.georgia.gov/testing-and-training/test-and-exams-information",
            "permitUrl": "georgia-dds-road-signs-practice.html",
            "signUrl": "georgia-dds-road-signs-practice.html",
            "permitStepsUrl": "https://dds.georgia.gov/georgia-licenses-ids-and-permits/new-license-id-or-permit/how-do-i-learners-permit",
            "passRule": "15 correct out of 20 on each part",
            "passText": "Confirm the current two-part knowledge exam rule with Georgia DDS.",
            "requirementsDetails": {
                "format": "Two 20-question tests",
                "formatText": "The Road Rules and Road Signs tests are scored separately.",
                "documents": "Under 18? Check which school, home-study, or completion record DDS accepts for your situation before visiting.",
                "focus": "Keep separate scores when practicing. Study the lower-scoring part before taking both again.",
            },
        },
        {
            "label": "Ohio",
            "value": "ohio",
            "agency": "Ohio BMV",
            "manualLabel": "Ohio BMV Knowledge Test",
            "manualUrl": "https://www.bmv.ohio.gov/dl-gdl.aspx",
            "permitUrl": "ohio-bmv-road-signs-practice.html",
            "signUrl": "ohio-bmv-road-signs-practice.html",
            "permitStepsUrl": "ohio-bmv-road-signs-practice.html#ohio-knowledge-cases",
            "passRule": "75% or better",
            "passText": "Confirm the current knowledge-test rule with Ohio BMV.",
            "requirementsDetails": {
                "format": "40 multiple-choice questions",
                "formatText": "The knowledge exam covers motor vehicle regulations and traffic signs. Vision screening is separate.",
                "documents": "Testing in person? Check Ohio's accepted proof of name, date of birth, and Social Security number if assigned. Online test takers complete the vision screening when getting the permit.",
                "focus": "Use the BMV sample for rules as well as signs. A signs-only round leaves part of the exam untested.",
                "checklistUrl": "https://www.bmv.ohio.gov/dl-identity-documents.aspx",
            },
        },
        {
            "label": "Virginia",
            "value": "virginia",
            "agency": "Virginia DMV",
            "manualLabel": "Virginia DMV Knowledge Exam",
            "manualUrl": "https://www.dmv.virginia.gov/licenses-ids/exams/know-exam",
            "permitUrl": "virginia-dmv-road-signs-practice.html",
            "signUrl": "virginia-dmv-road-signs-practice.html",
            "permitStepsUrl": "https://www.dmv.virginia.gov/licenses-ids/learners/apply",
            "passRule": "10 of 10 signs, then 24 of 30 general questions",
            "passText": "Confirm the current two-part knowledge exam rule with Virginia DMV.",
            "requirementsDetails": {
                "format": "10 sign questions, then 30 general questions",
                "formatText": "You must clear the sign section before taking the general knowledge section.",
                "documents": "Review the application and accepted originals. Virginia asks for two proofs of residency; minors need written consent or qualifying proof of emancipation.",
                "focus": "Get the signs consistently right before moving on. General knowledge points cannot make up for a missed sign.",
            },
        },
        {
            "label": "Arizona",
            "value": "arizona",
            "agency": "Arizona MVD",
            "manualLabel": "Arizona MVD Permit Test",
            "manualUrl": "https://azdot.gov/mvd/services/driver-license-ID/permit-test",
            "permitUrl": "arizona-mvd-road-signs-practice.html",
            "signUrl": "arizona-mvd-road-signs-practice.html",
            "permitStepsUrl": "arizona-mvd-road-signs-practice.html#arizona-permit-path",
            "passRule": "80% or better",
            "passText": "Confirm the current permit-test rule with Arizona MVD.",
            "requirementsDetails": {
                "format": "30 multiple-choice questions",
                "formatText": "Applicants can test in an office. Eligible teens can also use the supervised at-home route.",
                "documents": "A passing score does not issue the permit. Take the completed application and original supporting documents to MVD for vision screening and a photo; check the consent instructions for minors.",
                "focus": "Use the official Arizona practice tests to check rules as well as sign recognition, then plan the permit issuance visit.",
                "checklistUrl": "https://azdot.gov/mvd/services/driver-license-ID/permit-test",
            },
        },
        {
            "label": "North Carolina",
            "value": "north-carolina",
            "agency": "NCDMV",
            "manualLabel": nc_class_c_rule["label"],
            "manualUrl": nc_class_c_rule["url"],
            "permitUrl": "north-carolina-dmv-road-signs-practice.html#north-carolina-sign-recall",
            "signUrl": "north-carolina-dmv-road-signs-practice.html#north-carolina-sign-recall",
            "permitStepsUrl": "https://www.ncdot.gov/dmv/license-id/driver-licenses/new-drivers/Pages/license-learner-permit.aspx",
            "passRule": "80% on knowledge and 9 of 12 road signs",
            "passText": "Confirm the current regular Class C requirements with NCDMV.",
            "requirementsDetails": {
                "format": "Separate knowledge and sign tests",
                "formatText": "NCDMV describes the two tests separately. The cited rule does not specify a fixed question count for the knowledge test.",
                "documents": "Use the adult learner permit instructions at 18 or older. Ages 15 to 17 follow the limited learner permit path, including its driver education and document requirements.",
                "focus": "Practice recognizing a sign by shape and color and explaining its meaning, not just selecting a matching label.",
                "manualUrl": "https://www.ncdot.gov/dmv/license-id/driver-licenses/new-drivers/Pages/driver-license-tests.aspx",
                "manualLabel": "NCDMV Driver License Tests",
                "ruleReferenceUrl": nc_class_c_rule["url"],
                "ruleReferenceLabel": nc_class_c_rule["label"],
            },
        },
    ]
    requirements = dmv_requirement_records()
    if include_supplemental:
        requirements.extend(supplemental_requirements)
    records = []
    for requirement in requirements:
        fact = score_facts.get(requirement["value"], {})
        questions = fact.get("questions", "")
        correct = fact.get("correct", "")
        percent = fact.get("percent", "")
        can_miss = questions - correct if isinstance(questions, int) and isinstance(correct, int) else ""
        permit_steps = requirement.get("permitStepsUrl")
        records.append({
            **requirement,
            "testDayUrl": permit_steps or requirement["checklistUrl"],
            "testDayLabel": f'{requirement["label"]} permit steps' if permit_steps else "Test-day checklist",
            "testDayIsPermitGuide": bool(permit_steps),
            "questions": questions,
            "minimumQuestions": questions if fact.get("minimumLength") else "",
            "correct": correct,
            "percent": percent,
            "rule": fact.get("rule", requirement["passRule"]),
            "miss": fact.get("miss", str(can_miss) if can_miss != "" else "Confirm with official source"),
            "canMiss": can_miss,
            "scoreNote": fact.get("note", requirement["passText"]),
            "scoreRuleUrl": fact.get("ruleUrl", requirement["manualUrl"]),
            "scoreRuleLabel": fact.get("ruleLabel", requirement["manualLabel"]),
            "answer": fact.get("answer", ""),
            "sectionQuestions": fact.get("sectionQuestions", ""),
            "sectionCorrect": fact.get("sectionCorrect", ""),
            "sectionIncluded": fact.get("sectionIncluded", False),
            "primaryScoreLabel": fact.get("primaryScoreLabel", "Practice correct"),
            "primaryTotalLabel": fact.get("primaryTotalLabel", "Practice total"),
            "primaryTopic": fact.get("primaryTopic", ""),
            "officialPracticeUrl": fact.get("officialPracticeUrl", ""),
        })
    return records


def dmv_requirements_page_records():
    records = []
    for record in dmv_score_records(include_supplemental=True):
        details = record.get("requirementsDetails")
        if not details:
            records.append(record)
            continue
        records.append({
            **record,
            "checklistUrl": record["testDayUrl"],
            "scoreUrl": f'{DMV_SCORE_SLUG}.html?state={record["value"]}#score-calculator',
            "passRule": record["rule"],
            "passText": record["scoreNote"],
            "source": details.get("manualLabel", record["manualLabel"]),
            "mixedPracticeUrl": "",
            "practiceTarget": "No full mixed practice set here",
            **details,
        })
    return records


def road_sign_shape_records():
    return [
        {
            "key": "octagon",
            "label": "Octagon",
            "color": "Red",
            "category": "Regulatory",
            "filter": "regulatory",
            "meaning": "A red octagon means stop. Come to a complete stop, yield, then move only when safe.",
            "action": "Stop completely",
            "examples": "Stop sign",
            "visual": "shape-octagon",
            "text": "STOP",
            "practice": "regulatory-traffic-signs-practice-test.html?focus=Stop%20and%20yield%20rules#practice",
        },
        {
            "key": "triangle",
            "label": "Inverted triangle",
            "color": "Red and white",
            "category": "Regulatory",
            "filter": "regulatory",
            "meaning": "A downward triangle means yield. Slow down and give right of way when needed.",
            "action": "Yield right of way",
            "examples": "Yield sign",
            "visual": "shape-triangle",
            "text": "YIELD",
            "practice": "regulatory-traffic-signs-practice-test.html?focus=Stop%20and%20yield%20rules#practice",
        },
        {
            "key": "red-circle",
            "label": "Circle or slash",
            "color": "Red symbol",
            "category": "Regulatory",
            "filter": "regulatory",
            "meaning": "A red circle, slash, or red panel usually marks a prohibited action or direction.",
            "action": "Do not enter, turn, or pass",
            "examples": "Do Not Enter, Wrong Way, No U-turn, No Right Turn",
            "visual": "shape-red-circle",
            "text": "NO",
            "practice": "regulatory-traffic-signs-practice-test.html#practice",
        },
        {
            "key": "rectangle-white",
            "label": "White rectangle",
            "color": "White and black",
            "category": "Regulatory",
            "filter": "regulatory",
            "meaning": "A white rectangle usually states a traffic law, lane rule, speed rule, or direction rule.",
            "action": "Follow the posted rule",
            "examples": "Speed Limit, One Way, Keep Right, No Turn on Red",
            "visual": "shape-white-rectangle",
            "text": "RULE",
            "practice": "regulatory-traffic-signs-practice-test.html#practice",
        },
        {
            "key": "diamond",
            "label": "Diamond",
            "color": "Yellow",
            "category": "Warning",
            "filter": "warning",
            "meaning": "A yellow diamond warns about a condition ahead that may require slower speed or extra space.",
            "action": "Slow and scan ahead",
            "examples": "Merge, Lane Ends, Slippery Road",
            "visual": "shape-diamond",
            "text": "!",
            "practice": "road-signs-practice-test.html?focus=Warning%20signs#practice",
        },
        {
            "key": "pentagon",
            "label": "Pentagon",
            "color": "Yellow-green",
            "category": "School",
            "filter": "warning",
            "meaning": "A yellow-green pentagon with two walking figures identifies a school area. Color alone is not enough: a regular pedestrian warning diamond can also be yellow-green.",
            "action": "Watch for children",
            "examples": "School Crossing",
            "visual": "shape-pentagon",
            "text": "SCH",
            "practice": "road-signs-practice-test.html?focus=School%20and%20pedestrian%20signs#practice",
        },
        {
            "key": "round",
            "label": "Round sign",
            "color": "Yellow",
            "category": "Warning",
            "filter": "warning",
            "meaning": "The round yellow sign with two Rs warns of railroad tracks ahead. Slow down and be ready to stop at the crossing.",
            "action": "Slow down and prepare to stop",
            "examples": "Railroad Crossing Ahead",
            "visual": "shape-circle",
            "text": "RR",
            "practice": "#railroad-crossing-check",
            "practiceLabel": "Compare railroad signs",
        },
        {
            "key": "crossbuck",
            "label": "Crossbuck (white X)",
            "color": "White and black",
            "category": "Regulatory",
            "filter": "regulatory",
            "meaning": "The white X reading RAILROAD CROSSING marks the crossing itself. Follow the posted controls and yield to trains.",
            "action": "Yield to trains and keep the tracks clear",
            "examples": "Railroad Crossing (R15-1)",
            "practice": "#railroad-crossing-check",
            "practiceLabel": "Compare railroad signs",
        },
        {
            "key": "pennant",
            "label": "Pennant",
            "color": "Yellow",
            "category": "Warning",
            "filter": "warning",
            "meaning": "A yellow NO PASSING ZONE pennant can mark the start of the zone on the left. It is not the white DO NOT PASS rectangle.",
            "action": "Do not pass",
            "examples": "No Passing Zone",
            "visual": "shape-pennant",
            "text": "NO PASS",
            "practice": "#passing-sign-check",
            "practiceLabel": "Compare the two signs",
        },
        {
            "key": "orange",
            "label": "Orange diamond",
            "color": "Orange",
            "category": "Work zone",
            "filter": "work",
            "meaning": "Orange signs warn about road work, temporary traffic control, workers, or lane shifts.",
            "action": "Slow for the work zone",
            "examples": "Work Zone, Lane Shift, Flagging",
            "visual": "shape-orange-diamond",
            "text": "WORK",
            "practice": "road-signs-practice-test.html?focus=Work%20zone%20signs#practice",
        },
        {
            "key": "blue",
            "label": "Blue rectangle",
            "color": "Blue",
            "category": "Service",
            "filter": "guide",
            "meaning": "Blue signs usually point to driver services such as hospitals, fuel, lodging, or food.",
            "action": "Use for services",
            "examples": "Hospital, Gas, Food, Lodging",
            "visual": "shape-blue-rectangle",
            "text": "H",
            "practice": "road-signs-practice-test.html?focus=Guide%20and%20service%20signs#practice",
        },
        {
            "key": "green",
            "label": "Green rectangle",
            "color": "Green",
            "category": "Guide",
            "filter": "guide",
            "meaning": "Green guide signs help drivers choose routes, exits, destinations, and street directions.",
            "action": "Follow route guidance",
            "examples": "Exit, Street, Destination",
            "visual": "shape-green-rectangle",
            "text": "EXIT",
            "practice": "road-signs-practice-test.html?focus=Guide%20and%20service%20signs#practice",
        },
        {
            "key": "brown",
            "label": "Brown rectangle",
            "color": "Brown",
            "category": "Guide",
            "filter": "guide",
            "meaning": "Brown signs usually identify parks, recreation areas, cultural sites, or scenic points.",
            "action": "Use for recreation guidance",
            "examples": "Park, Recreation, Historic Site",
            "visual": "shape-brown-rectangle",
            "text": "PARK",
            "practice": "road-signs-practice-test.html#practice",
        },
    ]


def road_sign_group_practice_href(group):
    path = group["practice"]
    params = {"mode": path["mode"]}
    if path.get("focus"):
        params["focus"] = path["focus"]
    return f'{path["tool"]}.html?{urlencode(params)}#practice'


def road_sign_flashcard_records():
    source = TOOL_BY_SLUG.get("road-signs-practice-test", {})
    records = []
    for group in source.get("signLibrary", {}).get("groups", []):
        category = group.get("label", "Road signs")
        filter_key = category.lower().split()[0].replace(",", "")
        for item in group.get("signs", []):
            if item.get("image") not in SIGN_SVGS:
                continue
            title = item.get("title", "")
            meaning = item.get("meaning", "")
            records.append({
                "id": item.get("image", title.lower().replace(" ", "-")),
                "title": title,
                "meaning": meaning,
                "category": category,
                "filter": filter_key,
                "image": item.get("image", ""),
                "cue": ROAD_SIGN_RECALL_CUES[item["image"]],
                "practice": road_sign_group_practice_href(group),
                "query": " ".join([title, meaning, category, item["image"], SIGN_SEARCH_ALIASES.get(item["image"], "")]).strip().lower(),
            })
    return records


def daily_destination(state, bank, question):
    # Daily prompts can outlive a quiz. Only offer filters in a live picture round.
    image = question.get("image") or ("stop" if bank == "california" else "")
    if image:
        regulatory = image in {"yield", "do-not-enter", "wrong-way", "no-right-turn", "no-u-turn"}
        slug = "regulatory-traffic-signs-practice-test" if regulatory else "road-signs-practice-test"
        mode_id = "regulatory-signs-core" if regulatory else "road-signs-core"
        mode = next(m for m in TOOL_BY_SLUG[slug]["quizModes"] if m["id"] == mode_id)
        match = next(q for q in quiz_questions(mode["quiz"], mode) if q.get("image") == image)
        params = {"mode": mode_id, "focus": match["category"]}
        if state != "all":
            params["state"] = state
        return f"{slug}.html?{urlencode(params)}#practice", f'Practice {match["category"].lower()} in the national quiz'
    if bank in {"illinois", "pennsylvania"}:
        return f"{DMV_SCORE_SLUG}.html?state={state}#score-calculator", f"Check the {state.title()} passing score"
    if bank == "newyork":
        return ("https://dmv.ny.gov/new-york-state-drivers-manual-and-practice-tests/chapter-4-traffic-control",
                "Check signals in the New York manual")
    if bank == "florida":
        return "florida-class-e-knowledge-exam-tlsae.html", "Review the Florida Class E steps"
    if bank == "newjersey":
        return "https://www.nj.gov/mvc/license/knowledgetest.htm", "Review the MVC testing steps"
    source = question["source"]
    return source["url"], source["label"]


def dmv_daily_question_records():
    plan = [
        ("all", "National mix", "roadSignsCore", 0),
        ("all", "National mix", "regulatorySignsCore", 1),
        ("california", "California", "california", 0),
        ("california", "California", "californiaSigns", 2),
        ("new-york", "New York", "newyork", 0),
        ("new-york", "New York", "newyorkSigns", 3),
        ("texas", "Texas", "texasDailyRules", 0),
        ("texas", "Texas", "texasSigns", 4),
        ("florida", "Florida", "florida", 1),
        ("florida", "Florida", "floridaSigns", 5),
        ("illinois", "Illinois", "illinois", 1),
        ("illinois", "Illinois", "illinoisSigns", 6),
        ("pennsylvania", "Pennsylvania", "pennsylvania", 1),
        ("pennsylvania", "Pennsylvania", "pennsylvaniaSigns", 7),
        ("new-jersey", "New Jersey", "newjersey", 1),
        ("new-jersey", "New Jersey", "newjerseySigns", 8),
        ("all", "National mix", "roadSignsCore", 9),
        ("all", "National mix", "regulatorySignsCore", 4),
    ]
    for state, label, bank in [
        ("florida", "Florida", "floridaMock"),
        ("pennsylvania", "Pennsylvania", "pennsylvaniaMock"),
        ("new-jersey", "New Jersey", "newjerseyMock"),
    ]:
        plan.extend(
            (state, label, bank, index)
            for index, question in enumerate(DATA["quizzes"][bank])
            if question.get("source") and not question.get("condition")
        )
    plan.extend(
        ("texas", "Texas", "texasDailyRules", index)
        for index in range(1, len(DATA["quizzes"]["texasDailyRules"]))
    )
    records = []
    for index, (state_value, state_label, quiz_key, question_index) in enumerate(plan):
        question = DATA["quizzes"][quiz_key][question_index]
        category = question.get("category", "Permit basics")
        practice, label = daily_destination(state_value, quiz_key, question)
        image = question.get("image", "")
        records.append({
            "id": f"daily-{index + 1}",
            "state": state_value,
            "stateLabel": state_label,
            "quiz": quiz_key,
            "practice": resolve_internal_href(practice),
            "practiceLabel": label,
            "category": category,
            "q": question.get("q", "Practice question"),
            "choices": question.get("choices", []),
            "answer": question.get("answer", 0),
            "explanation": question.get("explanation", ""),
            "image": image,
            "imageAlt": ROAD_SIGN_RECALL_CUES[image] if image in SIGN_SVGS else "",
            "source": question.get("source"),
        })
    return records


def checklist_href_for_state(state):
    if not state:
        return "dmv-test-day-checklist.html#dmv-checklist"
    return f'dmv-test-day-checklist.html?state={esc(state["value"])}#dmv-checklist'


def quiz_key_for_tool(tool):
    modes = tool.get("quizModes") or []
    if modes:
        return modes[0].get("quiz")
    return tool.get("quiz")


def resolve_sign_focus_shortcuts(tool):
    if tool.get("focusShortcuts"):
        return tool["focusShortcuts"]
    slug = tool.get("slug", "")
    if "road-signs" not in slug and "regulatory-traffic-signs" not in slug:
        return None
    quiz_key = quiz_key_for_tool(tool)
    categories = {item.get("category", "Permit basics") for item in DATA["quizzes"].get(quiz_key, [])}
    if not categories:
        return None
    priority = [
        ("Regulatory signs", "Regulatory first", "Rules and restrictions", "Practice stop, yield, no entry, speed, direction, and turn restrictions first."),
        ("Warning signs", "Warning signs", "Hazards and road changes", "Use this when yellow warning signs, crossings, curves, or road-condition signs feel slow."),
        ("Speed signs", "Speed signs", "Speed limits and safe speed", "Practice posted limits and the decision to slow down when conditions change."),
        ("Turn signs", "Turns and direction", "Turns, lanes, and direction", "Review signs that control turns, lanes, movement, and one-way traffic."),
        ("Turn and lane control signs", "Turns and direction", "Turns, lanes, and direction", "Review signs that control turns, lanes, movement, and one-way traffic."),
        ("Work zone signs", "Work zones", "Construction and temporary control", "Review orange signs, temporary control, lane shifts, workers, and slower traffic."),
    ]
    items = []
    used = set()
    for focus, label, title, text in priority:
        if focus in categories and focus not in used:
            items.append({"label": label, "title": title, "text": text, "focus": focus})
            used.add(focus)
        if len(items) >= 4:
            break
    for focus in sorted(categories):
        if len(items) >= 4:
            break
        if focus in used:
            continue
        items.append({
            "label": "Focus",
            "title": focus,
            "text": "Open the quiz with this sign category selected.",
            "focus": focus,
        })
        used.add(focus)
    if not items:
        return None
    state = find_dmv_state_for_tool(tool)
    if "regulatory-traffic-signs" in slug:
        label = "regulatory traffic signs"
    else:
        label = f'{state["label"]} road signs' if state else "road signs"
    return {
        "kicker": "Weak-area shortcuts",
        "heading": f"Practice {label} by weak area",
        "intro": "Choose the sign category that feels slow, then the quiz opens with that focus selected.",
        "items": items,
    }


def render_tool_actions(tool):
    if tool.get("heroActions"):
        links = []
        for action in tool.get("heroActions", []):
            attrs = ' target="_blank" rel="noopener"' if is_external_url(action["href"]) else ""
            download = f' download data-resource-download="{esc(action["resource"])}"' if action.get("resource") else ""
            links.append(f'<a href="{esc(action["href"])}"{attrs}{download}>{esc(action["label"])}</a>')
        links = "".join(links)
        return f'\n    <div class="hero-actions">{links}</div>'
    if tool.get("category") != "DMV":
        return ""
    slug = tool.get("slug", "")
    is_checklist_page = tool.get("toolWidget", {}).get("type") == "dmvTestDayChecklist"
    is_sign_page = "road-signs" in slug or "regulatory-traffic-signs" in slug
    state = find_dmv_state_for_tool(tool)
    if is_checklist_page:
        actions = [
            ("Open checklist", "#dmv-checklist"),
            ("Documents", "#documents-map"),
            ("State source finder", "#manual-finder"),
            ("Passing score", "dmv-permit-test-passing-score-calculator.html?source=checklist_hero#score-calculator"),
            ("Practice hub", "dmv-practice.html#state-paths"),
        ]
    elif is_sign_page and (tool.get("quiz") or tool.get("quizModes")):
        actions = [
            ("Start image quiz", "#practice"),
            (tool["stateRulePractice"]["linkLabel"], f'#{tool["stateRulePractice"]["id"]}') if tool.get("stateRulePractice") else None,
            ("Focus paths", "#sign-focus") if resolve_sign_focus_shortcuts(tool) else None,
            ("Sign finder", "#sign-meaning-finder") if tool.get("signLibrary") else None,
            ("Shape and color guide", "#sign-study"),
            ("Sign library", "#sign-library"),
        ]
        actions = [action for action in actions if action]
        if state:
            actions.append(("Passing score", f'{DMV_SCORE_SLUG}.html?state={state["value"]}#score-calculator'))
            actions.append(("Test-day checklist", checklist_href_for_state(state)))
        elif slug == "road-signs-practice-test":
            actions.append(("Passing score", "dmv-permit-test-passing-score-calculator.html#score-calculator"))
    elif is_sign_page:
        actions = [
            ("Nationwide picture quiz", "road-signs-practice-test.html?mode=road-signs-core#practice"),
            ("State test details", "#official-details"),
            ("Official sources", "#sources"),
        ]
    else:
        actions = [
            ("Start practice", "#practice"),
            ("Official test facts", "#official-details"),
            ("Study by topic", "#practice-topics"),
        ]
        if lesson := tool.get("stateRulePractice"):
            actions.append((lesson["linkLabel"], f'#{lesson["id"]}'))
        if state:
            actions.append(("Test-day checklist", checklist_href_for_state(state)))
    links = "".join(
        f'<a href="{esc(href)}"{" data-checklist-score-link" if is_checklist_page and label == "Passing score" else ""}>{esc(label)}</a>'
        for label, href in actions
    )
    return f'\n    <div class="hero-actions">{links}</div>'


def dmv_workbench_routes():
    requirements = {record["label"]: record for record in dmv_requirements_page_records()}
    routes = []
    for guide in STATE_GUIDES.values():
        label, href = guide["state"], guide["slug"] + ".html"
        fact = requirements.get(label, {})
        steps_url = fact.get("checklistUrl") or guide["next"][1]
        routes.append({
            "label": label,
            "state": fact.get("value", label.lower().replace(" ", "-")),
            "practice-url": href,
            "practice-label": "Permit practice",
            "sign-url": "road-signs-practice-test.html",
            "state-sign-url": "road-signs-practice-test.html",
            "sign-label": "Picture quiz",
            "checklist-url": steps_url,
            "checklist-label": "Checklist" if steps_url.startswith("dmv-test-day-checklist.html") else "Permit steps",
            "checklist-available": "true" if steps_url.startswith("dmv-test-day-checklist.html") else "false",
            "score-available": "true" if guide.get("score") or guide.get("percent") else "false",
            "source-url": guide["url"],
            "source-label": "Official source",
            "agency": guide["agency"],
            "plan-copy": "Check the permit rules, work through local driving scenarios, then review road signs.",
        })
    return routes


def core_picture_count():
    mode = next(m for m in TOOL_BY_SLUG[ROAD_SIGN_PICTURE_SLUG]["quizModes"] if m["id"] == "road-signs-core")
    return len(quiz_questions(mode["quiz"], mode))


def render_dmv_stats():
    stats = [(2, "road-sign hubs"), (len(STATE_GUIDES), "state guides"), (core_picture_count(), "picture questions")]
    return "".join(f'<div><strong>{count}</strong><span>{label}</span></div>' for count, label in stats)


def render_home_practice_panel():
    routes = dmv_workbench_routes()
    if not routes:
        return ""
    default_state = next((route for route in routes if route["label"] == "Florida"), routes[0])
    state_options = []
    for route in routes:
        attributes = " ".join(
            f'data-{key}="{esc(value)}"' for key, value in route.items()
            if key not in {"label", "score-available", "state-sign-url"}
        )
        label = esc(route["label"])
        selected = " selected" if route == default_state else ""
        state_options.append(f'<option value="{label}" {attributes}{selected}>{label}</option>')
    state_options = "".join(state_options)
    stats = render_dmv_stats()
    return f"""<aside class="practice-workbench" data-practice-workbench aria-label="DMV practice workspace">
  <div class="workbench-head">
    <div>
      <span>Practice workspace</span>
      <strong>Start in 30 seconds</strong>
    </div>
    <a href="dmv-practice.html">All tools</a>
  </div>
  {render_mini_sign_drill()}
  <div class="workbench-router">
    <label for="workbench-state">Choose state</label>
    <select id="workbench-state" data-workbench-state disabled>{state_options}</select>
    <p class="workbench-state-fallback"><a href="#state-paths">Browse all state guides</a></p>
    <div class="workbench-route-note">
      <span data-workbench-agency>{esc(default_state["agency"])}</span>
      <strong data-workbench-plan-title>{esc(default_state["label"])} permit-test path</strong>
      <p data-workbench-plan-copy>{esc(default_state["plan-copy"])}</p>
    </div>
    <div class="workbench-route-actions">
      <a href="{esc(default_state["source-url"])}" target="_blank" rel="noopener" data-workbench-source>{esc(default_state["source-label"])}</a>
      <a href="{esc(default_state["practice-url"])}" data-workbench-primary>{esc(default_state["practice-label"])}</a>
      <a href="{esc(default_state["sign-url"])}" data-workbench-secondary>{esc(default_state["sign-label"])}</a>
      <a href="{esc(default_state["checklist-url"])}" data-workbench-checklist>{esc(default_state["checklist-label"])}</a>
    </div>
  </div>
  <div class="workbench-mode-links">
    <a href="dmv-permit-test-question-of-the-day.html"><span>Daily</span><strong>One question</strong></a>
    <a href="dmv-permit-test-mistake-log.html"><span>Mistakes</span><strong>Save weak areas</strong></a>
    <a href="road-signs-practice-test.html?mode=road-signs-core#practice"><span>Road signs</span><strong>40 image questions</strong></a>
    <a href="dmv-road-sign-flashcards.html"><span>Flashcards</span><strong>Visual sign deck</strong></a>
    <a href="dmv-permit-test-study-plan.html"><span>Study plan</span><strong>3 to 21 days</strong></a>
    <a href="regulatory-traffic-signs-practice-test.html"><span>Regulatory</span><strong>16 rule signs</strong></a>
    <a href="road-sign-shapes-and-colors-finder.html"><span>Shapes</span><strong>Colors and meanings</strong></a>
    <a href="dmv-permit-test-requirements-by-state.html"><span>Requirements</span><strong>Format and pass rule</strong></a>
    <a href="florida-dmv-road-signs-practice.html#sign-check"><span>Florida</span><strong>Sign self-check</strong></a>
    <a href="florida-class-e-knowledge-exam-tlsae.html"><span>Florida</span><strong>Class E map</strong></a>
    <a href="florida-dmv-permit-documents-checklist.html"><span>Florida</span><strong>Permit docs</strong></a>
    <a href="dmv-test-day-checklist.html"><span>Checklist</span><strong>Final ready path</strong></a>
  </div>
  <div class="workbench-return" data-recent-practice>
    <div>
      <span>Recent practice</span>
      <strong data-recent-practice-title>No saved progress on this device yet</strong>
      <p data-recent-practice-meta>Your most recent unfinished DMV round is saved only in this browser.</p>
    </div>
    <a href="road-signs-practice-test.html#practice" data-recent-practice-link>Start road signs</a>
  </div>
  <div class="hero-stat-strip">{stats}</div>
</aside>"""


def render_home_road_sign_panel():
    signs = STATE_GUIDES["florida-dmv-road-signs-practice"]["signPractice"]
    sign_count = sum(len(pair["cases"]) for pair in signs["pairs"]) + len(signs["checks"])
    links = [
        (
            "Pic",
            f"{core_picture_count()}-picture road signs test",
            "Start with the broad permit-test image round",
            "road-signs-practice-test.html?mode=road-signs-core#practice",
            str(core_picture_count()),
        ),
        (
            "FL",
            "Florida sign self-check",
            "Explain the driver’s action in each situation",
            "florida-dmv-road-signs-practice.html#sign-check",
            str(sign_count),
        ),
        (
            "Cards",
            "Road sign flashcards",
            "Memorize signs before a full quiz",
            "dmv-road-sign-flashcards.html",
            "",
        ),
        (
            "Shapes",
            "Shapes and colors finder",
            "Find signs by shape, color, and symbols",
            "road-sign-shapes-and-colors-finder.html",
            "",
        ),
        (
            "Rules",
            "Regulatory traffic signs",
            "Drill stop, yield, wrong way, one way, and speed signs",
            "regulatory-traffic-signs-practice-test.html",
            "",
        ),
        (
            "Score",
            "40 of 50 pass score",
            "Track the Florida Class E readiness target",
            "dmv-permit-test-passing-score-calculator.html?state=florida#score-calculator",
            "40/50",
        ),
    ]
    def render_pocket_tool_row(label, title, text, href, badge):
        badge_html = f'\n  <b>{esc(badge)}</b>' if badge else ""
        return f"""<a class="pocket-tool-row" href="{esc(href)}">
  <span class="pocket-tool-token">{esc(label)}</span>
  <span><strong>{esc(title)}</strong><em>{esc(text)}</em></span>{badge_html}
</a>"""
    link_cards = "".join(
        render_pocket_tool_row(label, title, text, href, badge)
        for label, title, text, href, badge in links
    )
    stats = "".join(
        f'<div><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in [
            ("40", "picture questions"),
            ("10", "question starter"),
            ("40/50", "Class E pass rule"),
        ]
    )
    return f"""<aside class="practice-workbench road-sign-hub-panel pocket-diagnostic" aria-label="DMV road signs hub">
  <div class="workbench-head">
    <div>
      <span>Quick diagnostic</span>
      <strong>0 / 4</strong>
    </div>
    <span>Pictures first</span>
  </div>
  {render_mini_sign_drill()}
  <div class="pocket-tool-list" aria-label="Fast road sign tools">{link_cards}</div>
  <div class="hero-stat-strip">{stats}</div>
</aside>"""


def render_home_pocket_tabs():
    tabs = [
        ("Signs", "road-signs-practice-test.html?mode=road-signs-core#practice", False),
        ("State", "#state-paths", False),
        ("Score", "dmv-permit-test-passing-score-calculator.html?source=home_pocket_tab#score-calculator", True),
        ("Docs", "dmv-test-day-checklist.html#dmv-checklist", True),
    ]
    items = []
    for index, (label, href, follows_state) in enumerate(tabs):
        current = ' aria-current="page"' if index == 0 else ""
        shortcut = " data-home-state-shortcut" if follows_state else ""
        items.append(f'<a href="{esc(href)}"{current}{shortcut}>{esc(label)}</a>')
    return f'<nav class="pocket-tabs" aria-label="Fast DMV tool shortcuts">{"".join(items)}</nav>'


def render_home_state_preview():
    return """<section class="home-state-preview" id="state-paths-preview">
  <div>
    <h2>Find your state's permit resources</h2>
    <p>The picture quiz covers signs used across the U.S. Use your state guide for local rules, the official exam format, and test-day requirements.</p>
  </div>
  <div class="home-state-preview-actions">
    <a href="#state-paths">Choose your state</a>
    <a href="road-signs-practice-test.html?mode=road-signs-core#practice">Road signs with pictures</a>
    <a href="dmv-test-day-checklist.html#dmv-checklist" data-home-state-shortcut>Checklist</a>
    <a href="dmv-permit-test-requirements-by-state.html">Official rules</a>
  </div>
</section>"""


def render_home_bottom_nav():
    links = [
        ("Home", "index.html", False),
        ("Road Signs", "road-signs-practice-test.html", False),
        ("Practice", "dmv-practice.html", False),
        ("Checklist", "dmv-test-day-checklist.html#dmv-checklist", True),
        ("More", "#state-paths", False),
    ]
    items = []
    for index, (label, href, follows_state) in enumerate(links):
        current = ' aria-current="page"' if index == 0 else ""
        shortcut = " data-home-state-shortcut" if follows_state else ""
        items.append(f'<a href="{esc(href)}"{current}{shortcut}>{esc(label)}</a>')
    return f'<nav class="home-bottom-nav" aria-label="Mobile DMV shortcuts">{"".join(items)}</nav>'


def quiz_question_count(mode):
    count = len(DATA["quizzes"].get(mode["quiz"], []))
    append_quiz = mode.get("appendQuiz")
    if append_quiz:
        count += len(DATA["quizzes"].get(append_quiz, []))
    max_questions = int(mode.get("maxQuestions") or 0)
    if max_questions > 0:
        return min(count, max_questions)
    return count


def render_tool_hero_panel(tool):
    if tool.get("category") != "DMV":
        return ""
    is_checklist_page = tool.get("toolWidget", {}).get("type") == "dmvTestDayChecklist"
    facts = tool.get("quickFacts", [])
    primary = facts[:3]
    fact_rows = "".join(
        f'<div><span>{esc(item["label"])}</span><strong>{esc(item["value"])}</strong></div>'
        for item in primary
    )
    if is_checklist_page:
        mode_rows = "".join(
            f'<li><span>{esc(label)}</span><strong>{esc(text)}</strong></li>'
            for label, text in [
                ("1", "Pick state"),
                ("2", "Open official source"),
                ("3", "Save readiness"),
            ]
        )
        source = "Official state sources"
        return f"""<aside class="tool-hero-panel" aria-label="Checklist summary">
  <div class="panel-status"><span>Free tool</span><strong>Browser-saved</strong></div>
  <div class="panel-facts">{fact_rows}</div>
  <ol class="panel-mode-list">{mode_rows}</ol>
  <p class="panel-source">Use with: {esc(source)}</p>
</aside>"""
    if not (tool.get("quiz") or tool.get("quizModes")):
        if "road-signs" in tool.get("slug", ""):
            return f"""<aside class="tool-hero-panel" aria-label="State guide summary">
  <div class="panel-status"><span>State study guide</span><strong>Official sources</strong></div>
  <div class="panel-facts">{fact_rows}</div>
  <ol class="panel-mode-list"><li><span>Interactive practice</span><strong>Shared nationwide quiz</strong></li></ol>
  <p class="panel-source">Use the official state links for current rules and test details.</p>
</aside>"""
        return f"""<aside class="tool-hero-panel" aria-label="Permit guide summary">
  <div class="panel-status"><span>Permit guide</span><strong>Official sources</strong></div>
  <div class="panel-facts">{fact_rows}</div>
</aside>"""
    modes = tool.get("quizModes", [])
    mode_rows = "".join(
        f'<li><span>{esc(mode["label"])}</span><strong>{quiz_question_count(mode)} questions</strong></li>'
        for mode in modes[:3]
    )
    if not mode_rows and tool.get("quiz"):
        mode_rows = f'<li><span>Practice</span><strong>{len(DATA["quizzes"].get(tool["quiz"], []))} questions</strong></li>'
    source = next((item["value"] for item in facts if item["label"].lower() == "official source"), "Official driver handbook")
    return f"""<aside class="tool-hero-panel" aria-label="Practice summary">
  <div class="panel-status"><span>Free practice</span><strong>Instant feedback</strong></div>
  {render_sign_preview_strip(external_images=tool.get("slug") == ROAD_SIGN_PICTURE_SLUG)}
  <div class="panel-facts">{fact_rows}</div>
  <ol class="panel-mode-list">{mode_rows}</ol>
  <p class="panel-source">Use with: {esc(source)}</p>
</aside>"""


def render_practice_console(tool):
    if tool.get("category") != "DMV":
        return ""
    slug = tool.get("slug", "")
    is_sign_page = "road-signs" in slug or "regulatory-traffic-signs" in slug
    if is_sign_page and (tool.get("quiz") or tool.get("quizModes")):
        if slug != ROAD_SIGN_PICTURE_SLUG and not tool.get("stateRulePractice"):
            return ""
        items = [
            ("Step 1", "Identify the sign", "Use the image first, then read the choices."),
            ("Step 2", "Check shape and color", "Connect the sign to the study guide below."),
            ("Step 3", "Save missed signs", "Wrong answers stay in your browser for quick review."),
            ("Step 4", "Review the sign library", "Retake the round after the meaning feels obvious."),
        ]
        if slug == ROAD_SIGN_PICTURE_SLUG:
            heading = "Review the reason behind a missed sign"
            intro = "Name the driver action before reading the choices. If two signs lead you to different answers, practice that pair before retaking a mixed round."
        else:
            heading = "Separate sign recognition from the state rule"
            intro = "Recognize the sign in the picture drill, then use the local examples to decide which conditions make the rule apply."
    elif is_sign_page:
        items = [
            ("1", "Confirm the state rule", "Use the linked agency page for the current format, pass threshold, and retake instructions."),
            ("2", "Study from the state source", "Open the official handbook or sign reference linked on this guide."),
            ("3", "Practice the shared picture set", "Use the nationwide quiz for interactive sign questions and explanations."),
            ("4", "Return to the manual", "Check exact state wording before test day."),
        ]
        heading = "Study path for this state"
        intro = "This guide combines state-specific exam details with official references and points to the shared picture quiz for interactive practice."
    else:
        return ""
    cards = "".join(
        f'<article><span>{esc(label)}</span><strong>{esc(title)}</strong><p>{esc(text)}</p></article>'
        for label, title, text in items
    )
    return f"""<section class="task-console" aria-label="Practice console">
  <div class="tool-section-head">
    <span class="eyebrow">Start here</span>
    <h2>{esc(heading)}</h2>
    <p class="section-intro">{esc(intro)}</p>
  </div>
  <div class="task-console-grid">{cards}</div>
</section>"""


def render_trust_strip(tool):
    if tool.get("category") != "DMV":
        return ""
    official = "Official handbook"
    for fact in tool.get("quickFacts", []):
        if fact.get("label", "").lower() == "official source":
            official = fact.get("value", official)
            break
    updated = tool.get("lastUpdated", SITE["lastUpdated"])
    privacy_details = ""
    if not (tool.get("quiz") or tool.get("quizModes")):
        if "road-signs" not in tool.get("slug", ""):
            return ""
        quality_note = "State-specific exam details"
        privacy_note = "No answers collected on this guide"
    else:
        quality_note = "Original practice questions"
        privacy_note = "Selected answers stay in this browser"
        privacy_details = (
            '<p class="panel-source">Google Analytics may receive totals, including correct and missed counts. '
            '<a href="privacy.html">Privacy details</a></p>'
        )
    return f"""<section class="trust-strip" aria-label="Practice trust notes">
  <div><span>Source context</span><strong>{esc(official)}</strong></div>
  <div><span>Privacy</span><strong>{esc(privacy_note)}</strong>{privacy_details}</div>
  <div><span>Quality check</span><strong>{esc(quality_note)}</strong></div>
  <div><span>Updated</span><strong>{esc(updated)}</strong></div>
</section>"""


def render_quick_facts(facts):
    if not facts:
        return ""
    items = "".join(
        f'<div><dt>{esc(item["label"])}</dt><dd>{esc(item["value"])}</dd></div>'
        for item in facts
    )
    return f'<section class="fact-section"><h2>Quick facts</h2><dl class="fact-grid">{items}</dl></section>'


def sat_calendar_deadlines(event):
    label = event.get("label", event["title"].removeprefix("SAT - "))
    day = event["date"].replace("-", "")
    deadlines = (
        ("regular", event["registrationDate"], "SAT regular registration deadline", "Regular registration closes"),
        ("late", event["lateDate"], "SAT late registration and changes deadline", "Late registration, changes, and regular cancellation close"),
    )
    return [
        {
            "uid": f"sat-{day}-{kind}-deadline@testdaytools.com",
            "utc": datetime.fromisoformat(f"{date}T23:59:00").replace(tzinfo=ZoneInfo("America/New_York"))
            .astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            "title": f"{title} - {label}",
            "description": f"{action} at 11:59 p.m. U.S. Eastern time for the {label} SAT. Confirm seat availability with College Board.",
            "url": "https://satsuite.collegeboard.org/sat/dates-deadlines",
        }
        for kind, date, title, action in deadlines
    ]


def render_sat_date_planner(tool, widget):
    schedule = TOOL_BY_SLUG[widget["scheduleSource"]] if widget.get("scheduleSource") else tool
    events = []
    for event in schedule.get("calendarDownload", {}).get("events", []):
        if not event.get("registrationDate") or not event.get("lateDate"):
            continue
        events.append({
            "date": event["date"],
            "label": event.get("label", event.get("title", "SAT date").replace("SAT - ", "")),
            "registrationDate": event["registrationDate"],
            "lateDate": event["lateDate"],
            "accommodationsDate": event.get("accommodationsDate"),
            "scoreReleaseDate": event.get("scoreReleaseDate"),
            "description": event.get("description", ""),
            "calendarDeadlines": sat_calendar_deadlines(event),
        })
    if not events:
        return ""
    event_data = json.dumps(events, separators=(",", ":")).replace("</", "<\\/")
    schedule_path = f'{schedule["slug"]}.html' if widget.get("scheduleSource") else ""
    source_url = widget.get("sourceUrl", "https://satsuite.collegeboard.org/sat/dates-deadlines")
    accommodations_note = (
        f'<p class="sat-widget-note"><a href="{esc(schedule_path)}#sat-weekend-accommodations">Check accommodations deadlines and next steps</a>. '
        'An open registration does not mean a new request can be applied in time.</p>'
        if schedule.get("satAccommodations") else ""
    )
    return f"""<section class="tool-block sat-widget sat-date-planner" id="sat-date-planner" data-sat-date-planner>
  <div class="tool-section-head">
    <span class="eyebrow">{esc(widget.get("kicker", "Interactive SAT date tool"))}</span>
    <h2>{esc(widget.get("heading", "Choose your primary SAT date and backup"))}</h2>
    <p class="section-intro">{esc(widget.get("intro", "Compare a primary SAT Weekend date and an optional backup for your timeline."))}</p>
  </div>
  {render_sat_date_fallback(schedule_path, source_url, events)}
  <div data-sat-date-controls hidden>
  <div class="sat-widget-grid">
    <div class="sat-input-panel sat-date-inputs">
      <label>Where are you in school?
        <span>This changes whether fall or spring dates get priority.</span>
        <select data-sat-stage>
          <option value="rising_senior">Rising senior</option>
          <option value="senior">Senior</option>
          <option value="junior_first">Junior planning a first SAT</option>
          <option value="junior_retake">Junior planning a retake</option>
          <option value="other">Another timeline</option>
        </select>
      </label>
      <label>What deadline matters most?
        <span>Always confirm each college's final score policy.</span>
        <select data-sat-deadline>
          <option value="early">Early action or early decision</option>
          <option value="regular">Regular decision</option>
          <option value="flexible">No application deadline yet</option>
          <option value="unsure">Not sure yet</option>
        </select>
      </label>
      <label>How much preparation runway do you need?
        <span>The planner will skip dates that are too close.</span>
        <select data-sat-readiness>
          <option value="ready">Ready now; about 2+ weeks</option>
          <option value="focused" selected>Focused plan; about 6+ weeks</option>
          <option value="starting">Starting now; about 10+ weeks</option>
        </select>
      </label>
      <label class="sat-date-checkbox"><input type="checkbox" checked data-sat-retake> <span><strong>Leave room for a retake</strong><em>Recommend the next workable backup administration.</em></span></label>
      <label class="sat-date-checkbox"><input type="checkbox" data-sat-wait-for-score> <span><strong>Wait for my score before booking a backup</strong><em>Check late registration and, if you need it, the device-request cutoff against the first scheduled score release.</em></span></label>
      <label class="sat-date-checkbox"><input type="checkbox" aria-describedby="sat-date-device-note" data-sat-device-loan> <span><strong>I still need to request a College Board device</strong></span></label>
      <p class="sat-widget-note" id="sat-date-device-note">For SAT Weekend, register and finish the device request at least 30 days before test day. <a href="https://satsuite.collegeboard.org/sat/device-lending">Check the official lending steps</a>.</p>
      <button type="button" data-sat-plan-button>Build my SAT date plan</button>
    </div>
    <aside class="sat-result-panel sat-date-result" aria-live="polite">
      <span>Your date plan</span>
      <strong tabindex="-1" data-sat-plan-headline>Answer the questions to compare dates</strong>
      <p data-sat-plan-reason>The result uses today's date, registration deadlines, preparation runway, and retake room.</p>
      <div class="sat-date-picks" hidden data-sat-plan-picks>
        <div><span>Primary date</span><strong data-sat-primary-date>--</strong><p data-sat-primary-deadline>--</p><p hidden data-sat-primary-device></p><p hidden data-sat-primary-accommodations></p><p hidden data-sat-primary-score></p></div>
        <div><span>Backup date</span><strong data-sat-backup-date>--</strong><p data-sat-backup-deadline>--</p><p hidden data-sat-backup-device></p><p hidden data-sat-backup-accommodations></p><p hidden data-sat-backup-score></p></div>
      </div>
      <p class="sat-retake-window" data-sat-retake-window hidden></p>
      <p class="sat-widget-note" data-sat-accommodations-backup-note hidden></p>
      <div class="sat-plan-actions">
        <button type="button" disabled data-sat-plan-save>Save this plan</button>
        <button type="button" disabled data-sat-date-calendar>Download primary date &amp; deadlines</button>
        <a href="{esc(source_url)}" target="_blank" rel="noopener" data-sat-register-link>Check official registration</a>
      </div>
      <p class="sat-saved-status" hidden data-sat-saved-status></p>
      <p class="sat-widget-note">This planner cannot confirm your test center, country, approved arrangements, or a college's score deadline.</p>
      {accommodations_note}
      <p class="sat-widget-note"><a href="https://satsuite.collegeboard.org/scores/score-release-dates">Official student score release dates</a> are scheduled dates, not guarantees of when scores post or reach a college.</p>
    </aside>
  </div>
  </div>
  <script type="application/json" data-sat-date-data>{event_data}</script>
</section>"""


def render_sat_date_fallback(schedule_path, source_url, events):
    by_date = {event["date"]: event for event in events}
    may, june = by_date.get("2027-05-01"), by_date.get("2027-06-05")
    example = ""
    if may and june and may.get("scoreReleaseDate"):
        cutoff = datetime.fromisoformat(june["date"]) - timedelta(days=30)
        release = datetime.fromisoformat(may["scoreReleaseDate"])
        if release >= cutoff:
            deadline = f"{cutoff:%B} {cutoff.day}"
            release_label = f"{release:%B} {release.day}"
            example = (
                f'<p><strong>Worked retake example:</strong> For the {esc(june["label"])} test, a College Board loaner request is due by {deadline}. '
                f'The {esc(may["label"])} score is scheduled for {release_label}. Waiting for that result would miss the loaner deadline. '
                'Arrange a compatible device, complete the request before waiting for scores, or choose a later confirmed date.</p>'
            )
    return f"""<div data-sat-date-fallback>
  <h3>Plan your SAT dates without the interactive tool</h3>
  <ol>
    <li>Pick a primary date that leaves enough study time. Compare the <a href="{esc(schedule_path)}#sat-weekend-registration">confirmed dates and registration deadlines</a>, then <a href="{esc(source_url)}">check seats and register with College Board</a>.</li>
    <li>If you need a College Board device, <a href="https://satsuite.collegeboard.org/sat/device-lending">register and complete the device request at least 30 days before the test</a>. For new or changed accommodations, check the separate <a href="{esc(schedule_path)}#sat-weekend-accommodations">request and document deadlines</a>.</li>
    <li>For a backup, compare the <a href="https://satsuite.collegeboard.org/scores/score-release-dates">scheduled first score release</a> with the earliest cutoff that applies. Do not rely on a score arriving in time when both fall on the same day.</li>
  </ol>
  {example}
</div>"""


def render_sat_accommodations(tool):
    record = tool.get("satAccommodations")
    if not record:
        return ""

    def date_markup(iso):
        day = datetime.fromisoformat(iso)
        return f'<time datetime="{esc(iso)}">{day:%B} {day.day}, {day.year}</time>'

    rows = "".join(
        f'<tr><th scope="row">{date_markup(event["date"])}</th><td>{date_markup(event["accommodationsDate"])}</td></tr>'
        for event in tool["calendarDownload"]["events"]
        if event.get("accommodationsDate")
    )
    cases = render_card_groups([{"heading": "What applies to your situation?", "items": record["items"]}])
    return f"""<section class="content-section" id="sat-weekend-accommodations" aria-labelledby="sat-weekend-accommodations-title">
  <h2 id="sat-weekend-accommodations-title">SAT Weekend accommodations deadlines</h2>
  <p>These are the published receipt dates for new or changed requests and required documents, not registration deadlines. The dates include past tests for reference. <a href="{esc(record["deadlinesUrl"])}">Check the current College Board deadline list</a> for changes and the separate SAT School Day schedules.</p>
  <div class="table-wrap">
    <table aria-labelledby="sat-weekend-accommodations-title">
      <thead><tr><th scope="col">Confirmed SAT Weekend date</th><th scope="col">Request and documents due</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
  <p><strong>Retake example:</strong> March 6 scores are scheduled for March 19, 2027. If you need a new or different accommodation for May 1, the request and documents are due March 12. Do not wait for the March score to start that request.</p>
  {cases}
</section>"""


def render_sat_anticipated_fall(schedule):
    if not schedule:
        return ""
    rows = []
    for date in schedule["dates"]:
        day = datetime.fromisoformat(date)
        label = f"{day:%B} {day.day}, {day.year}"
        rows.append(f'<tr><th scope="row"><time datetime="{esc(date)}">{esc(label)}</time></th><td data-sat-fall-gap>--</td></tr>')
    return f"""<section class="tool-block" id="sat-fall-2027" aria-labelledby="sat-fall-title" data-sat-fall-dates>
  <h2 id="sat-fall-title">Fall 2027 SAT Weekend dates (anticipated)</h2>
  <p>College Board lists these dates for planning. They may change; registration deadlines and score-release dates for these tests are not published on the schedule. These dates are not included in the confirmed date planner or downloadable calendar.</p>
  <p class="sat-fall-control" data-sat-fall-controls hidden>
    <label for="sat-fall-deadline">College score deadline</label>
    <input id="sat-fall-deadline" type="date" data-sat-fall-deadline aria-describedby="sat-fall-limit">
    <span data-sat-fall-status role="status"></span>
  </p>
  <div class="table-wrap">
    <table aria-labelledby="sat-fall-title" aria-describedby="sat-fall-limit">
      <thead><tr><th scope="col">Anticipated test date</th><th scope="col">Time before score deadline</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </div>
  <p id="sat-fall-limit">The gap counts calendar days from test day, not the time needed for scores to be released or received. Check whether your college has a separate score deadline or accepts self-reported scores.</p>
  <p><strong>Example:</strong> If a college needs scores by October 15, October 9 leaves six calendar days. That does not tell you when your score will arrive. Compare August or September as earlier options, then verify the test dates and score rules before committing.</p>
  <p><a href="{esc(schedule["source"])}">Check College Board's current schedule</a> (checked {esc(schedule["checked"])}).</p>
</section>"""


def render_sat_august_readiness(tool, widget):
    calendar = tool.get("calendarDownload", {})
    milestones = widget.get("milestones", [])
    milestone_cards = "".join(
        f'''<li><time datetime="{esc(item["date"])}">{esc(item["label"])}</time><strong>{esc(item["title"])}</strong><span>{esc(item["text"])}</span></li>'''
        for item in milestones
    )
    return f"""<section class="tool-block sat-widget sat-august-widget" id="august-sat-readiness" data-sat-august-readiness
  data-regular-deadline="{esc(widget.get('regularDeadline', '2026-08-07T23:59:00-04:00'))}"
  data-late-deadline="{esc(widget.get('lateDeadline', '2026-08-11T23:59:00-04:00'))}"
  data-setup-start="{esc(widget.get('setupStart', '2026-08-17T00:00:00'))}"
  data-test-start="{esc(widget.get('testStart', '2026-08-22T00:00:00'))}"
  data-test-end="{esc(widget.get('testEnd', '2026-08-23T00:00:00'))}"
  data-score-date="{esc(widget.get('scoreDate', '2026-09-04T00:00:00'))}">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(widget.get("kicker", "Live August SAT tool"))}</span>
    <h2>{esc(widget.get("heading", "Build your August SAT readiness plan"))}</h2>
    <p class="section-intro">{esc(widget.get("intro", "Check the current registration window, then turn your device, ID, and route status into a short test-day action plan."))}</p>
  </div>
  <div class="sat-august-status" aria-live="polite">
    <span data-august-status-label>Current window</span>
    <strong data-august-status-headline>Checking the official timeline...</strong>
    <p data-august-status-detail>The live status uses College Board's published August 2026 dates.</p>
  </div>
  <ol class="sat-milestone-grid" aria-label="August 2026 SAT milestones">{milestone_cards}</ol>
  <div class="sat-widget-grid">
    <div class="sat-input-panel sat-date-inputs">
      <label>Are you registered for August 22?
        <span>Choose the closest answer. The tool does not access your College Board account.</span>
        <select data-august-registration>
          <option value="registered">Yes, I am registered</option>
          <option value="not_registered">No, not yet</option>
          <option value="unsure">I need to confirm</option>
        </select>
      </label>
      <label>What is your Bluebook status?
        <span>Exam setup and the admission ticket become available 1-5 days before test day.</span>
        <select data-august-device>
          <option value="ready">Installed, signed in, and device tested</option>
          <option value="installed">Installed, but not fully checked</option>
          <option value="not_ready">Not installed or login unresolved</option>
          <option value="borrowed">Using a College Board loaned device</option>
        </select>
      </label>
      <label>Is your physical photo ID ready?
        <span>The name must match the admission ticket; digital IDs are not accepted.</span>
        <select data-august-id>
          <option value="ready">Yes, physical ID is ready</option>
          <option value="check">I need to verify the ID rules</option>
          <option value="missing">No acceptable physical ID yet</option>
        </select>
      </label>
      <label>Is your test-center route confirmed?
        <span>Use the admission ticket for the center address and arrival time.</span>
        <select data-august-route>
          <option value="ready">Yes, route and ride are confirmed</option>
          <option value="check">Not yet</option>
        </select>
      </label>
      <button type="button" data-august-plan-button>Build my final readiness plan</button>
    </div>
    <aside class="sat-result-panel sat-date-result" aria-live="polite">
      <span>Your next steps</span>
      <strong data-august-plan-headline>Answer four questions to get a plan</strong>
      <p data-august-plan-reason>The result separates deadline risk from test-day readiness.</p>
      <ol class="sat-august-plan" hidden data-august-plan-steps></ol>
      <div class="sat-plan-actions">
        <button type="button" disabled data-august-plan-save>Save this plan</button>
        <a href="{esc(calendar.get('filename', 'sat-august-22-2026-timeline.ics'))}" download data-resource-download="{esc(calendar.get('resource', 'sat_august_2026_timeline'))}" data-august-calendar>Download key dates</a>
        <a href="{esc(widget.get('registrationUrl', 'https://satsuite.collegeboard.org/dates/august-22-2026-sat-test-date'))}" target="_blank" rel="noopener" data-august-register>Check official time</a>
      </div>
      <p class="sat-saved-status" hidden data-august-saved-status></p>
      <p class="sat-widget-note">No account, score, ID number, or personal information is requested. Confirm accommodations, center details, and the exact arrival instruction on your admission ticket.</p>
    </aside>
  </div>
</section>"""


def render_sat_superscore_comparison():
    sittings = []
    for number in range(1, 4):
        required = " required" if number == 1 else ""
        optional = " (optional)" if number > 1 else ""
        sittings.append(f"""<fieldset class="sat-superscore-sitting" data-superscore-sitting>
        <legend>Sitting {number}{optional}</legend>
        <label>Reading and Writing<input type="number" inputmode="numeric" min="200" max="800" step="10"{required}></label>
        <label>Math<input type="number" inputmode="numeric" min="200" max="800" step="10"{required}></label>
      </fieldset>""")
    return f"""<section class="tool-block sat-widget" id="sat-superscore-compare" data-sat-superscore>
  <div class="tool-section-head">
    <h2>Compare up to three official SAT sittings</h2>
    <p class="section-intro">Use the two reported section scores for each date (200 to 800, in tens). Do not enter PSAT or practice scores.</p>
  </div>
  <div class="sat-widget-grid">
    <form class="sat-input-panel sat-superscore-form" autocomplete="off" novalidate>
      {"".join(sittings)}
      <label class="sat-superscore-policy">College evaluation policy
        <select data-superscore-policy>
          <option value="unknown">Not verified</option>
          <option value="combined">Combines highest sections</option>
          <option value="single">Uses a single test date</option>
        </select>
      </label>
      <div class="sat-plan-actions sat-superscore-actions">
        <button type="submit">Compare scores</button>
        <button type="reset">Clear scores</button>
      </div>
    </form>
    <aside class="sat-result-panel sat-superscore-result" aria-label="SAT score comparison" aria-live="polite" tabindex="-1">
      <p data-superscore-status>Enter the two scores from sitting 1 to begin.</p>
      <dl>
        <div><dt>Best single-date total</dt><dd><strong data-superscore-single>--</strong><span data-superscore-single-source></span></dd></div>
        <div><dt>Highest sections combined</dt><dd><strong data-superscore-combined>--</strong><span data-superscore-combined-source></span></dd></div>
      </dl>
      <p data-superscore-guidance></p>
      <p class="sat-widget-note">This comparison does not send scores or save the numbers you enter. College Board sends complete test dates, and each college sets its reporting requirements.</p>
    </aside>
  </div>
  <noscript><p>Use the worked score comparison below if the interactive form is unavailable.</p></noscript>
</section>"""


def render_sat_arrival_timing():
    return """<section class="tool-block sat-widget" id="sat-arrival-plan" aria-labelledby="sat-arrival-heading" data-sat-arrival>
  <div class="tool-section-head">
    <h2 id="sat-arrival-heading">Work backward from your confirmed arrival time</h2>
    <p class="section-intro">Use the arrival time from your admission ticket, loaner instructions, or school. Do not enter the doors-close time or the test start time instead.</p>
  </div>
  <div data-arrival-controls hidden>
    <div class="sat-widget-grid">
      <form class="sat-input-panel sat-arrival-form" autocomplete="off" novalidate>
        <label>Confirmed arrival time <span>Test site's local time</span><input type="time" step="60" required data-arrival-time></label>
        <label>Travel to the site <span>Minutes</span><input type="number" inputmode="numeric" min="0" max="720" step="1" required data-arrival-travel></label>
        <label>Parking and walking <span>Minutes</span><input type="number" inputmode="numeric" min="0" max="180" step="1" required data-arrival-walk></label>
        <label>Extra buffer <span>Minutes</span><input type="number" inputmode="numeric" min="0" max="180" step="1" required data-arrival-buffer></label>
        <button type="submit">Calculate departure</button>
      </form>
      <aside class="sat-result-panel" aria-label="Arrival plan">
        <p role="status" data-arrival-status>Enter your confirmed arrival time and the three durations.</p>
        <ol class="sat-goal-plan" data-arrival-result hidden>
          <li><strong>Leave by</strong><span data-arrival-depart></span></li>
          <li><strong>Reach the site</strong><span data-arrival-site></span></li>
          <li><strong>Reach check-in area</strong><span data-arrival-target></span></li>
        </ol>
        <p class="sat-widget-note">An early target may mean waiting outside until staff open the doors. These are route estimates, not check-in or dismissal times.</p>
      </aside>
    </div>
  </div>
  <noscript><p>Subtract your travel, walking time, and buffer from the confirmed arrival time. See the worked examples below.</p></noscript>
</section>"""


def render_tool_widget(tool):
    widget = tool.get("toolWidget")
    if not widget:
        return ""
    kind = widget.get("type")
    if kind == "dmvTestDayChecklist":
        return render_dmv_checklist_widget(widget)
    if kind == "virginiaKnowledgeRetest":
        return render_virginia_knowledge_retest()
    if kind == "satDatePlanner":
        return render_sat_date_planner(tool, widget)
    if kind == "satAugustReadiness":
        return render_sat_august_readiness(tool, widget)
    if kind == "satSuperscoreComparison":
        return render_sat_superscore_comparison()
    if kind == "satArrivalTiming":
        return render_sat_arrival_timing()
    if kind == "satReviewRecord":
        note = "\n".join(widget["lines"])
        records = "".join(
            f'<article><h3>{esc(record["heading"])}</h3><p>{esc(record["question"])}</p>'
            f'<dl class="contrast-reasoning">'
            + "".join(f'<dt>{esc(label)}</dt><dd>{esc(value)}</dd>' for label, value in record["entries"])
            + '</dl></article>'
            for record in widget["examples"]
        )
        return f"""<section class="tool-block" id="sat-review-record" aria-labelledby="sat-review-record-heading" data-sat-review-record>
  <h2 id="sat-review-record-heading">Blank review record</h2>
  <p class="section-intro" id="sat-review-record-intro">Use one record per missed, guessed, or slow question. Fill it out in your own notes, not on this page.</p>
  <textarea id="sat-review-record-template" aria-labelledby="sat-review-record-heading" aria-describedby="sat-review-record-intro" rows="{len(widget["lines"])}" readonly>{esc(note)}</textarea>
  <button type="button" data-sat-review-copy hidden>Copy blank record</button>
  <p role="status" data-sat-review-copy-status></p>
</section>
<section class="worked-examples" aria-labelledby="sat-review-examples-heading">
  <h2 id="sat-review-examples-heading">Two filled review records</h2>
  <p>These original examples show what to write after a Math miss and a correct Reading and Writing guess.</p>
  {records}
</section>
<section class="content-section">
  <h2>Find the next official drill</h2>
  <ol>
    <li>In <a href="https://mypractice.collegeboard.org/">My Practice</a>, open the Score Details for your completed Bluebook practice test. Under Review, check why your choice failed and why the right one worked.</li>
    <li>For a set based on the whole test, choose Get Tailored Practice in My Practice. To practice one skill from your record, use the <a href="https://satsuite.collegeboard.org/practice/student-question-bank">Student Question Bank</a> and filter by SAT, section, domain, and skill.</li>
    <li>Save a few unseen questions for a later check. If the same mistake returns, practice that skill again. If you can explain the reasoning on new questions, try a mixed set under time.</li>
  </ol>
</section>"""
    if kind == "apCreditNote":
        note = "\n".join(widget["lines"])
        return f"""<section class="tool-block" id="ap-credit-note" aria-labelledby="ap-credit-note-heading">
  <h2 id="ap-credit-note-heading">AP credit advising note</h2>
  <p class="section-intro" id="ap-credit-note-intro">Copy one blank note per college and exam. Fill it out in your own notes before changing your class schedule.</p>
  <label for="ap-credit-note-template">Blank advising note</label>
  <textarea id="ap-credit-note-template" aria-describedby="ap-credit-note-intro" rows="{len(widget["lines"])}" readonly>{esc(note)}</textarea>
</section>"""
    if kind == "satScoreCalculator":
        return f"""<section class="tool-block sat-widget" data-sat-score-calculator>
  <div class="tool-section-head">
    <span class="eyebrow">{esc(widget.get("kicker", "SAT score tool"))}</span>
    <h2>{esc(widget["heading"])}</h2>
    <p class="section-intro">{esc(widget["intro"])} <a href="https://mypractice.collegeboard.org/">Find your scores in My Practice</a>.</p>
  </div>
  <div class="sat-widget-grid">
    <form class="sat-input-panel" novalidate>
      <label>Reading and Writing score <span>200 to 800</span><input type="number" inputmode="numeric" min="200" max="800" step="10" required data-sat-rw></label>
      <label>Math score <span>200 to 800</span><input type="number" inputmode="numeric" min="200" max="800" step="10" required data-sat-math></label>
      <label>Target total score <span>400 to 1600</span><input type="number" inputmode="numeric" min="400" max="1600" step="10" required data-sat-target></label>
      <button type="submit">Calculate score gap</button>
    </form>
    <aside class="sat-result-panel" aria-live="polite">
      <span>Practice total</span>
      <strong data-sat-total>--</strong>
      <p data-sat-score-status>Enter both practice section scores and your target.</p>
      <div class="sat-band-grid">
        <div><span>Target gap</span><strong data-sat-gap>--</strong></div>
        <div><span>R&amp;W if Math holds</span><strong data-sat-rw-needed>--</strong></div>
        <div><span>Math if R&amp;W holds</span><strong data-sat-math-needed>--</strong></div>
      </div>
      <p class="sat-widget-note">A section score above 800 is not possible. These are planning calculations, not test-day predictions.</p>
    </aside>
  </div>
</section>"""
    if kind == "satGoalPlanner":
        return f"""<section class="tool-block sat-widget" id="sat-goal-planner" data-sat-goal-planner>
  <div class="tool-section-head">
    <span class="eyebrow">{esc(widget.get("kicker", "SAT planning tool"))}</span>
    <h2>{esc(widget.get("heading", "SAT score goal planner"))}</h2>
    <p class="section-intro">{esc(widget.get("intro", "Compare your current score, target score, and timeline to decide whether the goal needs a maintenance plan, focused sprint, or a longer runway."))}</p>
  </div>
  <div hidden data-goal-controls><div class="sat-widget-grid">
    <div class="sat-input-panel">
      <label>Current total score <span>400 to 1600</span><input type="number" min="400" max="1600" step="10" value="1180" required data-goal-current></label>
      <label>Target total score <span>400 to 1600</span><input type="number" min="400" max="1600" step="10" value="1350" required data-goal-target></label>
      <label>Weeks until test day <span>1 to 24</span><input type="number" min="1" max="24" value="8" required data-goal-weeks></label>
      <label>Study hours per week <span>1 to 30</span><input type="number" min="1" max="30" value="6" required data-goal-hours></label>
      <button type="button" data-goal-button>Build my weekly plan</button>
    </div>
    <aside class="sat-result-panel" aria-live="polite">
      <span>Planning readout</span>
      <strong data-goal-headline>Loading...</strong>
      <p data-goal-next-step>Use the weekly gap as a planning reference, not a score prediction.</p>
      <div class="sat-band-grid">
        <div><span>Score gap</span><strong data-goal-gap>--</strong></div>
        <div><span>Weekly gap reference</span><strong data-goal-weekly>--</strong></div>
        <div><span>Total hours</span><strong data-goal-total-hours>--</strong></div>
      </div>
      <p>Suggested weekly study budget. Split each block as needed.</p>
      <ol class="sat-goal-plan" data-goal-plan aria-label="Weekly study budget"></ol>
      <div class="sat-plan-actions">
        <button type="button" data-goal-save>Save this plan</button>
        <a href="sat-practice-test-review-template.html#sat-review-record">Open review record</a>
        <a href="https://satsuite.collegeboard.org/practice/student-question-bank">Find official practice by skill</a>
      </div>
      <p class="sat-saved-status" hidden data-goal-saved-status></p>
      <p class="sat-widget-note">This planner is a study workload tool, not a prediction or guarantee.</p>
    </aside>
  </div></div>
  <noscript>
    <p>Example week with 1 hour: spend 15 minutes reviewing a repeated mistake, 30 minutes practicing that skill, and 15 minutes checking new questions without notes.</p>
    <p><a href="sat-practice-test-review-template.html#sat-review-record">Open the review record</a> or <a href="https://satsuite.collegeboard.org/practice/student-question-bank">find official practice by skill</a>.</p>
  </noscript>
</section>"""
    return ""


def render_virginia_knowledge_retest():
    return """<section class="tool-block" id="virginia-knowledge-retest" aria-labelledby="virginia-retest-heading">
  <div class="tool-section-head">
    <h2 id="virginia-retest-heading">Find your earliest Virginia knowledge-test retake date</h2>
    <p class="section-intro">For a failed official Virginia knowledge exam, not a practice quiz or a driving skills test.</p>
  </div>
  <div class="requirements-grid">
    <div data-va-retest-controls hidden>
      <form class="requirements-control" novalidate>
        <label>Age group
          <select data-va-retest-age>
            <option value="">Choose your situation</option>
            <option value="minor">Still under 18 when retaking</option>
            <option value="adult">Already 18 or older when you failed</option>
            <option value="turning">Turning 18 before the next attempt</option>
          </select>
        </label>
        <label>Official knowledge exams failed
          <select data-va-retest-failures>
            <option value="">Choose the number of failures</option>
            <option value="one-two">One or two</option>
            <option value="three-plus">Three or more</option>
          </select>
        </label>
        <label>Date of most recent failure <input type="date" data-va-retest-date aria-describedby="virginia-retest-date-hint"></label>
        <small id="virginia-retest-date-hint">Use the date on your official exam record.</small>
        <button type="submit" class="quiz-nav-button primary">Check retake timing</button>
        <p role="status" data-va-retest-result>Choose your situation to check your next step.</p>
      </form>
    </div>
    <aside class="requirements-control">
      <h3>Retake rules before you book</h3>
      <p><strong>Under 18:</strong> Leave 15 full days after the failure. The DMV's example is January 1 failure, January 17 earliest retake.</p>
      <p><strong>18 or older:</strong> Virginia allows one attempt per day.</p>
      <p><strong>After three failures, any age:</strong> Complete the classroom portion of a Virginia-approved driver training program after your third failure and present the certificate to DMV before retesting.</p>
      <p>Reapply with the required documents and confirm office hours. An earliest date is not a booking or approval.</p>
      <a class="info-card-link" href="https://www.dmv.virginia.gov/licenses-ids/exams/know-exam">Virginia DMV knowledge exam and retake rules</a>
      <a class="info-card-link" href="https://www.dmv.virginia.gov/licenses-ids/training/driver-training-schools">Virginia-approved driver training schools</a>
    </aside>
  </div>
</section>"""


def render_dmv_checklist_widget(widget):
    states = widget.get("states", [])
    items = widget.get("items", [])
    guides = {r["state"]: r["practice-url"] for r in dmv_workbench_routes()}

    def permit_detail_attr(state):
        detail = state.get("firstPermitDetail")
        return f' data-first-permit-detail="{esc(detail)}"' if detail else ""

    options = "".join(
        f'<option value="{esc(state["value"])}" data-manual-label="{esc(state["manualLabel"])}" data-manual-url="{esc(state["manualUrl"])}" data-real-id-url="{esc(state.get("realIdUrl", ""))}" data-first-permit-source-url="{esc(state.get("firstPermitSourceUrl", ""))}"{permit_detail_attr(state)} data-practice-url="{guides[state["value"]]}#practice" data-sign-url="{guides[state["value"]]}#sign-check" data-format="{esc(state["format"])}" data-focus="{esc(state["focus"])}" data-agency="{esc(state.get("agency", "State agency"))}" data-documents="{esc(state.get("documents", ""))}" data-appointment="{esc(state.get("appointment", ""))}" data-retake="{esc(state.get("retake", ""))}">{esc(state["label"])}</option>'
        for state in states
    )
    checklist_items = "".join(
        f"""<li><label><input type="checkbox" value="{esc(item["id"])}" data-dmv-check> <span><strong>{esc(item["label"])}</strong><em>{esc(item["text"])}</em></span></label></li>"""
        for item in items
    )
    document_cards = "".join(
        f"""<article><span>{esc(item.get("label", ""))}</span><strong>{esc(item["title"])}</strong><p>{esc(item["text"])}</p></article>"""
        for item in widget.get("documentGroups", [])
    )
    document_map = f"""<div class="dmv-document-map" id="documents-map">
      <h3>What to bring checklist map</h3>
      <div class="dmv-document-grid">{document_cards}</div>
    </div>""" if document_cards else ""
    document_pack = render_dmv_document_pack(widget.get("documentPlanner"), states)
    guide_only_routes = "".join(
        f'<template data-dmv-checklist-guide-state="{esc(route["state"])}" '
        f'data-label="{esc(route["label"])}" data-permit-steps-url="{esc(route["checklist-url"])}"></template>'
        for route in dmv_workbench_routes() if route["checklist-available"] == "false"
    )
    return f"""<section class="tool-block dmv-checklist-widget" id="dmv-checklist" data-dmv-checklist>
  <div class="tool-section-head">
    <span class="eyebrow">{esc(widget.get("kicker", "Interactive checklist"))}</span>
    <h2>{esc(widget.get("heading", "DMV test-day readiness checklist"))}</h2>
    <p class="section-intro">{esc(widget.get("intro", "Check the official state source and prepare for your visit."))}</p>
  </div>
  <section class="dmv-checklist-fallback" data-dmv-checklist-alternative hidden aria-labelledby="dmv-checklist-alternative-title">
    <h3 id="dmv-checklist-alternative-title">No saved checklist for this state</h3>
    <p>Confirm your documents and visit details with your state's permit steps.</p>
    <p><a href="dmv-practice.html#state-paths" data-dmv-checklist-guide-link>Browse state permit guides</a></p>
    <div class="dmv-checklist-buttons"><button type="button" data-dmv-checklist-open-saved>Choose a saved checklist</button></div>
    {guide_only_routes}
  </section>
  <div id="manual-finder">
  <div class="dmv-checklist-fallback" data-dmv-checklist-fallback>
    <h3>Before your permit visit</h3>
    <ol>
      <li>Confirm whether the appointment is for the knowledge test, permit issuance after a pass, or renewal or transfer.</li>
      <li>Check your state's accepted identity, residence and application documents. Confirm any school, course or consent forms for your age.</li>
      <li>If you already passed, confirm how the agency gets the official test result. A practice score is not proof of passing.</li>
      <li>Check the location, payment and vision instructions before you leave. Ask the agency how to reschedule or retest if needed.</li>
    </ol>
    <p><a href="#document-pack-builder">Official permit sources by state</a></p>
  </div>
  <div class="dmv-checklist-grid" data-dmv-checklist-controls hidden>
    <aside class="dmv-source-panel">
      <label>Choose state <select data-dmv-checklist-state>{options}</select></label>
      <div class="dmv-source-card">
        <span>Official source</span>
        <strong data-dmv-manual-label>Choose a state</strong>
        <p data-dmv-exam-format>Use the official state source for final testing details.</p>
        <p data-dmv-focus-area></p>
      </div>
      <div class="dmv-state-prep">
        <article><span data-dmv-agency-name>State agency</span><strong>Documents</strong><p data-dmv-document-hint>Confirm ID, residency, forms, and fees with the official source.</p></article>
        <article><span>Visit plan</span><strong>Appointment and fees</strong><p data-dmv-appointment-hint>Check appointment, payment, and arrival instructions before you leave.</p></article>
        <article><span>Backup plan</span><strong>Retake rule</strong><p data-dmv-retake-hint>Know what happens if you need another attempt.</p></article>
      </div>
      <div class="dmv-state-actions">
        <a href="#" data-dmv-manual-link target="_blank" rel="noopener">Open official source</a>
        <a href="dmv-practice.html#state-paths" data-dmv-permit-link hidden>State rules</a>
        <a href="road-signs-practice-test.html#practice" data-dmv-sign-link>Road signs</a>
      </div>
      <div class="dmv-readiness-score">
        <span>Checklist marked</span>
        <strong data-dmv-ready-score>0%</strong>
        <p data-dmv-ready-message>Start by opening the official state source.</p>
      </div>
    </aside>
    <div class="dmv-checklist-panel">
      <ul class="dmv-checklist-items">{checklist_items}</ul>
      <div class="dmv-checklist-footer">
        <p data-dmv-next-step>First unchecked item will appear here.</p>
        <div class="dmv-checklist-buttons">
          <button type="button" data-dmv-copy-checklist>Copy plan</button>
          <button type="button" data-dmv-print-checklist>Print plan</button>
          <button type="button" data-dmv-checklist-reset>Reset</button>
        </div>
      </div>
    </div>
  </div>
  </div>
  {document_pack}
  {document_map}
</section>
<section class="dmv-print-plan" data-dmv-print-plan aria-labelledby="dmv-print-title">
  <p class="dmv-print-brand">TestDayTools | Independent practice resource</p>
  <h2 id="dmv-print-title" data-dmv-print-title>DMV test-day plan</h2>
  <p data-dmv-print-format></p>
  <p class="dmv-print-source"><strong>Official source:</strong> <a data-dmv-print-source></a></p>
  <div class="dmv-print-visit">
    <p><strong>Appointment date and time:</strong> _______________________</p>
    <p><strong>Office or testing location:</strong> _______________________</p>
  </div>
  <div class="dmv-print-columns">
    <div>
      <h3>Permit test-day checks</h3>
      <p data-dmv-print-check-count></p>
      <ul data-dmv-print-checks></ul>
    </div>
    <div data-dmv-print-pack hidden>
      <h3 data-dmv-print-pack-title>Document pack</h3>
      <p data-dmv-print-pack-detail></p>
      <p data-dmv-print-pack-count></p>
      <ul data-dmv-print-pack-items></ul>
    </div>
  </div>
  <div class="dmv-print-notes" data-dmv-print-notes>
    <h3>Check with the state before you go</h3>
    <p><strong>Documents:</strong> <span data-dmv-print-documents></span></p>
    <p><strong>Appointment and fees:</strong> <span data-dmv-print-appointment></span></p>
    <p><strong>Retake:</strong> <span data-dmv-print-retake></span></p>
  </div>
  <p class="dmv-print-foot">Marks are your preparation notes, not proof of eligibility. Verify accepted documents for your applicant path.</p>
</section>"""


def render_dmv_document_fallback(planner, states):
    rows = []
    for state in states:
        label = state["label"]
        permit = state.get("firstPermitSourceUrl")
        if not permit:
            rows.append(f'<li><strong>{esc(label)}:</strong> <a data-dmv-static-source href="{esc(state["manualUrl"])}">{esc(state["manualLabel"])}</a></li>')
            continue

        checks = []
        for item in planner.get("items", []):
            local = item if item.get("state") == state["value"] else item.get("stateOverrides", {}).get(state["value"])
            if not local:
                continue
            scopes = local.get("scopes", ["all"])
            if not {"first-permit", "minor", "all"}.intersection(scopes):
                continue
            age = "Under 18: " if scopes == ["minor"] else ""
            checks.append(f'<li><strong>{age}{esc(local["label"])}:</strong> {esc(local["text"])}</li>')

        heading = state.get("firstPermitHeading", f"{label} learner permit")
        source_label = state.get("firstPermitSourceLabel", f"{label} permit instructions")
        adult = state.get("adultLicenseSource")
        adult_link = f'\n  <p><a href="{esc(adult["url"])}">{esc(adult["label"])}</a></p>' if adult else ""
        rows.append(f"""<li><details>
  <summary>{esc(heading)}</summary>
  <p><a data-dmv-static-source href="{esc(permit)}">{esc(source_label)}</a></p>
  <ul>{"".join(checks)}</ul>{adult_link}
</details></li>""")

    return f"""<div class="dmv-checklist-fallback" data-dmv-checklist-fallback>
    <h3>Official permit sources by state</h3>
    <p>Use your state's source to confirm the accepted documents, not another state's checklist.</p>
    <ul>{"".join(rows)}</ul>
  </div>"""


def render_dmv_document_pack(planner, states):
    if not planner:
        return ""
    applicant_options = "".join(
        f'<option value="{esc(item["id"])}" data-pack-detail="{esc(item["detail"])}">{esc(item["label"])}</option>'
        for item in planner.get("applicantTypes", [])
    )
    def render_item(item, state="", replaces=""):
        scopes = " ".join(item.get("scopes", ["all"]))
        state_attrs = f' data-state="{esc(state)}" data-replaces="{esc(replaces)}" hidden' if state else ""
        excluded_states = " ".join(item.get("excludeStates", []))
        excluded_attr = f' data-excluded-states="{esc(excluded_states)}"' if excluded_states else ""
        return f"""<li data-dmv-pack-row data-item-id="{esc(item["id"])}" data-scopes="{esc(scopes)}"{state_attrs}{excluded_attr}>
  <label><input type="checkbox" value="{esc(item["id"])}" data-dmv-pack-item>
    <span><strong>{esc(item["label"])}</strong><em>{esc(item["text"])}</em></span>
  </label>
</li>"""

    document_items = []
    for item in planner.get("items", []):
        document_items.append(render_item(item, item.get("state", "")))
        document_items.extend(
            render_item(override, state, item["id"])
            for state, override in item.get("stateOverrides", {}).items()
        )
    default_state = states[0] if states else {}
    default_source = default_state.get("manualUrl", "#")
    default_agency = default_state.get("agency", "State agency")
    return f"""<div class="dmv-document-pack" id="document-pack-builder">
  {render_dmv_document_fallback(planner, states)}
  <div data-dmv-checklist-controls hidden>
  <div class="tool-section-head compact">
    <span class="eyebrow">{esc(planner.get("kicker", "Document pack"))}</span>
    <h3>{esc(planner.get("heading", "Build a DMV document pack"))}</h3>
    <p class="section-intro">{esc(planner.get("intro", "Choose an applicant path, then turn the common document categories into a printable plan. Confirm exact accepted documents with the official source."))}</p>
  </div>
  <div class="dmv-pack-grid">
    <aside class="dmv-pack-controls">
      <label>Applicant path <select data-dmv-pack-type>{applicant_options}</select></label>
      <div class="dmv-source-card">
        <span data-dmv-pack-agency>{esc(default_agency)}</span>
        <strong data-dmv-pack-title>Document pack builder</strong>
        <p data-dmv-pack-summary>Choose a state and applicant path, then check the document categories you have confirmed.</p>
      </div>
      <a href="{esc(default_source)}" target="_blank" rel="noopener" data-dmv-pack-official>Open official document source</a>
    </aside>
    <div class="dmv-pack-panel">
      <ul class="dmv-pack-list">{"".join(document_items)}</ul>
      <div class="dmv-checklist-footer">
        <p data-dmv-pack-next>Start with the official source, then mark the documents you have ready.</p>
        <div class="dmv-checklist-buttons">
          <button type="button" data-dmv-copy-pack>Copy document pack</button>
          <button type="button" data-dmv-reset-pack>Reset pack</button>
        </div>
      </div>
    </div>
  </div>
  </div>
</div>"""


def render_exam_brief(tool):
    brief = tool.get("examBrief")
    if not brief:
        return ""
    facts = "".join(
        f'<article><span>{esc(item["label"])}</span><strong>{esc(item["value"])}</strong><p>{esc(item.get("note", ""))}</p></article>'
        for item in brief.get("facts", [])
    )
    path = "".join(
        f'<li><span>{esc(item["step"])}</span><strong>{esc(item["title"])}</strong><p>{esc(item["text"])}</p></li>'
        for item in brief.get("path", [])
    )
    return f"""<section class="exam-brief">
  <div class="exam-brief-head">
    <p class="eyebrow">{esc(brief.get("kicker", "Exam snapshot"))}</p>
    <h2>{esc(brief["heading"])}</h2>
    <p class="section-intro">{esc(brief.get("intro", ""))}</p>
  </div>
  <div class="exam-stat-grid">{facts}</div>
  <ol class="study-path-grid">{path}</ol>
</section>"""


def render_sign_library(tool):
    library = tool.get("signLibrary")
    if not library:
        return ""
    groups = []
    for group in library.get("groups", []):
        signs = []
        for item in group.get("signs", []):
            svg = SIGN_SVGS.get(item["image"], "")
            if not svg:
                continue
            visual = (
                f'<div class="sign-thumb">{render_road_sign_image(item["image"], item["title"])}</div>'
                if tool.get("slug") == ROAD_SIGN_PICTURE_SLUG
                else f'<div class="sign-thumb" role="img" aria-label="{esc(item["title"])}">{svg}</div>'
            )
            signs.append(f"""<article class="sign-tile">
  {visual}
  <div><strong>{esc(item["title"])}</strong><p>{esc(item["meaning"])}</p></div>
</article>""")
        groups.append(f"""<article class="sign-group">
  <div class="sign-group-head">
    <span>{esc(group["label"])}</span>
    <p>{esc(group["text"])}</p>
  </div>
  <div class="sign-mini-grid">{"".join(signs)}</div>
</article>""")
    return f"""<section class="sign-library" id="sign-library">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(library.get("kicker", "Road sign library"))}</span>
    <h2>{esc(library["heading"])}</h2>
    <p class="section-intro">{esc(library.get("intro", ""))}</p>
  </div>
  <div class="sign-library-grid">{"".join(groups)}</div>
</section>"""


def sign_lookup_drills(tool):
    drills = {}
    for mode in sorted(tool.get("quizModes", []), key=quiz_question_count, reverse=True):
        for question in quiz_questions(mode["quiz"], mode):
            if (image := question.get("image")) and image not in drills:
                params = urlencode({"mode": mode["id"], "focus": question.get("category", "Permit basics")})
                drills[image] = f'{tool["slug"]}.html?{params}#practice'
    return drills


def render_sign_lookup(tool):
    library = tool.get("signLibrary")
    if not library:
        return ""
    local_drills = sign_lookup_drills(tool)
    national_drills = sign_lookup_drills(TOOL_BY_SLUG[ROAD_SIGN_PICTURE_SLUG])
    regulatory_drills = sign_lookup_drills(TOOL_BY_SLUG["regulatory-traffic-signs-practice-test"])
    cards = []
    filters = [{"label": "All", "value": "all"}]
    seen_filters = {"all"}
    for group in library.get("groups", []):
        group_label = group.get("label", "Signs")
        filter_value = group_label.lower().split()[0].replace(",", "")
        if filter_value and filter_value not in seen_filters:
            filters.append({"label": group_label, "value": filter_value})
            seen_filters.add(filter_value)
        for item in group.get("signs", []):
            svg = SIGN_SVGS.get(item["image"], "")
            if not svg:
                continue
            image_key = item.get("image", "")
            label = ""
            href = local_drills.get(image_key)
            if href:
                label = "Practice this group"
            elif href := national_drills.get(image_key):
                label = "Practice in the national picture quiz"
            elif href := regulatory_drills.get(image_key):
                label = "Practice in the national regulatory quiz"
            elif image_key == "right-turn-only" and (href := local_drills.get("no-right-turn")):
                label = "Practice related turn signs"
            practice_link = f'<a href="{esc(href)}">{esc(label)}</a>' if href else ""
            query = " ".join([group_label, item["title"], item["meaning"], image_key, SIGN_SEARCH_ALIASES.get(image_key, "")]).strip()
            cards.append(f"""<article class="sign-lookup-card" data-sign-card data-sign-filter-key="{esc(filter_value)}" data-sign-query="{esc(query.lower())}">
  <div class="sign-thumb" role="img" aria-label="{esc(item["title"])}">{svg}</div>
  <div>
    <span>{esc(group_label)}</span>
    <strong>{esc(item["title"])}</strong>
    <p>{esc(item["meaning"])}</p>
    {practice_link}
  </div>
</article>""")
    if not cards:
        return ""
    filter_buttons = "".join(
        f'<button type="button" class="{"is-active" if item["value"] == "all" else ""}" data-sign-filter="{esc(item["value"])}">{esc(item["label"])}</button>'
        for item in filters
    )
    return f"""<section class="sign-lookup" id="sign-meaning-finder" data-sign-lookup>
  <div class="tool-section-head">
    <span class="eyebrow">Sign meaning finder</span>
    <h2>Search road sign meanings before you quiz</h2>
    <p class="section-intro">Type a sign name, action, color, or hazard to find the meaning quickly, then jump into the matching practice group.</p>
  </div>
  <div class="sign-lookup-toolbar">
    <label>Find a sign <input type="search" placeholder="Try stop, yield, merge, school, speed..." data-sign-search></label>
    <div class="sign-lookup-filters" aria-label="Sign category filters">{filter_buttons}</div>
    <p data-sign-count>{len(cards)} signs shown</p>
  </div>
  <div class="sign-lookup-grid">{"".join(cards)}</div>
  <p class="sign-lookup-empty" data-sign-empty hidden>No matching sign yet. Try a simpler word such as stop, merge, speed, school, or work.</p>
</section>"""


def render_exam_details(tool):
    details = tool.get("examDetails")
    if not details:
        return ""
    cards = []
    for item in details.get("items", []):
        link = f'<a class="info-card-link" href="{esc(item["href"])}">{esc(item["cta"])}</a>' if item.get("href") and item.get("cta") else ""
        cards.append(f'<article><span>{esc(item["label"])}</span><strong>{esc(item["value"])}</strong><p>{esc(item.get("text", ""))}</p>{link}</article>')
    return f"""<section class="exam-details" id="official-details">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(details.get("kicker", "Real test details"))}</span>
    <h2>{esc(details["heading"])}</h2>
    <p class="section-intro">{esc(details.get("intro", ""))}</p>
  </div>
  <div class="exam-detail-grid">{"".join(cards)}</div>
</section>"""


def render_topic_cards(tool):
    topics = tool.get("practiceTopics")
    if not topics:
        return ""
    cards = "".join(
        f'<article><span>{esc(item["label"])}</span><strong>{esc(item["title"])}</strong><p>{esc(item["text"])}</p><em>{esc(item.get("review", ""))}</em></article>'
        for item in topics.get("items", [])
    )
    return f"""<section class="practice-topics" id="practice-topics">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(topics.get("kicker", "Practice by topic"))}</span>
    <h2>{esc(topics["heading"])}</h2>
    <p class="section-intro">{esc(topics.get("intro", ""))}</p>
  </div>
  <div class="topic-grid">{cards}</div>
</section>"""


def render_sign_study(tool):
    study = tool.get("signStudy")
    if not study:
        return ""
    review = study.get("reviewLink")
    review_link = (
        f'\n    <p><a class="info-card-link" href="{esc(review["href"])}">{esc(review["label"])}</a></p>' if review else ""
    )
    groups = []
    for group in study.get("groups", []):
        items = "".join(f'<li>{esc(item)}</li>' for item in group.get("items", []))
        groups.append(f"""<article>
  <span>{esc(group["label"])}</span>
  <strong>{esc(group["title"])}</strong>
  <p>{esc(group.get("text", ""))}</p>
  <ul>{items}</ul>
</article>""")
    group_grid = f'\n  <div class="sign-study-grid">{"".join(groups)}</div>' if groups else ""
    shared_reference = (
        f'\n  <p><a class="info-card-link" href="{ROAD_SIGN_SHAPES_SLUG}.html#shape-reference">Compare common signs, markings, and signals</a></p>'
        if study.get("sharedReference") else ""
    )
    return f"""<section class="sign-study" id="sign-study">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(study.get("kicker", "Sign study guide"))}</span>
    <h2>{esc(study["heading"])}</h2>
    <p class="section-intro">{esc(study.get("intro", ""))}</p>{review_link}
  </div>{group_grid}{shared_reference}
</section>"""


def render_sign_focus_shortcuts(tool):
    shortcuts = resolve_sign_focus_shortcuts(tool)
    if not shortcuts:
        return ""
    slug = tool.get("slug", "")
    cards = []
    for item in shortcuts.get("items", []):
        focus = item.get("focus", "")
        if item.get("href"):
            href = item["href"]
        elif focus:
            href = f'{slug}.html?focus={quote(focus)}#practice'
        else:
            href = f"{slug}.html#practice"
        cards.append(f"""<a href="{esc(href)}">
  <span>{esc(item.get("label", "Focus"))}</span>
  <strong>{esc(item["title"])}</strong>
  <p>{esc(item.get("text", ""))}</p>
</a>""")
    return f"""<section class="sign-focus" id="sign-focus">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(shortcuts.get("kicker", "Focus practice"))}</span>
    <h2>{esc(shortcuts["heading"])}</h2>
    <p class="section-intro">{esc(shortcuts.get("intro", ""))}</p>
  </div>
  <div class="sign-focus-grid">{"".join(cards)}</div>
</section>"""


def render_timeline(timeline):
    if not timeline:
        return ""
    heading = timeline.get("heading", "Planning timeline")
    items = "".join(
        f'<li><span>{esc(item["label"])}</span><strong>{esc(item["title"])}</strong><p>{esc(item["text"])}</p></li>'
        for item in timeline.get("items", [])
    )
    return f'<section class="timeline-section"><h2>{esc(heading)}</h2><ol class="timeline">{items}</ol></section>'


def render_card_groups(groups):
    if not groups:
        return ""
    output = []
    for group in groups:
        anchor = f' id="{esc(group["id"])}"' if group.get("id") else ""
        intro = f'<p class="section-intro">{esc(group["intro"])}</p>' if group.get("intro") else ""
        cards = []
        for item in group.get("items", []):
            source_link = ""
            if item.get("href"):
                attrs = ' target="_blank" rel="noopener"' if is_external_url(item["href"]) else ""
                source_link = f'<a class="info-card-link" href="{esc(item["href"])}"{attrs}>{esc(item.get("cta", "Official source"))}</a>'
            cards.append(
                f'<article class="info-card"><span>{esc(item.get("label", ""))}</span><h3>{esc(item["title"])}</h3><p>{esc(item["text"])}</p>{source_link}</article>'
            )
        output.append(f'<section class="card-group"{anchor}><h2>{esc(group["heading"])}</h2>{intro}<div class="card-grid">{"".join(cards)}</div></section>')
    return "".join(output)


def render_tool_links(slugs):
    links = []
    for slug in slugs:
        if slug in ARCHIVED_SLUGS or slug in ARCHIVED_STATES or slug in MERGED_SLUGS:
            continue
        tool = TOOL_BY_SLUG[slug]
        links.append(
            f'<a href="{esc(slug)}.html"><strong>{esc(tool["title"])}</strong><span>{esc(tool["description"])}</span></a>'
        )
    return "".join(links)


def render_sources(sources, state_guide=False):
    if not sources:
        return ""
    items = "".join(f'<li><a href="{esc(src["url"])}">{esc(src["label"])}</a></li>' for src in sources)
    section_id = ' id="sources"' if state_guide else ""
    heading = "Official sources" if state_guide else "Sources"
    return f'<section class="sources"{section_id}><h2>{heading}</h2><ul>{items}</ul></section>'


def render_faq(faq):
    if not faq:
        return ""
    items = "".join(
        f'<details><summary>{esc(item["q"])}</summary><p>{esc(item["a"])}</p></details>'
        for item in faq
    )
    faq_schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": item["q"], "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
            for item in faq
        ]
    }
    return f'<section class="faq"><h2>FAQ</h2>{items}<script type="application/ld+json">{json.dumps(faq_schema, separators=(",", ":"))}</script></section>'


def render_checklist(items):
    if not items:
        return ""
    lis = "".join(f'<li><label><input type="checkbox"> <span>{esc(item)}</span></label></li>' for item in items)
    return f'<section class="tool-block"><h2>Checklist</h2><ul class="checklist">{lis}</ul></section>'


def render_ap_subject_checks(checks):
    if not checks:
        return ""
    groups = []
    for group in checks["groups"]:
        deadline = ""
        if group.get("deadline"):
            date = datetime.fromisoformat(group["deadline"])
            clock_hour = date.hour % 12 or 12
            meridiem = "p.m." if date.hour >= 12 else "a.m."
            label = f'{date:%B} {date.day}, {date.year} at {clock_hour}:{date.minute:02d} {meridiem} ET'
            deadline = f'<p><strong>Portfolio deadline:</strong> <time datetime="{esc(group["deadline"])}">{esc(label)}</time></p>'
        groups.append(
            f'<details><summary>{esc(group["label"])}</summary>{deadline}'
            f'<p><strong>Before exam day:</strong> {esc(group["before"])}</p>'
            f'<p><strong>Exam format and equipment:</strong> {esc(group["exam"])}</p></details>'
        )
    links = "".join(f'<li><a href="{esc(source["url"])}">{esc(source["label"])}</a></li>' for source in checks["sources"])
    return (
        f'<section class="faq" id="ap-subject-checks" aria-labelledby="ap-subject-checks-heading">'
        f'<h2 id="ap-subject-checks-heading">{esc(checks["heading"])}</h2>'
        f'<p class="section-intro">{esc(checks["intro"])}</p>{"".join(groups)}'
        f'<p><strong>For the audio exams above:</strong> {esc(checks["audioNote"])}</p>'
        f'<ul>{links}</ul></section>'
    )


def render_tables(tables):
    output = []
    for table in tables or []:
        headers = "".join(f"<th>{esc(h)}</th>" for h in table["headers"])
        rows = "".join("<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>" for row in table["rows"])
        anchor = f' id="{esc(table["id"])}"' if table.get("id") else ""
        output.append(f'<section class="tool-block"{anchor}><h2>{esc(table["caption"])}</h2><div class="table-wrap"><table><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table></div></section>')
    return "".join(output)


def render_countdown(countdown):
    if not countdown:
        return ""
    return f"""<section class="countdown" data-countdown="{esc(countdown["date"])}">
  <div>
    <p class="eyebrow">{esc(countdown["label"])}</p>
    <strong data-countdown-value>Loading...</strong>
  </div>
  <time datetime="{esc(countdown["date"])}">{esc(countdown["date"].split("T")[0])}</time>
</section>"""


def render_calendar_download(calendar):
    if not calendar or calendar.get("hideSection"):
        return ""
    filename = calendar["filename"]
    return f"""<section class="calendar-download" id="sat-calendar">
  <div>
    <p class="eyebrow">Free calendar file</p>
    <h2>{esc(calendar["heading"])}</h2>
    <p>{esc(calendar["text"])}</p>
  </div>
  <div class="calendar-download-actions">
    <a href="{esc(filename)}" download data-resource-download="{esc(calendar.get('resource', 'sat_dates_calendar'))}">{esc(calendar.get('buttonLabel', 'Download all 8 SAT dates (.ics)'))}</a>
    <span>Import into Google Calendar, Apple Calendar, or Outlook.</span>
  </div>
</section>"""


def ics_escape(value):
    return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def fold_ics_line(line, width=72):
    parts = []
    remaining = line
    while len(remaining) > width:
        chunk = remaining[:width]
        remaining = remaining[width:]
        if chunk.endswith(" "):
            chunk = chunk[:-1]
            remaining = f" {remaining}"
        parts.append(chunk)
    parts.append(remaining)
    return "\r\n ".join(parts)


def render_calendar_file(calendar):
    calendar_name = calendar.get("name", "SAT Test Dates 2026-2027")
    calendar_description = calendar.get("description", "Confirmed College Board weekend SAT dates and registration deadline entries.")
    source_url = calendar.get("sourceUrl", "https://satsuite.collegeboard.org/sat/dates-deadlines")
    dtstamp = calendar.get("dtstamp", "20260714T000000Z")
    uid_prefix = calendar.get("uidPrefix", "sat")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//TestDayTools//{ics_escape(calendar_name)}//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{ics_escape(calendar_name)}",
        f"X-WR-CALDESC:{ics_escape(calendar_description)}",
    ]
    for event in calendar.get("events", []):
        start = datetime.strptime(event["date"], "%Y-%m-%d")
        end = start + timedelta(days=1)
        lines.extend([
            "BEGIN:VEVENT",
            f'UID:{uid_prefix}-{start.strftime("%Y%m%d")}@testdaytools.com',
            f"DTSTAMP:{dtstamp}",
            f'DTSTART;VALUE=DATE:{start.strftime("%Y%m%d")}',
            f'DTEND;VALUE=DATE:{end.strftime("%Y%m%d")}',
            f'SUMMARY:{ics_escape(event["title"])}',
            f'DESCRIPTION:{ics_escape(event["description"])}',
            f'URL:{event.get("url", source_url)}',
            "END:VEVENT",
        ])
        if calendar.get("includeRegistrationDeadlines"):
            for deadline in sat_calendar_deadlines(event):
                lines.extend([
                    "BEGIN:VEVENT",
                    f'UID:{deadline["uid"]}',
                    f"DTSTAMP:{dtstamp}",
                    f'DTSTART:{deadline["utc"]}',
                    f'SUMMARY:{ics_escape(deadline["title"])}',
                    f'DESCRIPTION:{ics_escape(deadline["description"])}',
                    f'URL:{deadline["url"]}',
                    "TRANSP:TRANSPARENT",
                    "END:VEVENT",
                ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_ics_line(line) for line in lines) + "\r\n"


PREVIOUS_SIGN_CUES = {
    "keep-right": "White rectangle reading KEEP RIGHT, with a black arrow curving around the right of a black obstruction.",
    "one-way": "Black rectangle with a white arrow pointing right and the words ONE WAY.",
}


def sign_review_index():
    """Use the published quiz selections, including starter subsets and older artwork cues."""
    rounds = []
    signs = {}
    questions = []
    published_images = {sign["image"]: sign["title"] for sign in road_sign_image_records()}
    for slug in (ROAD_SIGN_PICTURE_SLUG, "regulatory-traffic-signs-practice-test"):
        for mode in TOOL_BY_SLUG[slug]["quizModes"]:
            indexes = []
            for q in quiz_questions(mode["quiz"], mode):
                key = q["image"]
                signs[key] = {
                    "cue": ROAD_SIGN_RECALL_CUES[key],
                    "title": published_images.get(key, key.replace("-", " ").title()),
                    "previous": PREVIOUS_SIGN_CUES.get(key),
                    "lesson": SIGN_LESSONS.get(key),
                    "image": road_sign_image_path(key) if key in published_images else None,
                }
                row = [q["q"], q["choices"][q["answer"]], q["category"], key, q.get("imageAlt", "Road sign illustration")]
                if row not in questions:
                    questions.append(row)
                indexes.append(questions.index(row))
            rounds.append({"page": slug + ".html", "mode": mode["id"], "label": mode["label"], "indexes": indexes})
    data = json.dumps(dict(rounds=rounds, questions=questions, signs=signs), separators=(",", ":")).replace("<", r"\u003c")
    return f'<script type="application/json" data-sign-review-index>{data}</script>'


def render_sign_visual(question, image_id):
    key = question.get("image")
    if not key:
        return ""
    svg = SIGN_SVGS.get(key)
    if not svg:
        return ""
    label = ROAD_SIGN_RECALL_CUES[key]
    legacy_label = question.get("imageAlt", "Road sign illustration")
    previous = f' data-quiz-previous-cue="{esc(PREVIOUS_SIGN_CUES[key])}"' if key in PREVIOUS_SIGN_CUES else ""
    return f"""<figure class="question-visual">
  <div class="sign-art" id="{esc(image_id)}" role="img" aria-label="{esc(label)}" data-quiz-image-key="{esc(key)}" data-quiz-legacy-label="{esc(legacy_label)}"{previous}>{svg}</div>
  <figcaption>Look at the sign, then choose the safest meaning or driver action.</figcaption>
</figure>"""


def quiz_questions(quiz_key, options):
    questions = list(DATA["quizzes"][quiz_key])
    append_quiz = options.get("appendQuiz")
    if append_quiz:
        questions.extend(DATA["quizzes"].get(append_quiz, []))
    images = options.get("questionImages")
    if images is not None:
        if not images or len(images) != len(set(images)):
            raise ValueError(f"{options['id']}: questionImages must contain distinct sign keys")
        selected = []
        for image in images:
            matches = [question for question in questions if question.get("image") == image]
            if len(matches) != 1:
                raise ValueError(f"{options['id']}: expected one question for {image}, got {len(matches)}")
            selected.append(matches[0])
        questions = selected
    max_questions = int(options.get("maxQuestions") or 0)
    return questions[:max_questions] if max_questions > 0 else questions


def render_quiz(quiz_key, options=None):
    if not quiz_key:
        return ""
    options = options or {}
    questions = quiz_questions(quiz_key, options)
    mode_id = options.get("id", quiz_key)
    sheet_focus_by_image = {
        sign["image"]: (group["practice"]["focus"], group["label"])
        for group in options.get("sheetFocusGroups", [])
        for sign in group["signs"]
    }
    flashcard_keys = options.get("flashcardKeys", set())
    cards = []
    for index, q in enumerate(questions):
        category = q.get("category", "Permit basics")
        image_id = f"quiz-art-{mode_id}-{index + 1}"
        visual = render_sign_visual(q, image_id)
        visual_block = f"\n  {visual}" if visual else ""
        description_ids = [image_id] if visual else []
        condition = q.get("condition")
        condition_id = f"quiz-condition-{mode_id}-{index + 1}"
        condition_block = ""
        if condition:
            description_ids.append(condition_id)
            condition_block = f'\n  <p id="{esc(condition_id)}" data-quiz-condition>{esc(condition)}</p>'
        question_description = f' aria-describedby="{esc(" ".join(description_ids))}"' if description_ids else ""
        choices = "".join(
            f'<button type="button" data-choice="{choice_index}">{esc(choice)}</button>'
            for choice_index, choice in enumerate(q["choices"])
        )
        concept_attr = f' data-concept-id="{esc(q["conceptId"])}"' if q.get("conceptId") else ""
        sheet = sheet_focus_by_image.get(q.get("image"))
        sheet_attr = f' data-sheet-focus="{esc(sheet[0])}" data-sheet-label="{esc(sheet[1])}"' if sheet else ""
        flashcard_attr = f' data-flashcard-key="{esc(q["image"])}"' if visual and q.get("image") in flashcard_keys else ""
        source = q.get("source")
        source_link = (
            f'\n  <p data-quiz-source hidden><a href="{esc(source["url"])}" target="_blank" rel="noopener noreferrer">{esc(source["label"])}</a></p>'
            if source else ""
        )
        cards.append(f"""<article class="question" data-question-index="{index}" data-answer="{q["answer"]}" data-category="{esc(category)}"{concept_attr}{sheet_attr}{flashcard_attr} data-prompt="{esc(q["q"])}" data-explanation="{esc(q["explanation"])}">
  <p class="question-meta">Category: {esc(category)}</p>{visual_block}
  <h3{question_description}>{index + 1}. {esc(q["q"])}</h3>{condition_block}
  <div class="choices">{choices}</div>
  <p class="feedback" aria-live="polite"></p>{source_link}
</article>""")
    total = len(questions)
    pass_score = options.get("passScore") or options.get("pass_score") or max(total - 2, 1)
    title = options.get("title", "Practice questions")
    intro = options.get("description", "Answer one question at a time. Your result stays in this browser session and points you to weak areas.")
    kicker = options.get("kicker", "Interactive practice")
    quiz_label = options.get("label", title)
    state_value = options.get("state", "")
    domain = options.get("domain", "")
    is_dmv = domain == "dmv"
    section_id = f' id="{esc(options["sectionId"])}"' if options.get("sectionId") else ""
    mastery_panel = "" if not is_dmv else """<div class="quiz-mastery" data-quiz-mastery>
    <div><span>Due review</span><strong data-quiz-mastery-due>0</strong></div>
    <div><span>Learning</span><strong data-quiz-mastery-learning>0</strong></div>
    <div><span>Weekly review</span><strong data-quiz-mastery-reliable>0</strong></div>
    <p>Missed questions are due now. After the first correct answer, check again in 24 hours. A correct answer when due moves a question to weekly review. This is not an exam result.</p>
  </div>"""
    review_button_label = "Review due" if is_dmv else "Review mistakes"
    missed_cards_link = (
        '\n    <a href="dmv-road-sign-flashcards.html#missed-sign-cards" data-quiz-missed-cards hidden>Review missed sign cards</a>'
        if flashcard_keys else ""
    )
    worksheet_return = options.get("worksheetReturn", "")
    summary = f"""<aside class="quiz-summary" aria-label="Practice status">
  <p class="quiz-kicker">Practice status</p>
  <div role="status">
    <strong data-quiz-result>Score: 0 of 0 answered</strong>
    <span data-quiz-next>Answer the questions first, then review the categories you missed.</span>
  </div>
  <div class="quiz-stat-grid">
    <div><span>Correct</span><strong data-quiz-correct>0</strong></div>
    <div><span>Missed</span><strong data-quiz-missed>0</strong></div>
    <div><span>Left</span><strong data-quiz-left>{total}</strong></div>
  </div>
  {mastery_panel}
  <div class="quiz-meter" aria-hidden="true"><span data-quiz-meter></span></div>
  <div class="quiz-breakdown" data-quiz-breakdown></div>
  <div class="quiz-toolbox">
    <label>
      <span>Focus area</span>
      <select data-quiz-filter></select>
    </label>
    <div class="quiz-toolbox-actions">
      <button type="button" data-quiz-shuffle>Shuffle</button>
      <button type="button" data-quiz-review-mistakes>{review_button_label}</button>
      <button type="button" data-quiz-timer>Start 10-min timer</button>
    </div>
    <div class="quiz-session-timer" role="timer" aria-live="off" data-quiz-timer-label>Untimed practice</div>
    <div class="quiz-timer-announcement" role="status" data-quiz-timer-announcement></div>
    <div class="question-jump-list" data-quiz-jump-list aria-label="Question navigator"></div>
  </div>
  <div class="mistake-bank">
    <div class="mistake-bank-head">
      <strong>Saved mistakes</strong>
      <button type="button" data-quiz-clear-mistakes>Clear</button>
    </div>
    <div class="mistake-list" data-quiz-mistakes><span>No saved mistakes yet.</span></div>
  </div>
  <div class="quiz-next-plan">
    <span>Next study block</span>
    <strong data-quiz-next-title>Finish this round first</strong>
    <p data-quiz-next-copy>Your score and missed categories will choose the next useful activity.</p>
    <a href="#practice" data-quiz-next-action>Continue this round</a>{missed_cards_link}{worksheet_return}
  </div>
  <button type="button" class="quiz-reset" data-quiz-reset>Restart this mode</button>
</aside>"""
    controls = """<div class="quiz-controls">
  <button type="button" class="quiz-nav-button" data-quiz-prev>Previous</button>
  <button type="button" class="quiz-nav-button primary" data-quiz-forward>Next question</button>
</div>"""
    return f"""<section class="quiz tool-block"{section_id} data-quiz data-total="{total}" data-pass-score="{esc(pass_score)}" data-quiz-label="{esc(quiz_label)}" data-mode-id="{esc(mode_id)}" data-state="{esc(state_value)}" data-domain="{esc(domain)}">
  <div class="tool-section-head">
    <span class="eyebrow">{esc(kicker)}</span>
    <h2>{esc(title)}</h2>
    <p class="section-intro">{esc(intro)}</p>
  </div>
  <div class="quiz-shell">
    <div class="quiz-workspace">
      <div class="quiz-topbar">
        <span data-quiz-position>Question 1 of {total}</span>
        <span data-quiz-answered>0 answered</span>
        <span class="quiz-topbar-score"><strong data-quiz-correct>0</strong> correct</span>
      </div>
      <div class="quiz-stage">{"".join(cards)}</div>
      {controls}
    </div>
    {summary}
  </div>
</section>"""


def render_practice_availability(tool, mode, controls):
    fallback_class = ""
    if tool["slug"] in {ROAD_SIGN_PICTURE_SLUG, "regulatory-traffic-signs-practice-test"}:
        fallback = """    <div class="tool-section-head">
      <h2>Review signs without the interactive quiz</h2>
      <p class="section-intro">The quiz has not loaded. These study materials work without JavaScript.</p>
    </div>
    <ul class="material-links">
      <li><a href="dmv-road-signs-cheat-sheet.html#online-worksheet">Open the road signs worksheet</a></li>
      <li><a href="dmv-road-signs-cheat-sheet.html#printable-sheet">Read the sign pictures and meanings</a></li>
      <li><a href="road-sign-learning-loop.html#lesson-stop-yield">Compare STOP and YIELD with pictures</a></li>
    </ul>"""
    else:
        fallback_class = ' class="practice-sample"'
        questions = quiz_questions(mode["quiz"], mode)
        sample = next((q for q in questions if q.get("source") and q.get("condition")), questions[0])
        figure = render_sign_visual(sample, "static-practice-image")
        figure_block = f"\n    {figure}" if figure else ""
        choices = "".join(f"<li>{esc(choice)}</li>" for choice in sample["choices"])
        condition = f'\n    <p>{esc(sample["condition"])}</p>' if sample.get("condition") else ""
        source = sample.get("source") or next(iter(tool.get("sources", [])), None)
        source_link = f'<p><a href="{esc(source["url"])}">{esc(source["label"])}</a></p>' if source else ""
        fallback = f"""    <div class="tool-section-head">
      <h2>Practice one question without the interactive quiz</h2>
      <p class="section-intro">The quiz has not loaded. This example is from the same practice set and is not scored.</p>
    </div>{figure_block}
    <h3>{esc(sample["q"])}</h3>{condition}
    <ul>{choices}</ul>
    <details>
      <summary>Check the answer</summary>
      <p><strong>{esc(sample["choices"][sample["answer"]])}</strong></p>
      <p>{esc(sample["explanation"])}</p>
      {source_link}
    </details>
    <ul class="material-links">
      <li><a href="dmv-road-signs-cheat-sheet.html#online-worksheet">Continue with the road signs worksheet</a></li>
    </ul>"""
    return f"""  <div data-practice-fallback{fallback_class}>
{fallback}
  </div>
  <div data-practice-controls hidden>
{controls}
  </div>"""


def render_dmv_mode_tool(tool):
    state = find_dmv_state_for_tool(tool) or {}
    state_value = state.get("value", "")
    if not state_value:
        slug = tool.get("slug", "")
        for marker in ("-dmv-", "-bmv-", "-mvd-", "-mvc-", "-sos-", "-dds-"):
            if marker in slug:
                state_value = slug.split(marker, 1)[0]
                break
    modes = tool.get("quizModes")
    if not modes:
        return render_quiz(tool.get("quiz"), {"state": state_value, "domain": "dmv"})
    if len(modes) == 1:
        only = modes[0]
        quiz_options = dict(only)
        quiz_options.pop("sectionId", None)
        quiz_options["state"] = state_value
        quiz_options["domain"] = "dmv"
        quiz = render_quiz(only["quiz"], quiz_options)
        controls = f"""  <div class="tool-section-head">
    <span class="eyebrow">Image practice engine</span>
    <h2>{esc(only["title"])}</h2>
    <p class="section-intro">{esc(only.get("description", "Answer one image question at a time, then use saved mistakes to review the signs that slowed you down."))}</p>
  </div>
  <div class="practice-flow">
    <span>1. Identify sign</span>
    <span>2. Read meaning</span>
    <span>3. Save misses</span>
    <span>4. Review library</span>
  </div>
  {quiz}"""
        return f"""<section class="dmv-mode-tool single-mode-tool" id="practice">
{render_practice_availability(tool, only, controls)}
</section>"""
    tabs = []
    panels = []
    for index, mode in enumerate(modes):
        active = index == 0
        selected = "true" if active else "false"
        active_class = " is-active" if active else ""
        hidden = "" if active else " hidden"
        tab_id = f'practice-tab-{mode["id"]}'
        panel_id = f'practice-panel-{mode["id"]}'
        tabs.append(
            f'<button type="button" role="tab" id="{esc(tab_id)}" class="mode-tab{active_class}" data-mode-button="{esc(mode["id"])}" '
            f'aria-controls="{esc(panel_id)}" aria-selected="{selected}" tabindex="{0 if active else -1}">'
            f'<span>{esc(mode["label"])}</span><strong>{esc(mode.get("short", mode["title"]))}</strong></button>'
        )
        quiz_options = dict(mode)
        quiz_options["state"] = state_value
        quiz_options["domain"] = "dmv"
        if tool.get("slug") == ROAD_SIGN_PICTURE_SLUG:
            quiz_options["worksheetReturn"] = render_worksheet_return("practice", ROAD_SIGN_PICTURE_SLUG)
            quiz_options["flashcardKeys"] = {record["id"] for record in road_sign_flashcard_records()}
            quiz_options["sheetFocusGroups"] = [
                group for group in tool["signLibrary"]["groups"]
                if group["practice"]["mode"] == mode["id"] and group["practice"].get("focus")
            ]
        quiz = render_quiz(mode["quiz"], quiz_options)
        explicit_only = ' data-mode-explicit-only' if mode.get("acceptImplicitFocus") is False else ""
        panels.append(
            f'<div class="mode-panel{active_class}" id="{esc(panel_id)}" role="tabpanel" aria-labelledby="{esc(tab_id)}" '
            f'data-mode-panel="{esc(mode["id"])}"{explicit_only} tabindex="0"{hidden}>{quiz}</div>'
        )
    overview_items = "".join(
        f'<li><strong>{esc(mode["label"])}</strong><span>{esc(mode.get("description", ""))}</span></li>'
        for mode in modes
    )
    mode_intro = (
        "Use a mixed round to practice signs and driving rules, or use the signs round to work on recognition alone."
        if any(mode["id"] == "mock" for mode in modes)
        else "Use a short picture round to find slow signs, or choose the full sign set to check more categories. Neither replaces a mixed permit test."
    )
    mode_content = f"""  <div class="tool-section-head">
    <span class="eyebrow">DMV practice engine</span>
    <h2>Choose a practice mode</h2>
    <p class="section-intro">{esc(mode_intro)}</p>
  </div>
  <div class="practice-flow">
    <span>1. Answer</span>
    <span>2. Read explanation</span>
    <span>3. Review saved mistakes</span>
    <span>4. Retake weak topics</span>
  </div>
  <div class="mode-tabs{(" mode-tabs-four" if len(modes) == 4 else "")}" role="tablist" aria-label="Practice modes">{"".join(tabs)}</div>
  <ul class="mode-overview">{overview_items}</ul>
  <div class="mode-panels">{"".join(panels)}</div>"""
    return f"""<section class="dmv-mode-tool" id="practice" data-mode-tool>
{render_practice_availability(tool, modes[0], mode_content)}
</section>"""


def render_related(slugs, current_slug=""):
    cards = []
    seen = set()
    for slug in slugs or []:
        if slug and slug.endswith("-permit-practice-test"):
            slug = slug.replace("-permit-practice-test", "-road-signs-practice")
        tool = TOOL_BY_SLUG.get(slug)
        if tool and tool.get("indexable") is False:
            slug = tool.get("replacementSlug", "")
            tool = TOOL_BY_SLUG.get(slug)
        if not slug or slug == current_slug or slug in seen:
            continue
        if tool:
            cards.append(f'<a class="related-card" href="{esc(slug)}.html"><span>{esc(tool["category"])}</span><strong>{esc(tool["title"])}</strong></a>')
            seen.add(slug)
    if not cards:
        return ""
    return f'<section class="related"><h2>Related tools</h2><div class="related-grid">{"".join(cards)}</div></section>'


def render_dmv_test_day_bridge(tool):
    state = find_dmv_state_for_tool(tool)
    if not state:
        return ""
    slug = tool.get("slug", "")
    is_sign_page = "road-signs" in slug
    pair_href = state.get("permitUrl") if is_sign_page else state.get("signUrl")
    if not is_sign_page and pair_href:
        pair_href += "#sign-check"
    pair_label = "Permit practice" if is_sign_page else "Road sign self-check"
    pair_slug = str(pair_href or "").removesuffix(".html")
    pair_tool = TOOL_BY_SLUG.get(pair_slug)
    if is_sign_page and (pair_slug == slug or (pair_tool and pair_tool.get("indexable") is False)):
        pair_href = "dmv-practice.html"
        pair_label = "DMV practice hub"
    pair_title = "Continue practice loop"
    pair_text = "Move between rules questions and image signs before the final review."
    if mixed := tool.get("mixedPractice"):
        pair_href = mixed["href"]
        pair_label = "Separate mixed practice"
        pair_title = "Open the 40-question mixed practice"
        pair_text = f'Site practice target: {mixed["target"]}. This is separate from the {mixed.get("signQuestions", 20)}-question sign drill.'
    intro = (
        "Use this practice page, then finish with what to bring, official documents, road signs, mistakes, and visit logistics in one saved checklist."
        if tool.get("quiz") or tool.get("quizModes")
        else "Confirm the current state rules. Use the checklist for your visit and the separate practice link if you still need to study."
    )
    checklist_href = checklist_href_for_state(state)
    return f"""<section class="dmv-test-day-bridge" id="test-day-path">
  <div>
    <p class="eyebrow">Before test day</p>
    <h2>{esc(state["label"])} DMV test-day path</h2>
    <p class="section-intro">{esc(intro)}</p>
  </div>
  <div class="dmv-bridge-actions">
    <a href="{esc(checklist_href)}"><span>Checklist</span><strong>Open {esc(state["label"])} test-day checklist</strong><em>Plan ID, residency proof, forms, appointment, fees, signs, mistakes, and retake rules.</em></a>
    <a href="{esc(pair_href)}"><span>{esc(pair_label)}</span><strong>{esc(pair_title)}</strong><em>{esc(pair_text)}</em></a>
    <a href="{esc(state["manualUrl"])}" target="_blank" rel="noopener"><span>Official source</span><strong>{esc(state["manualLabel"])}</strong><em>Use the official source for exact wording and final requirements.</em></a>
  </div>
</section>"""


def render_examples(tool):
    examples = json.loads((ROOT / 'content/study_examples.json').read_text(), object_pairs_hook=reject_duplicate_json_keys)
    record = examples.get(tool['slug'])
    if not record:
        return ''
    items = []
    for example in record['examples']:
        steps = ''.join(f'<li>{esc(step)}</li>' for step in example['steps'])
        source = example.get("source")
        source_link = f'<p class="contrast-source"><a href="{esc(source["url"])}">{esc(source["label"])}</a></p>' if source else ""
        items.append(f'<article><h3>{esc(example["title"])}</h3><p>{esc(example["question"])}</p><details><summary>Show reasoning</summary><ol>{steps}</ol><p>{esc(example["mistake"])}</p></details><p>{esc(example["check"])}</p><details><summary>Check</summary><p>{esc(example["answer"])}</p></details>{source_link}</article>')
    anchor = f' id="{esc(record["id"])}"' if record.get("id") else ""
    worksheet_return = render_worksheet_return(record.get("id"), tool["slug"])
    return f'<section class="worked-examples"{anchor}><h2>{esc(record["heading"])}</h2><p>{esc(record["intro"])}</p>{"".join(items)}{worksheet_return}</section>'


def render_state_rule_practice(lesson):
    if not lesson:
        return ""
    anchor = esc(lesson["id"])
    worksheet_return = render_worksheet_return(lesson["id"])
    scenarios = "".join(
        f'<details class="contrast-transfer"><summary>{esc(case["question"])}</summary><p>{esc(case["answer"])}</p></details>'
        for case in lesson["scenarios"]
    )
    sources = " &middot; ".join(
        f'<a href="{esc(source["url"])}">{esc(source["label"])}</a>' for source in lesson["sources"]
    )
    comparison = lesson.get("comparisonLink")
    comparison_link = (
        f'<p><a href="{esc(comparison["href"])}">{esc(comparison["label"])}</a></p>' if comparison else ""
    )
    asset = lesson.get("imageAsset")
    image = (
        f'<img src="{esc(asset["src"])}" alt="{esc(lesson["imageLabel"])}" width="{int(asset["width"])}" height="{int(asset["height"])}">'
        if asset
        else render_road_sign_image(lesson["image"], lesson["imageLabel"], lazy=False)
    )
    return f"""<section class="content-section state-sign-lesson" id="{anchor}" aria-labelledby="{anchor}-heading">
  <h2 id="{anchor}-heading">{esc(lesson["heading"])}</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      {image}
      <figcaption>{esc(lesson["caption"])}</figcaption>
    </figure>
    <div>
      {scenarios}
      <p class="contrast-source">{sources}</p>{comparison_link}{worksheet_return}
    </div>
  </div>
</section>"""


def render_sign_recall(lesson):
    anchor = esc(lesson["id"])
    cards = "".join(
        f'''<article class="contrast-scene">
  <h3>Picture {index}</h3>
  <figure>{render_road_sign_image(card["image"], card["imageLabel"], lazy=False)}</figure>
  <details class="contrast-transfer">
    <summary>Check your explanation</summary>
    <p><strong>Color and shape:</strong> {esc(card["cue"])}</p>
    <p><strong>Driver action:</strong> {esc(card["action"])}</p>
  </details>
</article>'''
        for index, card in enumerate(lesson["cards"], start=1)
    )
    sources = " &middot; ".join(
        f'<a href="{esc(source["url"])}">{esc(source["label"])}</a>' for source in lesson["sources"]
    )
    return f'''<section class="content-section state-sign-lesson" id="{anchor}" aria-labelledby="{anchor}-heading">
  <h2 id="{anchor}-heading">{esc(lesson["heading"])}</h2>
  <p>{esc(lesson["intro"])}</p>
  <div class="sign-recall-grid">{cards}</div>
  <p class="contrast-source">Official charts: {sources}</p>
</section>'''


def render_tool(tool):
    quiz = render_dmv_mode_tool(tool) if tool.get("category") == "DMV" else render_quiz(tool.get("quiz"))
    dmv_quiz_first = tool.get("category") == "DMV" and quiz
    dmv_single_mode = tool.get("category") == "DMV" and len(tool.get("quizModes", [])) == 1
    is_sign_page = tool.get("category") == "DMV" and ("road-signs" in tool.get("slug", "") or "regulatory-traffic-signs" in tool.get("slug", ""))
    exam_brief = render_exam_brief(tool)
    exam_details = render_exam_details(tool)
    practice_topics = render_topic_cards(tool)
    has_quiz = bool(tool.get("quiz") or tool.get("quizModes"))
    sign_study = render_sign_study(tool) if has_quiz else ""
    sign_focus = render_sign_focus_shortcuts(tool) if has_quiz else ""
    sign_lookup = render_sign_lookup(tool) if is_sign_page else ""
    sign_library = render_sign_library(tool)
    practice_console = render_practice_console(tool)
    examples = render_examples(tool)
    body_sections = examples + "".join(
        f'<section class="content-section"><h2>{esc(section["heading"])}</h2><p>{esc(section["text"])}</p></section>'
        for section in tool.get("body", [])
    )
    dmv_sections = []
    if dmv_quiz_first:
        if dmv_single_mode:
            dmv_sections.extend([sign_focus, sign_lookup, quiz, sign_study, sign_library, exam_details, exam_brief])
        else:
            dmv_sections.extend([exam_brief, sign_focus, sign_lookup, quiz, exam_details, practice_topics, sign_study, sign_library])
    else:
        dmv_sections.extend([exam_brief, sign_focus, sign_lookup, exam_details, practice_topics, sign_study, sign_library])
    lower_sections = [
        render_quick_facts(tool.get("quickFacts")),
        render_tool_widget(tool),
        render_sat_accommodations(tool),
        render_sat_anticipated_fall(tool.get("anticipatedFall2027")),
        render_countdown(tool.get("countdown")),
        render_calendar_download(tool.get("calendarDownload")),
        render_timeline(tool.get("timeline")),
        render_ap_subject_checks(tool.get("apSubjectChecks")),
        render_tables(tool.get("tables")),
        body_sections,
        render_card_groups(tool.get("cardGroups")),
        render_checklist(tool.get("checklist")),
        render_material_links() + render_material_review() if tool.get("slug") == ROAD_SIGN_PICTURE_SLUG else "",
        "" if dmv_quiz_first else quiz,
        render_ad(),
        render_faq(tool.get("faq")),
        render_sources(tool.get("sources"), state_guide=tool.get("slug") in {
            "georgia-dds-road-signs-practice",
            "north-carolina-dmv-road-signs-practice",
            "ohio-bmv-road-signs-practice",
            "virginia-dmv-road-signs-practice",
            "michigan-sos-road-signs-practice",
            "arizona-mvd-road-signs-practice",
        }),
        render_related(tool.get("related"), tool.get("slug", "")),
    ]
    page_sections = "".join(section for section in dmv_sections + lower_sections if section)
    hero_panel = render_tool_hero_panel(tool)
    hero_inner_class = ' class="tool-hero-grid"' if hero_panel else ""
    hero_panel_block = f"\n    {hero_panel}" if hero_panel else ""
    test_day_bridge = render_dmv_test_day_bridge(tool)
    state_rule_practice = render_state_rule_practice(tool.get("stateRulePractice"))
    widget = tool.get("toolWidget") or {}
    sign_recall = render_sign_recall(widget) if widget.get("type") == "signRecall" else ""
    replacement_notice = ""
    replacement_slug = tool.get("replacementSlug")
    replacement_tool = TOOL_BY_SLUG.get(replacement_slug)
    if replacement_tool:
        replacement_notice = f'''<section class="notice"><strong>{esc(tool.get("replacementLabel", "Use the stronger study path."))}</strong> {esc(tool.get("replacementText", "This page remains available, while the linked tool provides the clearest next step."))} <a href="{esc(replacement_slug)}.html">Open {esc(replacement_tool["title"])}</a>.</section>'''
    replacement_notice_block = f"{replacement_notice}\n" if replacement_notice else ""
    body = f"""<section class="hero tool-hero">
  <div{hero_inner_class}>
    <div>
    <p class="eyebrow">{esc(tool["heroKicker"])}</p>
    <h1>{esc(tool["title"])}</h1>
    <p class="lede">{esc(tool["summary"])}</p>
{render_last_updated(tool.get("lastUpdated"))}{render_tool_actions(tool)}
    </div>{hero_panel_block}
  </div>
</section>
{replacement_notice_block}\
{render_trust_strip(tool)}
{practice_console}{render_contrast_practice_links(f'{ROAD_SIGN_PICTURE_SLUG}.html') if tool['slug'] == ROAD_SIGN_PICTURE_SLUG else ''}{test_day_bridge}{state_rule_practice}{sign_recall}
{page_sections}"""
    canonical = url_for(f'/{tool["slug"]}.html')
    metadata = tool.get("schema", {})
    resource_type = metadata.get("learningResourceType", "Practice test" if quiz else None)
    educational_use = metadata.get("educationalUse", "Practice" if quiz else None)
    resource_schema = schema(
        tool["title"], tool["description"], canonical,
        "LearningResource" if resource_type else "WebPage",
        resource_type=resource_type, educational_use=educational_use,
    )
    resource_schema.update(metadata)
    social_image = None
    if tool["slug"] == ROAD_SIGN_PICTURE_SLUG:
        social_image = ROAD_SIGN_PICTURE_PREVIEW
        resource_schema["image"] = url_for(f"/{social_image}")
    styled_examples = tool.get("category") in ("SAT", "DMV") and examples
    extra_head = '<link rel="stylesheet" href="assets/road-sign-materials.css">' if tool.get("stateRulePractice") or sign_recall or styled_examples or tool["slug"] == ROAD_SIGN_PICTURE_SLUG else ""
    if widget.get("type") == "virginiaKnowledgeRetest":
        extra_head += '<script src="assets/virginia-retest.js" defer></script>'
    if widget.get("type") == "satArrivalTiming":
        extra_head += '<script src="assets/sat-arrival.js" defer></script>'
    return page_shell(
        tool["title"],
        tool["description"],
        f'/{tool["slug"]}.html',
        body,
        "tool-page",
        [resource_schema, breadcrumb_schema(tool["title"], canonical)],
        social_image=social_image,
        indexable=tool.get("indexable", True),
        extra_head=extra_head,
    )


def render_hub(hub):
    if hub.get("slug") == "dmv-practice":
        return render_dmv_hub(hub)
    primary = "".join(
        f'<a class="hub-action" href="{esc(action["href"])}"><span>{esc(action["label"])}</span><strong>{esc(action["title"])}</strong><p>{esc(action["text"])}</p></a>'
        for action in hub.get("primaryActions", [])
    )
    primary_section = f'<section class="hub-primary"><h2>Start with one clear next step</h2><div class="hub-action-grid">{primary}</div></section>' if primary else ""
    body_sections = "".join(
        f'<section class="content-section"><h2>{esc(section["heading"])}</h2><p>{esc(section["text"])}</p></section>'
        for section in hub.get("body", [])
    )
    collections = []
    for section in hub.get("sections", []):
        intro = f'<p class="section-intro">{esc(section["intro"])}</p>' if section.get("intro") else ""
        links = render_tool_links(section.get("links", []))
        collections.append(f'<section class="hub-section"><h2>{esc(section["heading"])}</h2>{intro}<div class="tool-grid">{links}</div></section>')
    body = f"""<section class="hero hub-hero">
  <div>
    <p class="eyebrow">{esc(hub["heroKicker"])}</p>
    <h1>{esc(hub["title"])}</h1>
    <p class="lede">{esc(hub["summary"])}</p>
    {render_last_updated(hub.get("lastUpdated"))}
  </div>
</section>
{primary_section}
{''.join(collections)}
{body_sections}
{render_ad("Future ad")}"""
    return page_shell(hub["title"], hub["description"], f'/{hub["slug"]}.html', body, "hub-page")


def render_dmv_launcher(heading="Choose a DMV practice path"):
    launch = DATA["home"].get("dmvLaunch", {})
    modes = launch.get("modes", [])
    state_cards = []
    for guide in STATE_GUIDES.values():
        state = {"label": guide["state"], "href": f'{guide["slug"]}.html',
                 "title": f'{guide["state"]} permit practice', "text": guide["rules"][0][1]}
        checklist_state = find_dmv_state_by_label(state["label"])
        permit_href = state.get("permitHref", state["href"])
        sign_href = ""
        checklist_href = state.get("checklistHref") or (checklist_href_for_state(checklist_state) if checklist_state else "")
        guide_lesson = state.get("guideLesson")
        action_items = []
        if permit_href:
            action_items.append(("Permit practice", permit_href))
        if sign_href:
            action_items.append(("State guide" if guide_lesson else "Road signs", sign_href))
            if guide_lesson:
                action_items.append((guide_lesson["label"], f'{sign_href}#{guide_lesson["fragment"]}'))
        if checklist_href:
            action_items.append(("Checklist", checklist_href))
        actions = "".join(
            f'<a href="{esc(href)}">{esc(label)}</a>'
            for label, href in action_items
        )
        state_cards.append(
            f'<article class="state-card" data-state-card data-state-name="{esc(state["label"] + " " + state["title"] + " " + state["text"])}">'
            f'<span>{esc(state["label"])}</span><strong>{esc(state["title"])}</strong><p>{esc(state["text"])}</p>'
            f'<div class="state-card-actions">{actions}</div></article>'
        )
    state_cards_html = "".join(state_cards)
    stat_cards = render_dmv_stats()
    mode_cards = "".join(
        f'<article><span>{esc(item["label"])}</span><strong>{esc(item["title"])}</strong><p>{esc(item["text"])}</p></article>'
        for item in modes
    )
    return f"""<section class="dmv-launch" id="state-paths" data-state-filter-scope>
  <div class="section-head-row">
    <div>
      <p class="eyebrow">DMV practice engine</p>
      <h2>{esc(heading)}</h2>
      <p class="section-intro">Choose a state to check its test requirements and work through local driving scenarios.</p>
    </div>
    <div class="launch-stats">{stat_cards}</div>
  </div>
  <div class="state-filter">
    <label for="state-filter-input">Find your state</label>
    <input id="state-filter-input" type="search" placeholder="Type California, Texas, Florida..." data-state-filter>
    <a href="dmv-practice.html">View all DMV tools</a>
  </div>
  <div class="state-grid">{state_cards_html}</div>
  <p class="state-filter-empty" data-state-empty hidden>No matching state yet. Try a listed state name or open the road-sign tools below.</p>
  <div class="mode-card-grid">{mode_cards}</div>
</section>"""


def render_dmv_journey_dashboard():
    routes = dmv_workbench_routes()
    if not routes:
        return ""
    checklist = TOOL_BY_SLUG["dmv-test-day-checklist"]["toolWidget"]["items"]
    check_ids = " ".join(item["id"] for item in checklist)
    default_state = next((route for route in routes if route["state"] == "florida"), routes[0])
    options = []
    route_attributes = (
        "label", "practice-url", "checklist-url",
        "checklist-available", "score-available", "source-url",
    )
    for route in routes:
        attributes = " ".join(f'data-{key}="{esc(route[key])}"' for key in route_attributes)
        attributes += f' data-sign-url="{esc(route["state-sign-url"])}"'
        selected = " selected" if route is default_state else ""
        options.append(
            f'<option value="{esc(route["state"])}" {attributes}{selected}>{esc(route["label"])}</option>'
        )
    return f"""<section class="dmv-journey" data-dmv-journey data-journey-check-ids="{esc(check_ids)}" aria-labelledby="dmv-journey-title">
  <div class="journey-header">
    <div>
      <p class="eyebrow">Saved on this device</p>
      <h2 id="dmv-journey-title">Your DMV study path</h2>
      <p class="section-intro">Build a baseline, revisit weak areas, check state rules, and confirm test-day logistics.</p>
    </div>
    <label class="journey-state-control">Your state
      <select data-journey-state disabled>{"".join(options)}</select>
      <small>No account. Your progress stays in this browser.</small>
    </label>
  </div>
  <div class="journey-overview">
    <div class="journey-priority">
      <span data-journey-kicker>Start here today</span>
      <strong data-journey-title>Take the 10-question road-sign diagnostic</strong>
      <p data-journey-copy>One short round creates a real baseline and reveals the first category to review.</p>
      <div class="journey-actions">
        <a href="road-signs-practice-test.html?mode=road-signs-starter#practice" data-journey-primary>Start 10 questions</a>
        <a href="{esc(default_state["source-url"])}" target="_blank" rel="noopener" data-journey-source>Official state source</a>
      </div>
    </div>
    <dl class="journey-stats">
      <div><dt>Today</dt><dd data-journey-answered>0 questions</dd></div>
      <div><dt>Accuracy</dt><dd data-journey-accuracy>No baseline</dd></div>
      <div><dt>Completed</dt><dd data-journey-sessions>0 rounds</dd></div>
      <div><dt>Study streak</dt><dd data-journey-streak>0 days</dd></div>
      <div><dt>Review due</dt><dd data-journey-due>0 questions</dd></div>
      <div><dt>Weekly review</dt><dd data-journey-reliable>0 questions</dd></div>
    </dl>
  </div>
  <div class="journey-steps" aria-label="DMV readiness milestones">
    <article data-journey-step="warmup"><span>1</span><div><strong>Build a 10-question baseline</strong><p>Attempt 10 different questions.</p></div><b data-journey-step-status>Not started</b></article>
    <article data-journey-step="review"><span>2</span><div><strong>Repair the weak area</strong><p>Use misses to choose signs or state rules.</p></div><b data-journey-step-status>Waiting</b></article>
    <article data-journey-step="rules"><span>3</span><div><strong><a data-journey-rules href="{default_state["practice-url"]}#practice">Review state rules</a></strong><p>Explain a local rule before revealing the answer.</p></div><b>Self-check</b></article>
    <article data-journey-step="ready"><span>4</span><div><strong data-journey-ready-title>Mark the test-day checklist</strong><p>Confirm documents, source, and visit logistics.</p></div><b data-journey-step-status>0 of {len(checklist)}</b></article>
  </div>
  <div class="journey-recent" data-journey-recent hidden>
    <span>Latest completed round</span>
    <strong data-journey-recent-title></strong>
    <p data-journey-recent-meta></p>
    <a href="road-signs-practice-test.html#practice" data-journey-recent-link>Open round</a>
  </div>
  <div class="journey-recent journey-mastery-queue" data-journey-review hidden>
    <span>Review queue</span>
    <strong data-journey-review-title></strong>
    <p data-journey-review-copy></p>
    <a href="road-signs-practice-test.html?focus=due#practice" data-journey-review-link>Review due questions</a>
  </div>
</section>"""


def render_dmv_source_matrix():
    guides = {r["state"]: r["practice-url"] for r in dmv_workbench_routes()}
    rows = []
    for state in get_dmv_checklist_states():
        guide = guides[state["value"]]
        rows.append(f"""<tr>
  <th scope="row">{esc(state.get("label", ""))}</th>
  <td>{esc(state.get("agency", "State agency"))}</td>
  <td><a href="{esc(state.get("manualUrl", "#"))}" target="_blank" rel="noopener">{esc(state.get("manualLabel", "Official source"))}</a></td>
  <td><a href="{guide}#practice">Rules</a></td>
  <td><a href="{guide}#sign-check">Signs</a></td>
  <td><a href="{esc(checklist_href_for_state(state))}">Checklist</a></td>
</tr>""")
    if not rows:
        return ""
    return f"""<section class="source-matrix" id="official-sources">
  <div class="tool-section-head">
    <span class="eyebrow">Official sources</span>
    <h2>State DMV source finder and practice links</h2>
    <p class="section-intro">Use the official agency source for final rules, then jump into practice, road signs, or the state-preselected checklist.</p>
  </div>
  <div class="source-matrix-scroll">
    <table>
      <thead><tr><th>State</th><th>Agency</th><th>Official source</th><th>Rules</th><th>Signs</th><th>Checklist</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
</section>"""


def render_home_tool_roles():
    cards = [
        (
            "Florida signs",
            "Florida sign self-check",
            "Decide who goes first, where to stop and how road conditions affect speed.",
            "florida-dmv-road-signs-practice.html#sign-check",
        ),
        (
            "Regulatory signs",
            "Use for rule signs across states",
            "Choose this when the weak area is the driver action: stop, yield, do not enter, follow one way, obey speed, or avoid a prohibited turn.",
            "regulatory-traffic-signs-practice-test.html",
        ),
        (
            "Road signs pictures",
            "Use for broad visual practice",
            "Take the 40-question image quiz when you need a mixed road-sign round before choosing a focused weak-area drill.",
            "road-signs-practice-test.html?mode=road-signs-core#practice",
        ),
        (
            "Flashcards",
            "Use before the quiz when recognition is slow",
            "Flip cards until the sign family is fast, then move into the picture practice test for answer-choice pressure.",
            "dmv-road-sign-flashcards.html",
        ),
        (
            "Shapes and colors",
            "Use when only the visual clue stuck",
            "Search yellow diamond, red regulatory, brown guide, octagon, pennant, rectangle, or lane-control clues.",
            "road-sign-shapes-and-colors-finder.html",
        ),
        (
            "Florida permit",
            "Florida rules self-check",
            "Check learner restrictions, school bus stops and when to use headlights.",
            "florida-dmv-road-signs-practice.html#practice",
        ),
    ]
    items = "".join(
        f'<a class="hub-action" href="{esc(href)}"><span>{esc(label)}</span><strong>{esc(title)}</strong><p>{esc(text)}</p></a>'
        for label, title, text, href in cards
    )
    return f"""<section class="hub-primary home-tool-roles">
  <h2>Choose the right DMV road-sign tool</h2>
  <p class="section-intro">Use picture practice to see what you miss, then choose your state for exam rules and test-day requirements.</p>
  <div class="hub-action-grid">{items}</div>
</section>"""


def render_florida_dmv_cluster():
    cards = [
        (
            "Florida permit",
            "Florida rules self-check",
            "Check learner restrictions, school bus stops and when to use headlights.",
            "florida-dmv-road-signs-practice.html#practice",
        ),
        (
            "Class E vs TLSAE",
            "Separate course, exam, and permit steps",
            "Use the confusion map when TLSAE, DETS, the Class E Knowledge Exam, and learner permit issuance feel like one task.",
            "florida-class-e-knowledge-exam-tlsae.html",
        ),
        (
            "Florida signs",
            "Florida sign self-check",
            "Decide who goes first, where to stop and how road conditions affect speed.",
            "florida-dmv-road-signs-practice.html#sign-check",
        ),
        (
            "Documents",
            "Florida permit visit checklist",
            "Check identity, Social Security number, residential address, appointment, fees, and first issuance steps.",
            "florida-dmv-permit-documents-checklist.html",
        ),
        (
            "Mistakes",
            "Log the exact weak area",
            "Track wrong-way entry, one-way direction, right-of-way, crossing, speed, and appointment confusion.",
            "dmv-permit-test-mistake-log.html",
        ),
        (
            "Requirements",
            "Confirm the official source",
            "Compare pass rule, official source, documents, practice, signs, and checklist links.",
            "dmv-permit-test-requirements-by-state.html#requirements-finder",
        ),
    ]
    items = "".join(
        f'<a class="hub-action" href="{esc(href)}"><span>{esc(label)}</span><strong>{esc(title)}</strong><p>{esc(text)}</p></a>'
        for label, title, text, href in cards
    )
    return f"""<section class="hub-primary florida-path-cluster" id="florida-dmv-path">
  <h2>Florida DMV quick path</h2>
  <p class="section-intro">Use this Florida DMV path to connect practice, road signs, documents, mistakes, and official requirements in one place.</p>
  <div class="hub-action-grid">{items}</div>
</section>"""


def render_railroad_crossbuck(width=220, height=160):
    return f"""<svg viewBox="0 0 220 160" width="{width}" height="{height}" aria-hidden="true">
      <g transform="translate(110 80) rotate(45)">
        <rect x="-86" y="-16" width="172" height="32" fill="#fff" stroke="#222" stroke-width="2"/>
        <text x="-51" y="1" text-anchor="middle" dominant-baseline="central" font-family="Arial, sans-serif" font-weight="900" font-size="19">RAIL</text>
        <text x="51" y="1" text-anchor="middle" dominant-baseline="central" font-family="Arial, sans-serif" font-weight="900" font-size="19">ROAD</text>
      </g>
      <g transform="translate(110 80) rotate(-45)">
        <rect x="-86" y="-16" width="172" height="32" fill="#fff" stroke="#222" stroke-width="2"/>
        <text x="0" y="1" text-anchor="middle" dominant-baseline="central" font-family="Arial, sans-serif" font-weight="900" font-size="19">CROSSING</text>
      </g>
    </svg>"""


def render_shape_swatch(record):
    if record["key"] == "crossbuck":
        return f'<div role="img" aria-label="White X reading Railroad Crossing">{render_railroad_crossbuck(84, 61)}</div>'
    return (
        f'<div class="shape-swatch {esc(record["visual"])}" role="img" '
        f'aria-label="{esc(record["color"])} {esc(record["label"])} road sign shape">'
        f'<span>{esc(record["text"])}</span></div>'
    )


def render_road_sign_shapes_finder():
    records = road_sign_shape_records()
    filters = [
        ("all", "All"),
        ("regulatory", "Regulatory"),
        ("warning", "Warning"),
        ("guide", "Guide and service"),
        ("work", "Work zone"),
    ]
    filter_buttons = "".join(
        f'<button type="button" class="{"is-active" if value == "all" else ""}" data-sign-filter="{esc(value)}">{esc(label)}</button>'
        for value, label in filters
    )
    cards = []
    for record in records:
        query = " ".join([
            record["label"],
            record["color"],
            record["category"],
            record["meaning"],
            record["action"],
            record["examples"],
        ]).lower()
        cards.append(f"""<article class="sign-lookup-card shape-lookup-card" data-sign-card data-sign-filter-key="{esc(record["filter"])}" data-sign-query="{esc(query)}">
  {render_shape_swatch(record)}
  <div>
    <span>{esc(record["category"])} - {esc(record["color"])}</span>
    <strong>{esc(record["label"])}</strong>
    <p>{esc(record["meaning"])}</p>
    <a href="{esc(record["practice"])}">{esc(record.get("practiceLabel", "Practice this pattern"))}</a>
  </div>
</article>""")
    return f"""<section class="sign-lookup shape-finder" id="shape-color-finder" data-sign-lookup data-sign-count-label="shape">
  <div class="tool-section-head">
    <span class="eyebrow">Shape and color finder</span>
    <h2>Search road sign shapes, colors, and driver actions</h2>
    <p class="section-intro">Type a shape, color, sign category, or action. Open the matching practice or illustrated example.</p>
  </div>
  <div class="sign-lookup-toolbar">
    <label>Find a shape or color <input type="search" placeholder="Try red, diamond, school, yield, work zone..." data-sign-search></label>
    <div class="sign-lookup-filters" aria-label="Shape category filters">{filter_buttons}</div>
    <p data-sign-count>{len(cards)} shapes shown</p>
  </div>
  <div class="sign-lookup-grid">{"".join(cards)}</div>
  <p class="sign-lookup-empty" data-sign-empty hidden>No matching shape yet. Try red, yellow, diamond, rectangle, school, or work.</p>
</section>"""


def render_crossing_shape_drill():
    pedestrian_variant = SIGN_SVGS["pedestrian-crossing"].replace('fill="#f6d54a"', f'fill="{SCHOOL_WARNING_GREEN}"')
    return f"""<section class="content-section shape-crossing-drill" id="crossing-shape-check" aria-labelledby="crossing-shape-heading">
  <h2 id="crossing-shape-heading">Same color, different crossing signs</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <span role="img" aria-label="Sign A: yellow-green diamond with one walking figure">{pedestrian_variant}</span>
        <span aria-hidden="true">/</span>
        <span role="img" aria-label="Sign B: yellow-green pentagon with two walking figures">{SIGN_SVGS["school-crossing"]}</span>
      </div>
      <figcaption><strong>A:</strong> One figure in a diamond. <strong>B:</strong> Two figures in a pentagon.</figcaption>
    </figure>
    <div>
      <p>On the way past a library and a school, you see these two signs. Which one can mark a school area if both have the same background color?</p>
      <details class="contrast-transfer">
        <summary>Compare the shape and symbol</summary>
        <p><strong>B is the school sign.</strong> The pentagon and the two figures identify it. A is a general pedestrian warning sign: it can be standard yellow or fluorescent yellow-green. Slow down and look for people at either sign. The background color alone does not tell you the speed limit.</p>
      </details>
      <p><a class="info-card-link" href="#school-crossing-location">Compare the plaques below the school sign</a></p>
      <p><a class="info-card-link" href="road-signs-practice-test.html?focus=School%20and%20pedestrian%20signs#practice">Practice school and pedestrian signs</a></p>
      {render_picture_review_return()}
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf">FHWA 2C.55: pedestrian warning</a> &middot; <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part7r1.pdf">FHWA 7B.01&ndash;7B.03: school signs and plaques</a></p>{render_worksheet_return("crossing-shape-check", ROAD_SIGN_SHAPES_SLUG)}
    </div>
  </div>
</section>"""


def render_school_crossing_location_drill():
    school = SIGN_SVGS["school-crossing"]
    plaque = f'<rect x="34" y="5" width="152" height="52" rx="5" fill="{SCHOOL_WARNING_GREEN}" stroke="#222" stroke-width="5"/>'
    ahead = '<text x="110" y="42" text-anchor="middle" fill="#111" font-family="Arial, sans-serif" font-size="31" font-weight="900">AHEAD</text>'
    arrow = '<path d="M123 17 99 42 M99 24v18h18" fill="none" stroke="#111" stroke-width="8" stroke-linecap="square" stroke-linejoin="miter"/>'

    def assembly(label, mark):
        return f'<span role="img" aria-label="{esc(label)}">{school}<svg viewBox="0 0 220 63" aria-hidden="true">{plaque}{mark}</svg></span>'

    return f"""<section class="content-section state-sign-lesson" id="school-crossing-location" aria-labelledby="school-crossing-location-heading">
  <h2 id="school-crossing-location-heading">School crossing ahead or at this location?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair school-crossing-pair">
        {assembly("Sign A: school pentagon over an AHEAD plaque", ahead)}
        <span aria-hidden="true">/</span>
        {assembly("Sign B: school pentagon over a plaque with an arrow pointing diagonally down and left", arrow)}
      </div>
      <figcaption><strong>A:</strong> Read the word below the pentagon. <strong>B:</strong> Notice where the arrow points.</figcaption>
    </figure>
    <div>
      <p>On the same road, you pass A first and see B farther on. Both have the same school symbol. Which tells you where to look for the crossing itself?</p>
      <details class="contrast-transfer">
        <summary>Check where the crossing is</summary>
        <p><strong>A warns before the crossing. B marks the crossing location.</strong> At A, slow and scan ahead. At B, check both sides of the roadway and be ready to yield or stop as required. The diagonal arrow points to the crossing; it is not a direction to change lanes or turn.</p>
      </details>
      <details class="contrast-transfer">
        <summary>Does either plaque set a speed limit?</summary>
        <p><strong>No.</strong> These two plaques tell you where to expect people crossing. Look for a separate speed-limit sign and any posted times or flashing conditions. The yellow-green background does not give you a speed.</p>
      </details>
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part7r1.pdf">FHWA: Figure 7B-1 and Section 7B.03 (W16-9P and W16-7P)</a></p>
    </div>
  </div>
</section>"""


def render_passing_sign_drill():
    pennant = """<svg viewBox="0 0 220 160" aria-hidden="true">
      <polygon points="20,22 201,80 20,138" fill="#f6d54a" stroke="#222" stroke-width="4" stroke-linejoin="round"/>
      <g fill="#111" font-family="Arial, sans-serif" font-size="17" font-weight="900">
        <text x="35" y="58">NO</text><text x="35" y="83">PASSING</text><text x="35" y="108">ZONE</text>
      </g>
    </svg>"""
    return f"""<section class="content-section shape-crossing-drill" id="passing-sign-check" aria-labelledby="passing-sign-heading">
  <h2 id="passing-sign-heading">White rectangle or yellow pennant?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <span role="img" aria-label="Sign A: white rectangle reading Do Not Pass">{SIGN_SVGS["no-passing"]}</span>
        <span aria-hidden="true">/</span>
        <span role="img" aria-label="Sign B: yellow pennant reading No Passing Zone">{pennant}</span>
      </div>
      <figcaption><strong>A:</strong> Regulatory sign. <strong>B:</strong> Warning pennant.</figcaption>
    </figure>
    <div>
      <p>You are behind a slow car as a two-lane road approaches a hill. Which sign can mark the start of the no-passing zone on the left?</p>
      <details class="contrast-transfer">
        <summary>Check the shape, wording, and action</summary>
        <p><strong>B, the yellow NO PASSING ZONE pennant.</strong> Where used, it marks the start of the zone on the left; it is not an arrow telling you to move right. A, the white DO NOT PASS rectangle, states the restriction. Stay behind the car rather than beginning a pass.</p>
      </details>
      <details class="contrast-transfer">
        <summary>What if there is no pennant?</summary>
        <p><strong>A missing pennant is not permission to pass.</strong> On a two-way road, a solid yellow center line next to your lane tells you not to cross it to pass. Read the signs and pavement markings together, and check your state's handbook for its passing rules.</p>
      </details>
      <details class="contrast-transfer">
        <summary>The road is clear, but the white sign is posted. Can you pass the car ahead?</summary>
        <p><strong>Stay behind the car.</strong> A clear view does not cancel the posted restriction. The white sign tells you not to pass here even if you never saw a yellow pennant. Where passing is permitted later, you still need a safe opportunity.</p>
      </details>
      <p><a class="info-card-link" href="regulatory-traffic-signs-practice-test.html?focus=Passing%20signs#practice">Practice the white Do Not Pass sign</a></p>
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf#page=38">FHWA 2B.36: Do Not Pass</a> &middot; <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=46">FHWA 2C.53: No Passing Zone</a> &middot; <a href="https://www.pa.gov/agencies/dmv/driver-services/pennsylvania-drivers-manual/online-drivers-manual/pavement-markings">PennDOT: center lines</a></p>
    </div>
  </div>
</section>"""


def render_divided_highway_drill():
    return f"""<section class="content-section shape-crossing-drill" id="divided-highway-check" aria-labelledby="divided-highway-heading">
  <h2 id="divided-highway-heading">Does the median begin or end?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <span role="img" aria-label="Sign A: arrows farther apart at the top, with the median at the top">{SIGN_SVGS["divided-highway"]}</span>
        <span aria-hidden="true">/</span>
        <span role="img" aria-label="Sign B: arrows closer together at the top, with the median at the bottom">{SIGN_SVGS["divided-highway-ends"]}</span>
      </div>
      <figcaption><strong>A:</strong> Divider at the top. <strong>B:</strong> Divider at the bottom.</figcaption>
    </figure>
    <div>
      <p>You are already driving beside a raised median. Which sign warns that the divider will disappear ahead?</p>
      <details class="contrast-transfer">
        <summary>Check where the arrows move</summary>
        <p><strong>B, Divided Highway Ends.</strong> Follow the upward arrow on the right: it moves inward as the divider drops out. Be ready for oncoming traffic across a center line instead of across a physical barrier.</p>
        <p><strong>A, Divided Highway.</strong> The upward arrow bends away from the center toward the top, where the divider begins. Stay in the lane marked for your direction. This is a warning, not a Keep Right sign at an island.</p>
      </details>
      <details class="contrast-transfer">
        <summary>Reverse the situation. You see a painted center line now and sign A ahead. Will the two directions still share an undivided road?</summary>
        <p>No. Trace the right arrow from the bottom. The black divider appears between the arrows as they separate. Looking only at the opposing arrowheads misses the change in separation.</p>
      </details>
      {render_picture_review_return()}
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=25">FHWA Figure 2C-6: W6-1 and W6-2</a> &middot; <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=26">FHWA Sections 2C.20 and 2C.21</a></p>
    </div>
  </div>
</section>"""


def render_railroad_crossing_drill():
    return f"""<section class="content-section shape-crossing-drill" id="railroad-crossing-check" aria-labelledby="railroad-crossing-heading">
  <h2 id="railroad-crossing-heading">Railroad warning ahead or crossing here?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <span role="img" aria-label="Sign A: yellow circle with a black X and two Rs">{SIGN_SVGS["railroad"]}</span>
        <span aria-hidden="true">/</span>
        <span role="img" aria-label="Sign B: white X-shaped crossbuck reading Railroad Crossing">{render_railroad_crossbuck()}</span>
      </div>
      <figcaption><strong>A:</strong> Round advance warning (W10-1). <strong>B:</strong> Crossbuck at the tracks (R15-1).</figcaption>
    </figure>
    <div>
      <p>In a passenger car, you pass A and reach B. The lights are not flashing, but stopped traffic leaves room for only the front half of your car beyond the tracks. Where should you wait?</p>
      <details class="contrast-transfer">
        <summary>Check the decision at the tracks</summary>
        <p><strong>Wait before the tracks.</strong> Even when the lights are off, do not enter unless your entire vehicle can clear the last rail and you can cross safely. Follow any STOP or YIELD sign. Do not enter when lights are flashing or a gate is down or lowering.</p>
      </details>
      <details class="contrast-transfer">
        <summary>What if you have only reached the round warning sign?</summary>
        <p><strong>Prepare to stop.</strong> The yellow circle tells you tracks are ahead; the white crossbuck identifies the crossing itself. Slow down, look both ways, and listen for a train. Follow the actual signs and signals at the tracks.</p>
      </details>
      <p><a class="info-card-link" href="road-signs-practice-test.html?focus=Warning%20signs#practice">Practice the round advance warning sign</a></p>
      {render_picture_review_return()}
      <p><a href="#railroad-stall-response">What if a vehicle stalls on the tracks?</a></p>
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part8r1.pdf">FHWA: Sections 8B.03 and 8B.06</a> &middot; <a href="https://railroads.dot.gov/highway-rail-crossing-and-trespasser-programs/pedestrian-motorist">FRA: crossing safety</a> &middot; <a href="https://www.nhtsa.gov/campaign/railroad-crossing">NHTSA: lights and gates</a></p>{render_worksheet_return("railroad-crossing-check", ROAD_SIGN_SHAPES_SLUG)}
    </div>
  </div>
</section>"""


def render_railroad_stall_response():
    return """<section class="content-section shape-crossing-drill" id="railroad-stall-response" aria-labelledby="railroad-stall-heading">
  <h2 id="railroad-stall-heading">Vehicle stalled on the tracks: get everyone out first</h2>
  <p>Leave the vehicle and move everyone away from the tracks immediately, even if you do not see a train. Do not stay to restart the car or try to push it. If a train is approaching, call 911 once you are clear.</p>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <img src="assets/road-sign-materials/railroad-stall-escape.svg" width="432" height="230" alt="The train approaches from the left on a horizontal track. The escape arrow points diagonally down and left, away from the rails and toward the side the train is coming from.">
      <figcaption>In this single-track example, the train comes from the left. The green arrow leads away from the rails on the near side, not along them.</figcaption>
    </figure>
    <div>
      <details class="contrast-transfer">
        <summary>A train is approaching. Which way do you move after getting out?</summary>
        <p>Following California DMV guidance, move diagonally away from the tracks, angling toward the direction the train is coming from. In this drawing, that means down and left, not straight left along the rails. A collision can throw debris in the train's direction of travel. From a safe distance, call 911.</p>
      </details>
      <details class="contrast-transfer">
        <summary>No train is visible and the warning lights are off. Who do you call?</summary>
        <p>Still get out and move clear first. From a safe place, call the railroad number on the blue-and-white Emergency Notification System sign. Give the posted crossing ID and say a vehicle is blocking the tracks. The California handbook then directs you to call 911. If the sign or number is not safely visible, call 911 from where you are safe and describe the crossing. Do not go back onto the tracks to read the sign.</p>
      </details>
      <p class="contrast-source"><a href="https://www.dmv.ca.gov/portal/handbook/california-driver-handbook/safe-driving-cont2/">California DMV: Disabled Vehicles on Railroad Tracks</a> &middot; <a href="https://railroads.dot.gov/railroad-safety/divisions/crossing-safety-and-trespass-prevention/emergency-notification">FRA: blue-and-white emergency sign and crossing ID</a> &middot; <a href="https://www.nhtsa.gov/campaign/railroad-crossing">NHTSA: stalled vehicle and 911 fallback</a></p>
    </div>
  </div>
</section>"""


def render_intersection_warning_drill():
    examples = [
        ("A", "crossroad", "yellow diamond with a black cross with four arms"),
        ("B", "side-road", "yellow diamond with a vertical line that continues past one branch on the right"),
        ("C", "t-intersection", "yellow diamond with a vertical stem that ends at a horizontal bar"),
    ]
    pictures = "".join(
        f'<div>{render_road_sign_image(key, label + ": " + clue, lazy=False)}<b>{label}</b></div>'
        for label, key, clue in examples
    )
    focus = urlencode({"mode": "road-signs-core", "focus": "Intersection warning signs"})
    return f'''<section class="content-section shape-crossing-drill" id="intersection-warning-check" aria-labelledby="intersection-warning-heading">
  <h2 id="intersection-warning-heading">Which road continues at the intersection?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-trio">{pictures}</div>
      <figcaption>Trace your approach from the bottom of each symbol. Look for a line that continues straight, a branch that joins it, or a line that ends.</figcaption>
    </figure>
    <div>
      <details class="contrast-transfer">
        <summary>A street joins from your right, but you can keep going straight. Which picture fits?</summary>
        <p><strong>B is the Side Road sign.</strong> The black branch comes in from the right, but your road continues. Watch for drivers entering from that street. It is not an instruction to turn right.</p>
      </details>
      <details class="contrast-transfer">
        <summary>Which picture means you cannot continue straight, and does that sign tell you who goes first?</summary>
        <p><strong>C is the T-Intersection sign.</strong> Your road ends at the cross street, so prepare to turn where permitted. In A, a Crossroad sign, your road continues, but check both sides for traffic. These are advance warning signs and do not assign priority. Read the controls at the junction and apply your state's rules.</p>
      </details>
      <details class="contrast-transfer">
        <summary>In California, you approach from the stem of a T with no stop sign, yield sign, or signal. A bicyclist is riding straight on the through road. Who goes first?</summary>
        <p><strong>In this California example, yield to the bicyclist on the through road.</strong> The yellow sign helps you predict the junction's shape; California's right-of-way rule determines who yields.</p>
      </details>
      <p><a class="info-card-link" href="road-signs-practice-test.html?{esc(focus)}#practice">Practice these intersection signs</a></p>
      {render_picture_review_return()}
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf">FHWA: Intersection Warning Signs, section 2C.41</a> &middot; <a href="https://www.pa.gov/agencies/dmv/driver-services/pennsylvania-drivers-manual/online-drivers-manual/signs">PennDOT: intersection diagrams</a> &middot; <a href="https://www.dmv.ca.gov/portal/handbook/california-driver-handbook/laws-and-rules-of-the-road/">California DMV: uncontrolled T-intersections</a></p>
    </div>
  </div>
</section>'''


def render_hill_warning_drill():
    crest_sign = (
        '<svg viewBox="0 0 220 160" aria-hidden="true">'
        '<polygon points="110,14 190,80 110,146 30,80" fill="#f6d54a" stroke="#222" stroke-width="5"/>'
        '<g text-anchor="middle" fill="#111" font-family="Arial, sans-serif" font-size="18" font-weight="900">'
        '<text x="110" y="63">HILL</text><text x="110" y="85">BLOCKS</text><text x="110" y="107">VIEW</text>'
        '</g></svg>'
    )
    return f"""<section class="content-section shape-crossing-drill" id="hill-warning-check" aria-labelledby="hill-warning-heading">
  <h2 id="hill-warning-heading">Steep descent or a hill that blocks your view?</h2>
  <div class="contrast-lesson-grid">
    <figure class="contrast-scene">
      <div class="contrast-sign-pair">
        <span role="img" aria-label="Sign A: yellow diamond showing a truck angled down to the left above a solid slope">{SIGN_SVGS["hill-ahead"]}</span>
        <span aria-hidden="true">/</span>
        <span role="img" aria-label="Sign B: yellow diamond reading Hill Blocks View">{crest_sign}</span>
      </div>
      <figcaption><strong>A:</strong> Hill (W7-1). <strong>B:</strong> Hill Blocks View (W7-6).</figcaption>
    </figure>
    <div>
      <details class="contrast-transfer">
        <summary>You are in a passenger car and the road drops away ahead. Does the truck symbol mean the warning is only for trucks?</summary>
        <p><strong>No. A warns of a steep descent.</strong> Reduce speed before the downgrade. If you need a lower gear or a downhill mode, select the one appropriate for your vehicle before descending. Follow any additional signs on the grade.</p>
      </details>
      <details class="contrast-transfer">
        <summary>The crest hides the road ahead. Is the main problem controlling downhill speed or seeing far enough to stop?</summary>
        <p><strong>B warns that the crest limits how far you can see.</strong> Slow before the crest so you have room to stop within the visible road. Do not pull out to pass when you cannot see oncoming traffic. A yellow advisory-speed plaque may give a recommended speed for that crest; it is not a guarantee that the speed is safe in every condition.</p>
      </details>
      <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=23">FHWA: Hill and Hill Blocks View, Figure 2C-5</a> &middot; <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf#page=24">FHWA: hills with limited sight distance</a> &middot; <a href="https://www.dmv.ca.gov/portal/handbook/california-driver-handbook/navigating-the-roads/">California DMV: passing with limited visibility</a></p>
    </div>
  </div>
</section>"""


def render_road_sign_shapes_page():
    records = road_sign_shape_records()
    stats = "".join(
        f'<div><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in [(str(len(records)), "shape/color rules"), ("4", "main sign families"), ("0", "signup required")]
    )
    quick_cards = "".join(
        f"""<article>
  {render_shape_swatch(record)}
  <div><span>{esc(record["color"])}</span><strong>{esc(record["label"])}</strong><p>{esc(record["action"])}</p></div>
</article>"""
        for record in records[:6]
    )
    decision_cards = "".join(
        f'<article><span>{esc(label)}</span><strong>{esc(title)}</strong><p>{esc(text)}</p></article>'
        for label, title, text in [
            ("Step 1", "Notice the color", "Color is a clue, not the full answer. Both a school sign and a general pedestrian warning can be yellow-green."),
            ("Step 2", "Check the shape and symbol", "Use the outline and the symbol together. A pentagon with two figures is not the same as a diamond with one."),
            ("Step 3", "Translate to action", "Permit tests usually want the driver action: stop, yield, slow, do not enter, or prepare for a hazard."),
            ("Step 4", "Practice the weak family", "After you identify the pattern, open the linked road-sign or regulatory-sign quiz."),
        ]
    )
    table_rows = "".join(f"""<tr data-score-row data-state-name="{esc((record["label"] + " " + record["color"] + " " + record["category"] + " " + record["examples"]).lower())}">
  <th scope="row">{esc(record["label"])}</th>
  <td>{esc(record["color"])}</td>
  <td>{esc(record["category"])}</td>
  <td>{esc(record["action"])}</td>
  <td>{esc(record["examples"])}</td>
</tr>""" for record in records)
    faq = [
        {
            "q": "What road sign shape is always stop?",
            "a": "A red octagon is used for stop. On a permit test, translate it into the action: come to a complete stop, yield, then proceed only when safe.",
        },
        {
            "q": "What do yellow diamond signs mean?",
            "a": "Yellow diamond signs are warning signs. They usually tell you to slow down, scan ahead, and prepare for a road condition such as merging traffic, lane endings, crossings, or slippery pavement.",
        },
        {
            "q": "What do brown road signs mean?",
            "a": "Brown road signs usually point to recreation, parks, historic, cultural, or tourist destinations. They are guide signs, not warning or regulatory signs.",
        },
        {
            "q": "Are black and white road signs regulatory signs?",
            "a": "Many black-and-white rectangular signs are regulatory signs, such as speed limit, lane-use, parking, and turn-control signs. Read the words and arrows as driver actions.",
        },
        {
            "q": "Are road sign colors the same in every state?",
            "a": "Core U.S. sign colors and shapes are broadly standardized, but each state handbook can use its own wording and examples. Use this finder for recognition, then confirm with your state driver handbook.",
        },
        {
            "q": "Should I study sign shapes before taking practice tests?",
            "a": "Yes. Shape and color recognition makes image questions faster because you can identify the sign family before reading every answer choice.",
        },
    ]
    body = f"""<section class="hero tool-hero shape-hero">
  <div class="tool-hero-grid">
    <div>
      <p class="eyebrow">Road sign shapes and colors</p>
      <h1>{esc(ROAD_SIGN_SHAPES_PAGE["title"])}</h1>
      <p class="lede">Search the sign clue you remember, then turn color, shape, category, and driver action into a faster DMV road-sign answer.</p>
      {render_last_updated(ROAD_SIGN_SHAPES_PAGE["lastUpdated"])}
      <div class="hero-actions">
        <a href="#shape-color-finder">Open finder</a>
        <a href="#crossing-shape-check">Compare crossings</a>
        <a href="#shape-reference">Shape table</a>
        <a href="road-signs-practice-test.html#practice">Road signs quiz</a>
        <a href="regulatory-traffic-signs-practice-test.html#practice">Regulatory quiz</a>
      </div>
    </div>
    <aside class="tool-hero-panel shape-hero-panel" aria-label="Shape and color preview">
      <div class="panel-status"><span>Free guide</span><strong>Visual first</strong></div>
      <div class="shape-preview-grid">{quick_cards}</div>
      <div class="hero-stat-strip">{stats}</div>
    </aside>
  </div>
</section>
<section class="task-console" aria-label="Road sign reading sequence">
  <div class="tool-section-head">
    <span class="eyebrow">Permit-test method</span>
    <h2>Read the sign before you read the answer choices</h2>
    <p class="section-intro">Read the color, shape and symbol, then name the driver action. If two signs share the same shape and color, compare what their symbols show. <a href="#divided-highway-check">Try the median signs</a> or <a href="#railroad-crossing-check">compare the railroad warning and crossbuck</a>.</p>
  </div>
  <div class="task-console-grid">{decision_cards}</div>
</section>
{render_road_sign_shapes_finder()}
{render_crossing_shape_drill()}
{render_school_crossing_location_drill()}
{render_railroad_crossing_drill()}
{render_railroad_stall_response()}
{render_passing_sign_drill()}
{render_divided_highway_drill()}
{render_intersection_warning_drill()}
{render_hill_warning_drill()}
<section class="content-section">
  <h2>Shape and color traps that slow learners down</h2>
  <p>Color narrows the possibilities but cannot tell you the action by itself. Red panels can mark different entry controls, red slashes show prohibited movements, and a pennant is not an arrow telling you to move right.</p>
</section>
<section class="card-group">
  <h2>Practice by the clue you remember</h2>
  <p class="section-intro">Use this when you remember only the color, shape, or symbol from a road-sign question.</p>
  <div class="card-grid">
    <article class="info-card"><span>Yellow diamond</span><h3>Warning signs and hazards</h3><p>Yellow diamond signs usually warn about curves, merges, signals, crossings, slippery roads, lane endings, or other conditions that require slowing and scanning ahead.</p><a class="info-card-link" href="road-signs-practice-test.html?focus=Warning%20signs#practice">Practice warning signs</a></article>
    <article class="info-card"><span>Red and white</span><h3>Stop, yield, entry, and prohibited movement</h3><p>Red is the fastest clue for stop, yield, do not enter, wrong way, or a movement blocked by a slash such as no right turn or no U-turn.</p><a class="info-card-link" href="regulatory-traffic-signs-practice-test.html?focus=Prohibited%20entry%20signs#practice">Practice red regulatory signs</a></article>
    <article class="info-card"><span>Black and white</span><h3>Rules, lane use, and speed control</h3><p>Black-and-white rectangular signs often tell you a legal rule: speed limit, lane use, one way, keep right, turn control, or parking restriction.</p><a class="info-card-link" href="regulatory-traffic-signs-practice-test.html?focus=Lane%20and%20direction%20signs#practice">Practice rule signs</a></article>
    <article class="info-card"><span>Brown guide</span><h3>Parks, recreation, and cultural destinations</h3><p>Brown signs are usually guide signs. They help you recognize destinations, not immediate right-of-way or hazard decisions.</p><a class="info-card-link" href="road-signs-practice-test.html#practice">Practice mixed signs</a></article>
  </div>
</section>
<section class="requirements-table" id="shape-reference" data-state-filter-scope>
  <div class="tool-section-head">
    <span class="eyebrow">Reference table</span>
    <h2 id="shape-reference-heading">Road sign shape and color meanings</h2>
    <p class="section-intro">Look up a shape, color or symbol. <a href="#hill-warning-check">Compare two hill warnings</a> or <a href="#marking-signal-reference">compare lines and flashing signals</a>.</p>
  </div>
  <div class="state-filter">
    <label for="shape-reference-filter">Filter shapes</label>
    <input id="shape-reference-filter" type="search" placeholder="Filter by color, category, action, or example..." data-state-filter>
    <a href="road-signs-practice-test.html#sign-meaning-finder">Open sign meaning finder</a>
  </div>
  <div class="requirements-table-scroll" role="region" aria-labelledby="shape-reference-heading" tabindex="0">
    <table>
      <thead><tr><th>Shape</th><th>Color</th><th>Family</th><th>Driver action</th><th>Examples</th></tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>
</section>
<section class="content-section shape-crossing-drill" id="marking-signal-reference">
  <h2>When a line or a flashing light changes the answer</h2>
  <p>First identify what controls your movement: a sign beside the road, a line on the road, or the signal facing your lane.</p>
  <p>At two intersections on the same route, one round light flashes red and the other flashes yellow. Where is a complete stop required?</p>
  <details class="contrast-transfer">
    <summary>Compare flashing red and flashing yellow</summary>
    <p><strong>Flashing red:</strong> Make a complete stop at the stop line. Without a line, stop before the crosswalk, or before the intersection if there is no crosswalk. Follow the right-of-way rules for a stop before moving. <strong>Flashing yellow:</strong> Slow down and proceed with caution; the light alone does not require a stop. Yield as required and obey any signs or lane markings.</p>
  </details>
  <p class="contrast-source"><a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part4r1.pdf#page=2">FHWA: flashing signal meanings</a>. These examples use round intersection signals, not arrow signals or pedestrian beacons.</p>
  <p>Do not rely on the absence of a sign to interpret a road marking. <a href="#passing-sign-check">Compare a solid line and a passing sign</a>.</p>
  <p>Identify a crossing warning by its outline and symbol, not color alone. <a href="#crossing-shape-check">Compare pedestrian and school crossing cues</a>.</p>
</section>
<section class="hub-primary">
  <h2>Practice after the shape guide</h2>
  <div class="hub-action-grid">
    <a class="hub-action" href="road-signs-practice-test.html#practice"><span>All signs</span><strong>Road Signs Practice Test</strong><p>Use the full image practice set after reviewing shape and color families.</p></a>
    <a class="hub-action" href="regulatory-traffic-signs-practice-test.html#practice"><span>Rules</span><strong>Regulatory Traffic Signs Practice</strong><p>Use this if red, white, stop, yield, speed, no-entry, or no-turn signs feel slow.</p></a>
    <a class="hub-action" href="dmv-practice.html#state-paths"><span>State path</span><strong>Choose your DMV state</strong><p>Move into state-specific permit questions, road signs, checklist, and official-source links.</p></a>
  </div>
</section>
{render_faq(faq)}
{render_sources([
  {"label": "FHWA: Manual on Uniform Traffic Control Devices", "url": "https://mutcd.fhwa.dot.gov/"},
  {"label": "FHWA: Sign principles and types", "url": "https://highways.dot.gov/safety/local-rural/maintenance-signs-and-sign-supports/ii-sign-principles-and-types"},
])}
{render_related(["dmv-road-signs-cheat-sheet", "dmv-road-sign-flashcards", "road-signs-practice-test", "regulatory-traffic-signs-practice-test", "florida-dmv-road-signs-practice", "dmv-permit-test-requirements-by-state"])}
{render_ad("Future ad")}"""
    return page_shell(
        ROAD_SIGN_SHAPES_PAGE["title"],
        ROAD_SIGN_SHAPES_PAGE["description"],
        f"/{ROAD_SIGN_SHAPES_SLUG}.html",
        body,
        "tool-page shape-page",
        page_schema(ROAD_SIGN_SHAPES_PAGE["title"], ROAD_SIGN_SHAPES_PAGE["description"],
                    url_for(f"/{ROAD_SIGN_SHAPES_SLUG}.html"), "LearningResource",
                    resource_type="Reference guide", educational_use="Study"),
        extra_head='<link rel="stylesheet" href="assets/road-sign-materials.css">',
    )


def render_cheat_group_link(group):
    path = group["practice"]
    tool = TOOL_BY_SLUG[path["tool"]]
    mode = next(mode for mode in tool["quizModes"] if mode["id"] == path["mode"])
    questions = quiz_questions(mode["quiz"], mode)
    sign_keys = {sign["image"] for sign in group["signs"]}
    if path.get("focus"):
        questions = [question for question in questions if question.get("image") in sign_keys]
    if {question.get("image") for question in questions} != sign_keys:
        raise ValueError(f"Study sheet and practice pictures do not match: {group['label']}")
    href = road_sign_group_practice_href(group)
    label = f'Practice {len(questions)} questions'
    group_label = esc(label + ": " + group["label"])
    return (
        f'<a class="cheat-group-practice-link info-card-link" href="{esc(href)}" aria-label="{group_label}">{esc(label)}</a>'
        f'<a class="cheat-print-group-link" href="{esc(url_for("/" + href))}" aria-label="{group_label}">{esc(label)} online</a>'
    )


def render_worksheet_return(fragment, slug=None):
    if not fragment:
        return ""
    answers = []
    if fragment == "practice" and slug == ROAD_SIGN_PICTURE_SLUG:
        answers.extend(f"worksheet-sign-{n}" for n, _ in enumerate(classroom.RECOGNITION_ITEMS, 1))
    for number, (_, _, _, _, (_, href)) in enumerate(classroom.DECISION_CASES, 1):
        destination = urlsplit(href)
        if destination.fragment == fragment and (not slug or destination.path == f"{slug}.html"):
            answers.append(f"worksheet-decision-{number}")
    if not answers:
        return ""
    return (f'<div data-worksheet-return="{esc(" ".join(answers))}" hidden>'
            f'<a class="info-card-link" href="{ROAD_SIGN_CHEAT_SHEET_SLUG}.html#online-worksheet">Return to this worksheet answer</a></div>')


def worksheet_review_href(href, answer_id):
    destination = urlsplit(href)
    query = urlencode([*parse_qsl(destination.query), ("return", answer_id)])
    return destination._replace(query=query).geturl()


def render_online_classroom_worksheet():
    cards = {record["image"]: record for record in road_sign_flashcard_records()}
    practice = sign_lookup_drills(TOOL_BY_SLUG[ROAD_SIGN_PICTURE_SLUG])
    pictures = []
    for number, (_, image, name, action) in enumerate(classroom.RECOGNITION_ITEMS, 1):
        card = cards[image]
        answer_id = f"worksheet-sign-{number}"
        pictures.append(f"""<li>
  <img src="{esc(road_sign_image_path(image))}" alt="{esc(card["cue"])}" width="220" height="160" loading="lazy">
  <details><summary>Check sign {number}</summary><p id="{answer_id}" tabindex="-1"><strong>{esc(name)}</strong>. {esc(action)}</p>
    <p><a href="{esc(worksheet_review_href(practice[image], answer_id))}" aria-label="{esc(f'Practice the sign group for {name}')}">Practice this sign group</a></p>
  </details>
</li>""")

    decisions = []
    for number, (prompt, options, answer, reason, (review_label, review_href)) in enumerate(classroom.DECISION_CASES, 1):
        choices = "".join(f"<li>{esc(option)}</li>" for option in options)
        letter = "ABC"[answer]
        answer_id = f"worksheet-decision-{number}"
        decisions.append(f"""<li>
  <p><strong>{esc(prompt)}</strong></p>
  <ol type="A">{choices}</ol>
  <details><summary>Check decision {number}</summary><p id="{answer_id}" tabindex="-1"><strong>{letter}. {esc(options[answer])}</strong> {esc(reason)}</p>
    <p><a href="{esc(worksheet_review_href(review_href, answer_id))}">{esc(review_label)}</a></p>
  </details>
</li>""")

    return f"""<section class="content-section online-classroom-worksheet" id="online-worksheet" aria-labelledby="online-worksheet-title" tabindex="-1">
  <h2 id="online-worksheet-title">Road signs worksheet: online self-check</h2>
  <p class="worksheet-intro">The same student activity as the classroom PDF. This is practice, not a permit-test score.</p>
  <details class="worksheet-part">
    <summary>1. Name eight road signs</summary>
    <p>For each picture, name the sign and say what you would do before checking the answer.</p>
    <ol class="worksheet-pictures" role="list">{"".join(pictures)}</ol>
  </details>
  <details class="worksheet-part">
    <summary>2. Make eight driving decisions</summary>
    <p>Pick an action in each situation, then compare your reasoning with the answer.</p>
    <ol class="worksheet-decisions">{"".join(decisions)}</ol>
  </details>
  <details class="worksheet-part">
    <summary>3. Apply the rule to a different situation</summary>
    <p>{esc(classroom.TRANSFER_PROMPT)}</p>
    <details><summary>Check your reasoning</summary><p id="worksheet-transfer" tabindex="-1">{esc(classroom.TRANSFER_KEY)}</p>
      <p><a href="{esc(worksheet_review_href('road-sign-learning-loop.html?concept=merge-lane-ends#lesson-merge-lane-ends', 'worksheet-transfer'))}">Try the Added Lane comparison</a></p>
    </details>
  </details>
  <p class="worksheet-next"><a href="road-signs-practice-test.html?mode=road-signs-starter#practice">Try the 10-question picture quiz</a></p>
  <p class="worksheet-sources">Study references: <a href="{esc(classroom.PENNDOT_SIGNS_URL)}">PennDOT driver manual: signs</a> and
  <a href="{esc(classroom.FHWA_FLAGGER_URL)}">FHWA flagger procedures (section 6D.05)</a>. See your state handbook for local rules.</p>
</section>"""


def render_road_sign_cheat_sheet_page():
    source_tool = TOOL_BY_SLUG["road-signs-practice-test"]
    groups = source_tool.get("signLibrary", {}).get("groups", [])
    rendered_groups = []
    sign_count = 0
    practice_page = url_for(f"/{ROAD_SIGN_CHEAT_SHEET_SLUG}.html")
    for group in groups:
        signs = []
        for sign in group.get("signs", []):
            sign_count += 1
            lesson = SIGN_LESSONS.get(sign["image"])
            link = ""
            if lesson:
                href, label = lesson
                href = href.removeprefix(ROAD_SIGN_CHEAT_SHEET_SLUG + ".html")
                link = f'<a class="sheet-lesson" href="{esc(href)}">{esc(label)}</a>'
            signs.append(f"""<article class="cheat-sign-card">
  <div class="cheat-sign-visual">{render_road_sign_image(sign["image"], sign["title"], lazy=False)}</div>
  <div><strong>{esc(sign["title"])}</strong><p>{esc(sign["meaning"])}</p>
{link}
    <label class="sheet-sign-picker" data-sheet-sign-picker hidden>
      <input type="checkbox" value="{esc(sign["image"])}" data-sheet-sign aria-label="{esc(f'Select for review: {sign["title"]}')}">
      <span>Select for review</span>
    </label>
  </div>
</article>""")
        rendered_groups.append(f"""<section class="cheat-group">
  <div class="cheat-group-head"><h2>{esc(group.get("label", "Road signs"))}</h2><div><p>{esc(group.get("text", ""))}</p>{render_cheat_group_link(group)}</div></div>
  <div class="cheat-sign-grid">{"".join(signs)}</div>
  <p data-sheet-sign-picker hidden><a href="#sheet-selection">Go to selected signs</a></p>
</section>""")

    body = f"""<section class="hero tool-hero printable-resource-hero">
  <div class="tool-hero-grid">
    <div>
      <p class="eyebrow">Free printable DMV study sheet</p>
      <h1>{esc(ROAD_SIGN_CHEAT_SHEET_PAGE["title"])}</h1>
      <p class="lede">Use this no-email, no-signup reference to review {sign_count} common U.S. road signs by picture, meaning, shape, and color. Print it, mark the signs that feel slow, then practice only those groups.</p>
      {render_last_updated(ROAD_SIGN_CHEAT_SHEET_PAGE["lastUpdated"])}
      <div class="hero-actions print-sheet-toolbar">
        <a href="dmv-road-signs-cheat-sheet.pdf" download data-resource-download="dmv_road_signs_cheat_sheet_pdf">Download PDF</a>
        <a href="dmv-road-signs-classroom-worksheet.pdf" download data-resource-download="dmv_road_signs_classroom_worksheet_pdf">Classroom worksheet + answer key</a>
        <button type="button" data-print-page hidden>Print cheat sheet</button>
        <a href="road-signs-practice-test.html?mode=road-signs-starter#practice">Start 10 picture questions</a>
        <a href="dmv-road-sign-flashcards.html">Open flashcards</a>
      </div>
      <a class="info-card-link" href="#online-worksheet">Use the online worksheet</a>
    </div>
    <aside class="tool-hero-panel" aria-label="Cheat sheet summary">
      <div class="panel-status"><span>Free resource</span><strong>No email required</strong></div>
      {render_sign_preview_strip(external_images=True)}
      <div class="panel-facts"><div><span>Included</span><strong>{sign_count} original sign pictures</strong></div><div><span>Print layout</span><strong>Compact two-column study sheet</strong></div><div><span>Best next step</span><strong>Quiz the signs you cannot name quickly</strong></div></div>
    </aside>
  </div>
</section>
{render_contrast_practice_links(f'{ROAD_SIGN_CHEAT_SHEET_SLUG}.html')}
{render_curve_warning_check()}
<section class="printable-road-sign-sheet" id="printable-sheet">
  <header class="printable-sheet-head">
    <div><p class="eyebrow">TestDayTools printable reference</p><h2>DMV road signs and meanings</h2></div>
    <p>{sign_count} common signs. Read the picture first, then say the driver action before checking the meaning.</p>
  </header>
  <div class="print-practice-access">
    <img src="assets/road-sign-practice-qr.svg" alt="QR code for the online study sheet and practice groups" width="82" height="82">
    <p><strong>Practice only the signs you missed.</strong> Scan to find the same groups online, or go to <a href="{esc(practice_page)}#printable-sheet">{esc(practice_page.removeprefix("https://"))}</a>.</p>
  </div>
  <div class="sheet-selection" id="sheet-selection" data-sheet-selection hidden>
    <h2 tabindex="-1">My signs to review</h2>
    <p data-sheet-sign-count role="status">No signs selected</p>
    <p data-sheet-sign-names hidden></p>
    <div class="sheet-selection-actions">
      <a href="dmv-road-sign-flashcards.html#sheet-selection-cards" data-sheet-flashcards hidden>Review selected flashcards</a>
      <button type="button" data-sheet-clear hidden>Clear selection</button>
    </div>
  </div>
  <div class="cheat-legend" role="group" aria-label="Six colors used in this study sheet">
    <div><span class="legend-swatch legend-red"></span><strong>Red</strong><p>Stop, yield, or a restriction.</p></div>
    <div><span class="legend-swatch legend-yellow"></span><strong>Yellow</strong><p>General warning. Read the symbol.</p></div>
    <div><span class="legend-swatch legend-orange"></span><strong>Orange</strong><p>Temporary traffic control, such as work zones.</p></div>
    <div><span class="legend-swatch legend-yellow-green"></span><strong>Yellow-green</strong><p>School warnings and some pedestrian or bicycle warnings.</p></div>
    <div><span class="legend-swatch legend-white"></span><strong>White</strong><p>Often a regulation, such as speed or direction.</p></div>
    <div><span class="legend-swatch legend-blue"></span><strong>Blue</strong><p>Services such as fuel or a hospital.</p></div>
  </div>
  <p class="cheat-legend-note">Use color as a clue, then check the shape, symbol, or words. Yellow-green alone does not set a school speed limit.</p>
  {"".join(rendered_groups)}
  <section class="cheat-review-panel" aria-label="Road sign review notes">
    <div>
      <p class="eyebrow">Your next review</p>
      <h2>Turn slow signs into one focused quiz</h2>
      <ol>
        <li>Cover the meanings and name the driver action.</li>
        <li>Write down only the signs that still feel slow.</li>
        <li>Record the score below after the full 40-question round.</li>
      </ol>
    </div>
    <div class="cheat-review-fields">
      <p><strong>Signs to review</strong><span></span></p>
      <p><strong>Official manual section</strong><span></span></p>
      <p class="cheat-review-score"><strong>Next quiz score</strong><span>____ / 40</span><strong>Review date</strong><span>____________</span></p>
    </div>
  </section>
  <footer class="printable-sheet-foot">
    <p><strong>Study loop:</strong> Cover the meanings, name each sign and driver action, then revisit the group you missed at {esc(practice_page.removeprefix("https://"))}.</p>
    <p><strong>Educational-use permission:</strong> Teachers, libraries, driving schools, and families may print and share this unmodified PDF for noncommercial education when the TestDayTools credit and page URL remain visible. No resale, rebranding, or adaptation.</p>
    <p><strong>Material check {esc(road_sign_materials()["checkedOn"])}:</strong> Illustrations and labels checked for cross-material consistency; the web page records the scope and official sources. These simplified pictures are not an instructor assessment or a substitute for your state handbook.</p>
  </footer>
</section>
{render_decision_checks()}
<section class="card-group">
  <h2>Turn the sheet into permit-test practice</h2>
  <div class="card-grid">
    <article class="info-card"><span>1. Scan</span><h3>Name the driver action</h3><p>Say stop, yield, merge, slow, watch, or prohibited movement before reading the definition.</p></article>
    <article class="info-card"><span>2. Mark</span><h3>Circle only slow signs</h3><p>A short weak-sign list is more useful than repeatedly studying signs you already recognize.</p></article>
    <article class="info-card"><span>3. Test</span><h3>Use pictures without the labels</h3><p>Use a group link to revisit weak signs. Use the full round for a score out of 40.</p><a class="info-card-link" href="road-signs-practice-test.html?mode=road-signs-core#practice">Start the full 40-question round</a></article>
  </div>
</section>
<section class="card-group">
  <h2>Use this resource with a class or library page</h2>
  <p class="section-intro">This page is designed to be shared as a live, free study link. Students can open it without an account, print their own copy, and move from the reference sheet into picture practice.</p>
  <div class="card-grid">
    <article class="info-card"><span>Share</span><h3>Link to the live page</h3><p>Use the page URL on a class, counseling, driver-education, or library resource list so learners receive the current sheet, source note, and practice links together.</p></article>
    <article class="info-card"><span>Teach</span><h3>Run a 10-minute recall check</h3><p>Have learners cover the meanings, name each sign and driver action, circle slow answers, then open the matching picture quiz instead of rereading every card.</p></article>
    <article class="info-card"><span>Verify</span><h3>Keep state rules authoritative</h3><p>The illustrations support recognition of common U.S. signs. Learners should confirm state-specific laws, wording, and permit-test requirements in their official driver handbook.</p></article>
  </div>
</section>
<section class="classroom-pack-band" id="classroom-worksheet">
  <div>
    <p class="eyebrow">Ready-to-use classroom activity</p>
    <h2>Road signs worksheet and answer key</h2>
    <p>Use the three-page Letter PDF for an independent review, teen program, homeschool lesson, or driver-education warm-up. Students identify eight original sign illustrations, answer eight driver-action questions, and record the next weak area. Page three includes the answer key and a 10-minute teaching plan.</p>
    <ul>
      <li>No student account or email required.</li>
      <li>Original prompts and simplified illustrations.</li>
      <li>Unmodified sharing allowed for noncommercial education with credit.</li>
    </ul>
    <a class="info-card-link" href="#online-worksheet">Use the online worksheet</a>
  </div>
  <div class="classroom-pack-action">
    <span>3-page US Letter PDF</span>
    <strong>Student worksheet + facilitator answer key</strong>
    <a href="dmv-road-signs-classroom-worksheet.pdf" download data-resource-download="dmv_road_signs_classroom_worksheet_pdf">Download classroom pack</a>
  </div>
</section>
{render_online_classroom_worksheet()}
<section class="content-section" id="educational-use-license">
  <h2>Permission for teachers, libraries, and families</h2>
  <p>Teachers, libraries, driving schools, families, and other noncommercial educators may print and share the unmodified PDF for noncommercial educational use when the TestDayTools credit and this page URL remain visible. Do not sell, rebrand, adapt, or include the resource in a paid product, and do not imply endorsement by a DMV or government agency.</p>
  <p>This permission applies only to sharing the unmodified cheat-sheet PDF and classroom worksheet PDF. TestDayTools branding, site code, separate reuse of quiz questions, and separate reuse of the original illustrations are not included. All other rights are reserved.</p>
</section>
{render_material_links()}
{render_material_review()}
{render_sources([
  {"label": "FHWA: Common Uses of Sign Colors, Table 2A-2", "url": "https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2ar1.pdf#page=6"},
  {"label": "FHWA: School warning sign colors, Part 7", "url": "https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part7r1.pdf#page=4"},
  {"label": "FHWA: Workers sign (W21-1), Figure 6H-1 and section 6H.18", "url": "https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part6r1.pdf#page=37"},
])}
{render_related(["road-signs-practice-test", "new-york-dmv-road-signs-practice", "dmv-road-sign-flashcards", "road-sign-shapes-and-colors-finder", "regulatory-traffic-signs-practice-test"])}
{render_ad("Future ad")}"""
    canonical = url_for(f"/{ROAD_SIGN_CHEAT_SHEET_SLUG}.html")
    resource_schema = schema(
        ROAD_SIGN_CHEAT_SHEET_PAGE["title"],
        ROAD_SIGN_CHEAT_SHEET_PAGE["description"],
        canonical,
        "LearningResource",
        resource_type=["Cheat sheet", "Worksheet", "Answer key"],
        educational_use=["Study", "Classroom review", "Instruction"],
    )
    resource_schema["license"] = f"{canonical}#educational-use-license"
    resource_schema["usageInfo"] = f"{canonical}#educational-use-license"
    resource_schema["isAccessibleForFree"] = True
    resource_schema["copyrightHolder"] = {"@type": "Organization", "name": SITE["name"]}
    resource_schema["interactivityType"] = "mixed"
    resource_schema["typicalAgeRange"] = "14-18"
    resource_schema["teaches"] = [
        "Recognize common U.S. road signs",
        "Connect road sign shapes and colors to driver actions",
        "Identify signs that need more permit-test practice",
    ]
    resource_link = (
        '  <link rel="alternate" type="application/pdf" '
        'href="dmv-road-signs-classroom-worksheet.pdf" '
        'title="DMV Road Signs Classroom Worksheet and Answer Key">'
    )
    return page_shell(
        ROAD_SIGN_CHEAT_SHEET_PAGE["title"],
        ROAD_SIGN_CHEAT_SHEET_PAGE["description"],
        f"/{ROAD_SIGN_CHEAT_SHEET_SLUG}.html",
        body,
        "tool-page road-sign-cheat-sheet-page",
        [resource_schema, breadcrumb_schema(ROAD_SIGN_CHEAT_SHEET_PAGE["title"], canonical)],
        social_image="assets/dmv-road-signs-cheat-sheet-preview.png",
        extra_head=resource_link + '<link rel="stylesheet" href="assets/road-sign-materials.css">',
    )


def render_road_sign_flashcards_page():
    records = road_sign_flashcard_records()
    filters = []
    seen_filters = set()
    for record in records:
        if record["filter"] not in seen_filters:
            filters.append((record["filter"], record["category"]))
            seen_filters.add(record["filter"])
    filter_options = '<option value="all">All signs</option><option value="review">Saved for review</option>' + "".join(
        f'<option value="{esc(value)}">{esc(label)}</option>'
        for value, label in filters
    )
    cards = []
    for index, record in enumerate(records):
        cards.append(f"""<article class="flashcard{" is-active" if index == 0 else ""}" data-flashcard data-card-id="{esc(record["id"])}" data-card-filter="{esc(record["filter"])}" data-card-query="{esc(record["query"])}" aria-hidden="{"false" if index == 0 else "true"}">
  <div class="flashcard-inner">
    <div class="flashcard-face flashcard-front">
      <span class="flashcard-sign" role="img" aria-label="{esc(record["cue"])}">{SIGN_SVGS.get(record["image"], "")}</span>
    </div>
    <div class="flashcard-face flashcard-back" id="flashcard-answer-{esc(record["id"])}" hidden>
      <span class="flashcard-category">{esc(record["category"])}</span>
      <strong>{esc(record["title"])}</strong>
      <p>{esc(record["meaning"])}</p>
    </div>
  </div>
  <div class="flashcard-card-actions">
    <button type="button" data-flashcard-flip aria-expanded="false" aria-controls="flashcard-answer-{esc(record["id"])}">Reveal answer</button>
    <a href="{esc(record["practice"])}">Practice this group</a>
  </div>
</article>""")
    study_cards = "".join(
        f'<article><span>{esc(label)}</span><strong>{esc(title)}</strong><p>{esc(text)}</p></article>'
        for label, title, text in [
            ("1", "Look at shape first", "Identify whether the card is regulatory, warning, school, service, or work-zone before reading words."),
            ("2", "Say the driver action", "Convert each card into an action such as stop, yield, slow, do not enter, or prepare for a hazard."),
            ("3", "Mark review honestly", "Use Review again for slow cards. The deck keeps counts on this browser."),
            ("4", "Quiz the weak group", "After one pass, open the regulatory quiz first if no-turn, one-way, keep-right, or no-passing cards still feel slow."),
        ]
    )
    body = f"""<section class="hero tool-hero flashcard-hero">
  <div class="tool-hero-grid">
    <div>
      <p class="eyebrow">Road sign flashcards</p>
      <h1>{esc(ROAD_SIGN_FLASHCARDS_PAGE["title"])}</h1>
      <p class="lede">Flip DMV road sign pictures, mark the slow ones, save review cards in this browser, then jump into the matching road-sign practice test.</p>
      {render_last_updated(ROAD_SIGN_FLASHCARDS_PAGE["lastUpdated"])}
      <div class="hero-actions">
        <a href="#flashcards">Start flashcards</a>
        <a href="road-sign-shapes-and-colors-finder.html">Shapes and colors</a>
        <a href="road-signs-practice-test.html#practice">Road signs quiz</a>
        <a href="regulatory-traffic-signs-practice-test.html#practice">Regulatory quiz</a>
      </div>
    </div>
    <aside class="tool-hero-panel flashcard-hero-panel" aria-label="Flashcard preview">
      <div class="panel-status"><span>Free deck</span><strong>{len(records)} visual cards</strong></div>
      <div class="flashcard-mini-stack">
        {''.join(f'<div class="mini-flash-sign" role="img" aria-label="{esc(record["title"])}">{SIGN_SVGS.get(record["image"], "")}</div>' for record in records[:4])}
      </div>
      <p class="panel-source">Best first pass: stop, yield, do not enter, wrong way, one-way, no-turn, keep-right, school, and work-zone signs. No signup needed.</p>
    </aside>
  </div>
</section>
<section class="task-console" aria-label="Flashcard study loop">
  <div class="tool-section-head">
    <span class="eyebrow">Study loop</span>
    <h2>Turn recognition into a driver action</h2>
    <p class="section-intro">Road-sign flashcards are useful only if they lead to decisions. Use each card to name the sign family and the safest legal action.</p>
  </div>
  <div class="task-console-grid">{study_cards}</div>
</section>
<section class="content-section">
  <h2>Regulatory cards learners should not skip</h2>
  <p>Compare STOP by itself with STOP over a red ALL WAY plaque. Both require you to stop; only the added plaque tells you that every approach stops. For signs such as No Right Turn or Do Not Enter, practice naming the restricted movement as well as the sign.</p>
</section>
<section class="content-section">
  <h2>Traffic signs flashcards vs a practice test</h2>
  <p>Use flashcards when the sign still feels slow. Use the practice test when you can name the sign but need to choose the safest driver action under answer-choice pressure. A good loop is flashcard first, image quiz second, then review only the cards you missed.</p>
</section>
<section class="flashcard-tool" id="flashcards" data-road-sign-flashcards>
  <div class="tool-section-head">
    <span class="eyebrow">Interactive deck</span>
    <h2>Study DMV road signs with saved review cards</h2>
    <p class="section-intro">Name the sign and say the driver action before checking the answer. Saved for review keeps the cards you want to revisit on this device.</p>
    <p><a href="dmv-road-signs-cheat-sheet.html#printable-sheet">Open the printable signs and meanings</a></p>
  </div>
  <div data-flashcard-controls hidden>
  <div class="flashcard-controls">
    <label>Sign group <select data-flashcard-filter>{filter_options}</select></label>
    <label>Search cards <input type="search" placeholder="Try stop, yield, merge, school, hospital..." data-flashcard-search></label>
    <button type="button" data-flashcard-reset disabled>Clear saved marks</button>
  </div>
  <dialog class="flashcard-reset-dialog" data-flashcard-reset-dialog aria-labelledby="flashcard-reset-title" aria-describedby="flashcard-reset-copy">
    <h3 id="flashcard-reset-title">Clear all saved marks?</h3>
    <p id="flashcard-reset-copy">This removes Known and Review marks for every sign group in this browser. Quiz scores and the mistake log are not affected.</p>
    <form method="dialog">
      <button value="keep" autofocus>Keep my marks</button>
      <button value="clear">Clear all marks</button>
    </form>
  </dialog>
  <div class="flashcard-status" aria-live="polite">
    <div><span>Card</span><strong data-flashcard-position>1 of {len(records)}</strong></div>
    <div><span>Know</span><strong data-flashcard-known>0</strong></div>
    <div><span>Review</span><strong data-flashcard-review>0</strong></div>
    <div><span>Visible</span><strong data-flashcard-visible>{len(records)}</strong></div>
  </div>
  <div class="flashcard-stage" id="missed-sign-cards">
    <div class="flashcard-missed-summary" data-flashcard-missed-summary hidden>
      <p data-flashcard-missed-note role="status"></p>
      <div><a data-flashcard-missed-return hidden>Retry saved questions from this mode</a><a href="#flashcards">Change sign group</a></div>
    </div>
    <div class="flashcard-missed-summary" id="sheet-selection-cards" data-flashcard-sheet-summary hidden>
      <p data-flashcard-sheet-note></p>
      <a href="dmv-road-signs-cheat-sheet.html#sheet-selection">Back to selected signs on the sheet</a>
    </div>
    {"".join(cards)}
  </div>
  <div class="flashcard-announcement" data-flashcard-announcement role="status"></div>
  <p class="flashcard-empty" data-flashcard-empty hidden>No cards match this filter yet.</p>
  <div class="flashcard-actions">
    <button type="button" data-flashcard-prev>Previous</button>
    <button type="button" data-flashcard-review-button disabled>Review again</button>
    <button type="button" data-flashcard-known-button disabled>I know this</button>
    <button type="button" data-flashcard-next>Next</button>
  </div>
  <p class="flashcard-next-step" data-flashcard-message></p>
  </div>
</section>
<section class="hub-primary">
  <h2>Move from flashcards into practice</h2>
  <div class="hub-action-grid">
    <a class="hub-action" href="road-signs-practice-test.html#practice"><span>Image quiz</span><strong>Road Signs Practice Test</strong><p>Use this after the flashcards feel familiar.</p></a>
    <a class="hub-action" href="regulatory-traffic-signs-practice-test.html#practice"><span>Rules</span><strong>Regulatory Traffic Signs Practice</strong><p>Use this if stop, yield, one way, speed, no entry, or no turn cards still feel slow.</p></a>
    <a class="hub-action" href="road-sign-shapes-and-colors-finder.html"><span>Lookup</span><strong>Shapes and Colors Finder</strong><p>Use this when you remember the color or shape but not the meaning.</p></a>
  </div>
</section>
{render_faq([
  {"q": "Are these official DMV flashcards?", "a": "No. These are original study flashcards from TestDayTools. Use them for practice, then confirm exact wording with your state driver handbook."},
  {"q": "Should I use flashcards before practice tests?", "a": "Flashcards are useful for recognition. After one pass, use the image quiz so you practice choosing the correct driver action under test-style pressure."},
  {"q": "Are traffic signs flashcards enough for a permit test?", "a": "No. Flashcards help with recognition, but permit tests often ask for the driver action. After flashcards, use an image-based road signs practice test and review missed categories."},
  {"q": "What does the flashcard deck save or share?", "a": "Which cards you mark as known or for review is saved in this browser, without an account or sync. Google Analytics may receive which button you pressed, the selected group, and the number of cards shown. That event does not include the particular card or what you typed in Search cards."},
  {"q": "Which signs should I review first?", "a": "Start with regulatory signs such as stop, yield, do not enter, wrong way, one way, speed limit, no U-turn, and no passing because they often map directly to legal driver actions."},
])}
{render_related(["dmv-road-signs-cheat-sheet", "road-signs-practice-test", "regulatory-traffic-signs-practice-test", "road-sign-shapes-and-colors-finder", "dmv-permit-test-requirements-by-state"])}
{render_ad("Future ad")}"""
    return page_shell(
        ROAD_SIGN_FLASHCARDS_PAGE["title"],
        ROAD_SIGN_FLASHCARDS_PAGE["description"],
        f"/{ROAD_SIGN_FLASHCARDS_SLUG}.html",
        body,
        "tool-page flashcard-page",
        page_schema(ROAD_SIGN_FLASHCARDS_PAGE["title"], ROAD_SIGN_FLASHCARDS_PAGE["description"],
                    url_for(f"/{ROAD_SIGN_FLASHCARDS_SLUG}.html"), "LearningResource",
                    resource_type="Flashcards", educational_use="Study"),
        app_src=versioned_script("assets/app.js"),
    )


def render_dmv_daily_question_page():
    records = dmv_daily_question_records()
    cards = []
    for index, record in enumerate(records):
        visual = ""
        prompt_description = ""
        if record.get("image") in SIGN_SVGS:
            art_id = f'{record["id"]}-art'
            prompt_description = f' aria-describedby="{esc(art_id)}"'
            visual = f"""<figure class="daily-question-visual">
  <div class="sign-art" id="{esc(art_id)}" role="img" aria-label="{esc(record["imageAlt"])}">{SIGN_SVGS[record["image"]]}</div>
  <figcaption>Read the image first, then choose the safest meaning or driver action.</figcaption>
</figure>"""
        choices = "".join(
            f'<button type="button" data-daily-choice="{choice_index}">{esc(choice)}</button>'
            for choice_index, choice in enumerate(record.get("choices", []))
        )
        self_check = ""
        if index == 0:
            static_choices = "".join(f"<li>{esc(choice)}</li>" for choice in record["choices"])
            self_check = f"""
  <div data-daily-self-check>
    <ol>{static_choices}</ol>
    <details>
      <summary>Check the answer</summary>
      <p><strong>Answer: {esc(record["choices"][record["answer"]])}</strong><br>{esc(record["explanation"])}</p>
    </details>
  </div>"""
        visual_html = f"  {visual}\n" if visual else ""
        source = record["source"]
        source_link = (
            f'\n  <p data-daily-source hidden><a href="{esc(source["url"])}" target="_blank" rel="noopener noreferrer">{esc(source["label"])}</a></p>'
            if source and source["url"] != record["practice"] else ""
        )
        external = ' target="_blank" rel="noopener noreferrer"' if is_external_url(record["practice"]) else ""
        cards.append(f"""<article class="daily-question-card{" is-active" if index == 0 else ""}" data-daily-card data-state="{esc(record["state"])}" data-state-label="{esc(record["stateLabel"])}" data-category="{esc(record["category"])}" data-answer="{esc(record["answer"])}" data-practice-url="{esc(record["practice"])}" {"hidden" if index else ""}>
  <div class="daily-question-meta">
    <span>{esc(record["stateLabel"])}</span>
    <strong>{esc(record["category"])}</strong>
  </div>
{visual_html}  <h3{prompt_description}>{esc(record["q"])}</h3>
  <div data-daily-interactive hidden><div class="daily-choice-grid">{choices}</div></div>{self_check}
  <p class="daily-question-feedback" data-daily-feedback aria-live="polite"></p>
  <p class="daily-question-explanation" data-daily-explanation hidden>{esc(record["explanation"])}</p>{source_link}
  <a href="{esc(record["practice"])}" data-daily-practice{external}>{esc(record["practiceLabel"])}</a>
</article>""")
    cards_html = "".join(cards)
    state_options = """<option value="all">National mix</option>
<option value="california">California</option>
<option value="new-york">New York</option>
<option value="texas">Texas</option>
<option value="florida">Florida</option>
<option value="illinois">Illinois</option>
<option value="pennsylvania">Pennsylvania</option>
<option value="new-jersey">New Jersey</option>"""
    faq = render_faq([
        {
            "q": "Is the DMV question of the day official?",
            "a": "No. The questions are original TestDayTools study prompts. Use the linked state source and driver handbook for final rules.",
        },
        {
            "q": "Does the daily DMV question repeat?",
            "a": "The page rotates through a small bank of original practice prompts. Use Show another if you want a second question immediately.",
        },
        {
            "q": "Should I use one daily question instead of a practice test?",
            "a": "No. A daily question is a warm-up. Use the state guide, road-sign drill, passing-score calculator, and checklist before test day.",
        },
    ])
    body = f"""<section class="hero tool-hero">
  <div>
    <p class="eyebrow">DMV question of the day</p>
    <h1>DMV permit test question of the day.</h1>
      <p class="lede">Answer one DMV practice question, then use the explanation to open a matching drill or check the rule that applies.</p>
    {render_last_updated(DMV_DAILY_PAGE["lastUpdated"])}
    <div class="hero-actions">
      <a href="#daily-question">Answer a question</a>
      <a href="dmv-permit-test-study-plan.html">Study plan</a>
      <a href="road-signs-practice-test.html">Road signs</a>
      <a href="dmv-permit-test-passing-score-calculator.html">Passing score</a>
      <a href="dmv-test-day-checklist.html">Checklist</a>
    </div>
  </div>
</section>
<section class="trust-strip">
  <div><span>Daily use</span><strong>One quick question</strong></div>
  <div><span>Question bank</span><strong>{len(records)} rotating prompts</strong></div>
  <div><span>Includes</span><strong>Rules and road signs</strong></div>
  <div><span>Updated</span><strong>{esc(DMV_DAILY_PAGE["lastUpdated"])}</strong></div>
</section>
<section class="daily-question-tool tool-block" id="daily-question" data-dmv-daily-question>
  <div class="tool-section-head">
    <span class="eyebrow">Daily warm-up</span>
    <h2>DMV permit-test warm-up</h2>
    <p class="section-intro" data-daily-interactive hidden>Use the national mix for common road signs, or choose your state for local rules and practice.</p>
  </div>
  <div data-daily-interactive hidden>
  <div class="daily-question-controls">
    <label>State focus <select data-daily-state>{state_options}</select></label>
    <div>
      <span data-daily-date>Today&apos;s question</span>
      <strong data-daily-title>National sign warm-up</strong>
      <p data-daily-note>One fast check before a full practice round.</p>
    </div>
    <button type="button" data-daily-next>Show another</button>
  </div>
  </div>
  <div class="daily-question-stage">{cards_html}</div>
</section>
<section class="content-section">
  <h2>How to use a daily DMV question</h2>
  <p>Use the question as a quick readiness signal. If you miss it or need too long, use the linked drill or source to explain the correct decision.</p>
</section>
<section class="content-section">
  <h2>What to do after the question</h2>
  <p>Move from the daily prompt into a real sequence: official source, state practice, road signs, score check, and final checklist. That path is more useful than a one-question streak.</p>
</section>
{faq}
{render_related(["dmv-permit-test-mistake-log", "dmv-permit-test-study-plan", "road-signs-practice-test", "regulatory-traffic-signs-practice-test", "dmv-permit-test-passing-score-calculator", "dmv-test-day-checklist"])}"""
    return page_shell(
        DMV_DAILY_PAGE["title"],
        DMV_DAILY_PAGE["description"],
        f"/{DMV_DAILY_SLUG}.html",
        body,
        "tool-page daily-question-page",
        page_schema(DMV_DAILY_PAGE["title"], DMV_DAILY_PAGE["description"],
                    url_for(f"/{DMV_DAILY_SLUG}.html"), "LearningResource",
                    resource_type="Practice questions", educational_use="Practice"),
    )


def dmv_study_records():
    scores = {item["value"]: item for item in dmv_score_records(include_supplemental=True)}
    records = []
    for route in dmv_workbench_routes():
        state = route["state"]
        score = scores.get(state, {})
        records.append({
            **score,
            "value": state,
            "label": route["label"],
            "agency": route["agency"],
            "rule": score.get("rule") or "Check the requirements for your applicant path.",
            "manualUrl": score.get("manualUrl") or route["source-url"],
            "manualLabel": score.get("manualLabel") or f'{route["agency"]} driver manual',
            "signUrl": route["practice-url"] + "#sign-check",
            "permitUrl": route["practice-url"] + "#practice",
            "studySourcesUrl": f'{route["practice-url"]}#sources' if route["checklist-available"] == "false" else "",
            "checklistUrl": route["checklist-url"],
            "checklistAvailable": route["checklist-available"],
            "checklistLabel": route["checklist-label"],
            "scoreUrl": f"{DMV_SCORE_SLUG}.html?state={state}#score-calculator" if score else "",
        })
    return records


DMV_STUDY_STATE_PLACEHOLDER = '<option value="" disabled hidden>Choose a listed state</option>'


def render_dmv_mistake_log_page():
    records = dmv_study_records()
    default = next((item for item in records if item["value"] == "florida"), records[0] if records else {})
    options = [DMV_STUDY_STATE_PLACEHOLDER]
    for item in records:
        local_case = f'#right-of-way-{item["value"]}' if item["value"] in {"texas", "illinois"} else ""
        options.append(
            f'<option value="{esc(item["value"])}" data-state-label="{esc(item["label"])}" '
            f'data-source-url="{esc(item["manualUrl"])}" data-right-of-way-case="{esc(local_case)}" '
            f'data-study-sources-url="{esc(item["studySourcesUrl"])}" '
            f'data-practice-url="{esc(item["permitUrl"])}" '
            f'data-score-url="{esc(item["scoreUrl"])}" '
            f'data-signs-url="{esc(item["signUrl"])}" data-checklist-url="{esc(item["checklistUrl"])}" '
            f'data-checklist-label="{esc(item["checklistLabel"])}" data-checklist-available="{esc(item["checklistAvailable"])}" '
            f'data-rule="{esc(item["rule"])}" {"selected" if item["value"] == default.get("value") else ""}>{esc(item["label"])}</option>'
        )
    sign_drills = {
        "wrong-way-entry": ("Practice entry-control signs", "regulatory-traffic-signs-practice-test", "Prohibited entry signs"),
        "one-way-lane-direction": ("Practice direction signs", "regulatory-traffic-signs-practice-test", "Lane and direction signs"),
        "school-pedestrian-crossing": ("Practice crossing signs", ROAD_SIGN_PICTURE_SLUG, "School and pedestrian signs"),
    }
    topic_review = {
        key: (label, f"{slug}.html?focus={quote(focus)}#practice")
        for key, (label, slug, focus) in sign_drills.items()
    }
    topic_review["speed-advisory-speed"] = ("Compare posted and advisory speeds", "#speed-sign-decision")
    topic_options = [
        ("wrong-way-entry", "Wrong-way entry"),
        ("one-way-lane-direction", "One-way or lane direction"),
        ("right-of-way", "Right-of-way rules"),
        ("school-pedestrian-crossing", "School or pedestrian crossing"),
        ("speed-advisory-speed", "Speed limit or advisory speed"),
        ("course-exam-permit", "Course, exam, or permit step"),
        ("documents-appointment", "Documents or appointment confusion"),
        ("score", "Passing score or miss limit"),
        ("other", "Other missed topic"),
    ]
    topics = "".join(
        f'<option value="{esc(value)}" data-review-href="{esc(topic_review[value][1])}" data-review-label="{esc(topic_review[value][0])}">{esc(label)}</option>'
        if value in topic_review else f'<option value="{esc(value)}">{esc(label)}</option>'
        for value, label in topic_options
    )
    body = f"""<section class="hero tool-hero">
  <div>
    <p class="eyebrow">DMV mistake log</p>
    <h1>DMV permit test mistake log.</h1>
    <p class="lede">Save missed permit-test questions by state and weak area, then turn the list into a focused review path instead of repeating random questions.</p>
    {render_last_updated()}
    <div class="hero-actions">
      <a href="#mistake-log">Open log</a>
      <a href="dmv-permit-test-question-of-the-day.html">Daily question</a>
      <a href="dmv-permit-test-study-plan.html">Study plan</a>
      <a href="road-signs-practice-test.html">Road signs</a>
      <a href="dmv-permit-test-passing-score-calculator.html">Passing score</a>
      <a href="dmv-test-day-checklist.html">Checklist</a>
    </div>
  </div>
</section>
<section class="trust-strip">
  <div><span>Storage</span><strong>Saved in this browser</strong></div>
  <div><span>Coverage</span><strong>{len(records)} state paths</strong></div>
  <div><span>Use after</span><strong>Practice or daily question</strong></div>
  <div><span>Updated</span><strong>{esc(SITE["lastUpdated"])}</strong></div>
</section>
<section class="mistake-log-tool tool-block" id="mistake-log" data-dmv-mistake-log>
  <div class="tool-section-head">
    <span class="eyebrow">Weak-area tracker</span>
    <h2>Review missed questions</h2>
    <p class="section-intro">Road sign quizzes save missed questions in this browser. Add your own notes below for rules or situations you want to remember.</p>
  </div>
  {sign_review_index()}
  <section class="sign-review" data-sign-review hidden aria-label="Road sign review"></section>
  <h3>My notes</h3>
  <div class="mistake-log-grid">
    <form class="mistake-log-form" data-mistake-form>
      <label>State <select data-mistake-state>{''.join(options)}</select></label>
      {render_dmv_comparison_alternative(records)}
      <div data-dmv-state-details>
        <label>Weak area <select data-mistake-topic>{topics}</select></label>
        <label>Missed question or cue <input type="text" data-mistake-prompt placeholder="Example: Wrong Way sign, one-way arrow, advisory speed, permit appointment..."></label>
        <label>Correct rule or fix <textarea data-mistake-fix rows="4" placeholder="Write the rule, sign meaning, or habit to remember next time."></textarea></label>
        <div class="mistake-log-buttons">
          <button type="submit">Save mistake</button>
          <button type="button" data-mistake-copy>Copy review plan</button>
        </div>
        <p data-mistake-save-status role="status" hidden>Browser storage is unavailable. Copy your review plan before leaving this page.</p>
      </div>
    </form>
    <aside class="mistake-log-summary" data-dmv-state-details>
      <article><span data-mistake-total-label>Personal notes</span><strong data-mistake-total>0</strong><p>Keep the list short and current.</p></article>
      <article><span data-mistake-top-label>Top {esc(default.get("label", "Florida"))} weak area</span><strong data-mistake-top-topic>None yet</strong><p data-mistake-next>Save a mistake to get a next action.</p></article>
      <article><span>Selected state</span><strong data-mistake-state-label>{esc(default.get("label", "Florida"))}</strong><p data-mistake-rule>{esc(default.get("rule", "Confirm with official source"))}</p></article>
      <div class="mistake-log-actions">
        <a href="{esc(default.get("manualUrl", "#"))}" target="_blank" rel="noopener" data-mistake-source>Official source</a>
        <a href="{esc(default["permitUrl"])}" data-mistake-practice>Review Florida rules</a>
        <a href="{esc(default.get("signUrl", "road-signs-practice-test.html"))}" data-mistake-signs>Road sign self-check</a>
        <a href="dmv-permit-test-study-plan.html?state=florida#study-plan" data-mistake-plan>Study plan</a>
        <a href="{esc(default.get("checklistUrl", "dmv-test-day-checklist.html"))}" data-mistake-checklist>Checklist</a>
      </div>
    </aside>
  </div>
  <div class="mistake-log-list" data-mistake-list>
    <p>No personal notes yet. Add a note above to remember a rule.</p>
  </div>
</section>
<section class="content-section">
  <h2>How to use a DMV mistake log</h2>
  <p>After each short practice round, save only the questions that show a repeatable weak area: wrong-way entry, one-way or lane direction, right-of-way, crossing signs, speed/advisory speed, documents, or score margin. Then practice the weakest area before taking another full round.</p>
</section>
<section class="content-section">
  <h2>What to review first</h2>
  <p>If the missed item is a sign-control problem, use the road-sign page and review the visual cue that caused the miss. If it is a rule, retake state practice. If it is a documents or appointment issue, open the checklist and official source before test day.</p>
</section>
<section class="card-group">
  <h2>Turn common misses into the next drill</h2>
  <p class="section-intro">Use the log as a routing tool. The point is to stop repeating full quizzes when one specific confusion is doing the damage.</p>
  <div class="card-grid">
    <article class="info-card"><span>Wrong-way entry</span><h3>Review red entry-control signs</h3><p>Do Not Enter tells you not to enter. Wrong Way tells you a movement has already put you against traffic. Practice choosing the correct action for each.</p><a class="info-card-link" href="{esc(topic_review['wrong-way-entry'][1])}">Entry-control drill</a></article>
    <article class="info-card"><span>One-way or lane direction</span><h3>Separate road direction from lane movement</h3><p>One Way controls the road. Lane arrows control what your lane can do. Save these misses together so the next drill focuses on arrows and permitted turns.</p><a class="info-card-link" href="{esc(topic_review['one-way-lane-direction'][1])}">Direction drill</a></article>
    <article class="info-card"><span>Right-of-way</span><h3>Move from sign cue to driver order</h3><p>If the miss is about who goes first, the next drill should be state practice, not another sign-only round.</p><a class="info-card-link" href="dmv-practice.html#state-paths">State practice</a></article>
    <article class="info-card"><span>Course, exam, permit</span><h3>Map the process before the visit</h3><p>If the miss is about TLSAE, the Class E exam, online testing, documents, or first issuance, switch from practice questions to the process map.</p><a class="info-card-link" href="florida-class-e-knowledge-exam-tlsae.html">Florida Class E map</a></article>
    <article class="info-card"><span>Documents or appointment</span><h3>Use official documents before scheduling</h3><p>A high practice score does not solve identity, Social Security number, address, parent forms, fees, appointment, or local service-center steps.</p><a class="info-card-link" href="dmv-test-day-checklist.html#dmv-checklist">Checklist</a></article>
  </div>
</section>
<section class="content-section" id="speed-sign-decision" aria-labelledby="speed-sign-decision-heading">
  <h2 id="speed-sign-decision-heading">Same number, different speed decision</h2>
  <p>Two drivers see 35. One sees a white rectangle reading <strong>SPEED LIMIT 35</strong>. The other sees a yellow <strong>35 MPH</strong> plaque under a curve warning. Which sign sets the posted legal limit, and when should the second driver slow down?</p>
  <details>
    <summary>Check the decision</summary>
    <p>The white sign sets the posted maximum for that segment, not a speed you must reach. The yellow plaque advises a speed for the curve ahead; it does not replace the posted limit. Slow before entering the curve, and go slower than the advice if rain, traction, or visibility calls for it.</p>
    <p><strong>Check yourself:</strong> If the same curve has both a posted limit and a lower advisory speed, do not use the higher number as your target for the curve.</p>
  </details>
  <p>FHWA sign references: <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2br1.pdf">R2-1 speed limit sign</a> and <a href="https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/Chapter2cr1.pdf">W13-1P advisory speed plaque</a>.</p>
  <p>{speed_sign_comparison_link()}</p>
</section>
<section class="content-section" id="right-of-way-texas" aria-labelledby="right-of-way-texas-heading">
  <h2 id="right-of-way-texas-heading">Texas: a two-lane road meets a divided highway</h2>
  <p>You're on a two-lane road. There is no signal, stop sign, or yield sign where it meets a divided highway. A vehicle on the highway is close enough that entering would cut it off. Can you cross because there is no sign?</p>
  <details>
    <summary>Check the decision</summary>
    <p><strong>No. Stop and yield to the highway vehicle.</strong> The absence of a sign does not give the narrower road priority. Wait until you can enter or cross without interfering with traffic on the highway. If there is a traffic-control device, follow it instead of assuming this example applies.</p>
  </details>
  <p><a href="https://statutes.capitol.texas.gov/?artSec=545.151&amp;chapter=TN.545&amp;code=TN&amp;tab=1">Texas Transportation Code &sect;545.151</a> &middot; <a href="https://www.dps.texas.gov/Internetforms/Forms/DL-7.pdf">Texas Driver Handbook, Chapter 4</a></p>
</section>
<section class="content-section" id="right-of-way-illinois" aria-labelledby="right-of-way-illinois-heading">
  <h2 id="right-of-way-illinois-heading">Illinois: two vehicles arrive at about the same time</h2>
  <p>You and another driver approach from different roads at about the same time. Neither road has priority and there are no traffic controls. The other driver is to your right. Who yields?</p>
  <details>
    <summary>Check the decision</summary>
    <p><strong>You yield to the driver on your right.</strong> That is the tie rule in this example. Do not treat it as a universal rule for every intersection: a through highway or traffic-control device can change the answer. Even when it is your turn, enter only when the way is clear.</p>
  </details>
  <p><a href="https://www.ilga.gov/documents/legislation/ilcs/documents/062500050K11-901.htm">Illinois Vehicle Code &sect;11-901</a> &middot; <a href="https://www.ilsos.gov/content/dam/publications/pdf_publications/dsd_a112.pdf#page=29">Illinois Rules of the Road, Right of Way</a></p>
</section>
{render_related(["florida-class-e-knowledge-exam-tlsae", "florida-dmv-permit-documents-checklist", "florida-dmv-permit-practice-test", "florida-dmv-road-signs-practice", "dmv-permit-test-question-of-the-day", "dmv-permit-test-study-plan", "dmv-permit-test-passing-score-calculator", "dmv-test-day-checklist", "road-signs-practice-test", "dmv-road-sign-flashcards"])}"""
    return page_shell(
        DMV_MISTAKE_LOG_PAGE["title"],
        DMV_MISTAKE_LOG_PAGE["description"],
        f"/{DMV_MISTAKE_LOG_SLUG}.html",
        body,
        "tool-page mistake-log-page",
        page_schema(DMV_MISTAKE_LOG_PAGE["title"], DMV_MISTAKE_LOG_PAGE["description"],
                    url_for(f"/{DMV_MISTAKE_LOG_SLUG}.html"), "LearningResource",
                    resource_type="Mistake log", educational_use="Review"),
    )


def render_dmv_study_plan_page():
    records = dmv_study_records()
    if not records:
        return page_shell(
            DMV_STUDY_PLAN_PAGE["title"],
            DMV_STUDY_PLAN_PAGE["description"],
            f"/{DMV_STUDY_PLAN_SLUG}.html",
            "<section class=\"content-section\"><h1>DMV permit test study plan</h1><p>State data is not available yet.</p></section>",
            "tool-page study-plan-page",
        )
    default = next((item for item in records if item["value"] == "florida"), records[0])
    baseline_href = "road-signs-practice-test.html?mode=road-signs-starter#practice"
    options = DMV_STUDY_STATE_PLACEHOLDER + "".join(
        f'<option value="{esc(item["value"])}" '
        f'data-state="{esc(item["label"])}" '
        f'data-agency="{esc(item["agency"])}" '
        f'data-rule="{esc(item["rule"])}" '
        f'data-sign-total="{esc(item.get("sectionQuestions", ""))}" '
        f'data-sign-correct="{esc(item.get("sectionCorrect", ""))}" '
        f'data-sign-included="{str(item.get("sectionIncluded", False)).lower()}" '
        f'data-source-url="{esc(item["manualUrl"])}" '
        f'data-study-sources-url="{esc(item["studySourcesUrl"])}" '
        f'data-practice-url="{esc(item["permitUrl"])}" '
        f'data-signs-url="{esc(item["signUrl"])}" '
        f'data-checklist-url="{esc(item["checklistUrl"])}" '
        f'data-checklist-label="{esc(item["checklistLabel"])}" data-checklist-available="{esc(item["checklistAvailable"])}" '
        f'data-score-url="{esc(item["scoreUrl"])}" '
        f'{"selected" if item["value"] == default["value"] else ""}>{esc(item["label"])}</option>'
        for item in records
    )
    source_links = "".join(
        f'<li><a href="{esc(item["manualUrl"])}" target="_blank" rel="noopener">{esc(item["label"])}: {esc(item["manualLabel"])}</a></li>'
        for item in records
    )
    state_rows = "".join(
        f"""<tr data-score-row data-state-name="{esc((item["label"] + " " + item["agency"] + " " + item["rule"]).lower())}">
  <th scope="row">{esc(item["label"])}</th>
  <td>{esc(item["rule"])}</td>
  <td><a href="{esc(item["permitUrl"])}">Review rules</a></td>
  <td><a href="{esc(item["signUrl"])}">Review signs</a></td>
  <td><a href="{esc(item["checklistUrl"])}">{esc(item["checklistLabel"])}</a></td>
</tr>"""
        for item in records
    )
    faq = render_faq([
        {
            "q": "How long should I study for the DMV permit test?",
            "a": "It depends on your current score and state rules. With three days, take a short baseline, repair one weak area, then retest and check documents. With 14 or 21 days, add a delayed review before retesting.",
        },
        {
            "q": "What should I study first for the DMV permit test?",
            "a": "Check the official appointment and document requirements on day one, then use a short baseline to find a weak area. Check the visit details again on the final study day.",
        },
        {
            "q": "Is this an official DMV study plan?",
            "a": "No. It is an independent planning tool from TestDayTools. Use the linked DMV, DPS, MVC, PennDOT, FLHSMV, or Secretary of State source for final rules.",
        },
    ])
    body = f"""<section class="hero tool-hero">
  <div>
    <p class="eyebrow">DMV study plan builder</p>
    <h1>DMV permit test study plan by state.</h1>
    <p class="lede">Choose your state, days left, and weakest area to build a DMV permit-test plan. Use your state's official sources and permit steps alongside the practice available here.</p>
    {render_last_updated(DMV_STUDY_PLAN_PAGE["lastUpdated"])}
    <div class="hero-actions">
      <a href="#study-plan">Build plan</a>
      <a href="dmv-permit-test-requirements-by-state.html">Requirements</a>
      <a href="dmv-permit-test-passing-score-calculator.html">Passing score</a>
      <a href="road-signs-practice-test.html">Road signs</a>
      <a href="dmv-test-day-checklist.html">Checklist</a>
    </div>
  </div>
</section>
<section class="trust-strip">
  <div><span>Planner</span><strong>3 to 21 days</strong></div>
  <div><span>Coverage</span><strong>{len(records)} state paths</strong></div>
  <div><span>Best use</span><strong>What to do next</strong></div>
  <div><span>Updated</span><strong>{esc(DMV_STUDY_PLAN_PAGE["lastUpdated"])}</strong></div>
</section>
<section class="study-plan-tool tool-block" id="study-plan" data-dmv-study-plan data-study-baseline-href="{esc(baseline_href)}">
  <div class="tool-section-head">
    <span class="eyebrow">Plan builder</span>
    <h2>Build your DMV study plan</h2>
    <p class="section-intro">Use this as a study sequence, not an official guarantee. The official state source should control final requirements and wording.</p>
  </div>
  <div class="study-plan-controls">
    <label>State <select data-study-state>{options}</select></label>
    <label>Study days available <select data-study-days>
      <option value="3">3 days</option>
      <option value="7" selected>7 days</option>
      <option value="14">14 days</option>
      <option value="21">21 days</option>
    </select></label>
    <label>Weakest area <select data-study-weak>
      <option value="mixed">Not sure yet</option>
      <option value="road-signs">Road signs</option>
      <option value="rules">Rules and right-of-way</option>
      <option value="score">Passing score confidence</option>
      <option value="documents">Documents and test-day logistics</option>
    </select></label>
  </div>
  {render_dmv_comparison_alternative(records)}
  {sign_review_index()}
  <section class="sign-review" data-sign-review hidden aria-label="Road sign review"></section>
  <div class="study-plan-summary" data-dmv-state-details>
    <article><span data-study-agency>{esc(default["agency"])}</span><strong data-study-rule>{esc(default["rule"])}</strong><p>Confirm exact wording with the official state source.</p></article>
    <article><span>10-sign baseline</span><strong data-study-baseline>Ready to start</strong><p data-study-baseline-note>Compare the same 10 questions over time. This is a practice score.</p></article>
    <article><span>Review focus</span><strong data-study-focus-label>Choose from your misses</strong><p data-study-reason>Use your practice results to choose what to review next.</p></article>
    <article><span>Final checkpoint</span><strong data-study-checkpoint>Day 7: final checklist</strong><p>Recheck visit details on the last study day.</p></article>
  </div>
  <div class="study-plan-actions" data-dmv-state-details>
    <a href="{esc(default["manualUrl"])}" target="_blank" rel="noopener" data-study-source>Official source</a>
    <a href="{esc(default["signUrl"])}#practice" data-study-practice>State rules</a>
    <a href="{ROAD_SIGN_PICTURE_SLUG}.html#practice" data-study-signs>Road signs</a>
    <a href="{esc(default["checklistUrl"])}" data-study-checklist>Checklist</a>
    <a href="{esc(default["scoreUrl"])}" data-study-score>Passing score</a>
  </div>
  <ol class="study-plan-list" data-study-plan-list data-dmv-state-details>
    <li><strong>Day 1: Check logistics and take a baseline.</strong><span>Confirm appointment and document requirements, then write down one mistake from a short sign round.</span><a href="{esc(baseline_href)}">Start 10 sign questions</a></li>
    <li><strong>Days 2-4: Repair one weak area.</strong><span>Explain what the sign or rule means, then re-answer the question without notes.</span></li>
    <li><strong>Days 5-6: Recheck the score.</strong><span>Repeat the same 10 signs to check recall. Keep that score separate from any full exam.</span><div class="study-plan-actions"><a href="{esc(baseline_href)}">Repeat the 10-sign baseline</a><a href="{esc(default["scoreUrl"])}">Compare with state rule</a></div></li>
    <li><strong>Day 7: Close the remaining gaps.</strong><span>Review remaining missed items and recheck documents, appointment and arrival details.</span></li>
  </ol>
</section>
<section class="content-section">
  <h2>Worked example: seven days with confusing signs</h2>
  <p>Suppose your first sign round is 6 of 10 and two misses are Merge and Lane Ends. Write down what changes in each picture and explain whether your lane disappears. Compare the signs, then come back the next day and answer again without labels. If you still hesitate, keep that pair on the review list.</p>
  <p>Later in the week, compare your new score on the same 10-question set with the original 6 of 10. Keep that comparison separate from your state's knowledge-test rule: a short sign round cannot tell you whether you meet the full test requirements.</p>
  <a href="road-sign-learning-loop.html?concept=merge-lane-ends#learning-loop">Practice Merge vs. Lane Ends</a>
</section>
<section class="source-matrix requirements-table" id="state-study-links" data-state-filter-scope>
  <div class="section-head-row">
    <div>
      <span class="eyebrow">State paths</span>
      <h3>Study-plan links by state</h3>
    </div>
    <div class="state-filter compact-filter">
      <label for="study-state-filter">Filter table</label>
      <input id="study-state-filter" type="search" placeholder="Type Florida, New York, 80%..." data-state-filter>
    </div>
  </div>
  <div class="source-matrix-scroll">
    <table>
      <thead><tr><th>State</th><th>Passing rule</th><th>State rules</th><th>Road signs</th><th>Permit steps or checklist</th></tr></thead>
      <tbody>{state_rows}</tbody>
    </table>
  </div>
  <p class="state-filter-empty" data-state-empty hidden>No matching state plan yet.</p>
</section>
<section class="sources">
  <h2>Official state sources</h2>
  <ul>{source_links}</ul>
</section>
{faq}
{render_related(["florida-class-e-knowledge-exam-tlsae", "florida-dmv-permit-documents-checklist", "florida-dmv-permit-practice-test", "florida-dmv-road-signs-practice", "dmv-permit-test-mistake-log", "dmv-permit-test-question-of-the-day", "dmv-permit-test-passing-score-calculator", "dmv-permit-test-requirements-by-state", "dmv-road-sign-flashcards", "road-signs-practice-test", "dmv-test-day-checklist"])}"""
    return page_shell(
        DMV_STUDY_PLAN_PAGE["title"],
        DMV_STUDY_PLAN_PAGE["description"],
        f"/{DMV_STUDY_PLAN_SLUG}.html",
        body,
        "tool-page study-plan-page",
        page_schema(DMV_STUDY_PLAN_PAGE["title"], DMV_STUDY_PLAN_PAGE["description"],
                    url_for(f"/{DMV_STUDY_PLAN_SLUG}.html"), "LearningResource",
                    resource_type="Study plan", educational_use="Test preparation"),
    )


def render_dmv_comparison_alternative(records):
    available = {item["value"] for item in records}
    guides = "".join(
        f'<template data-dmv-state-guide="{esc(route["state"])}" '
        f'data-label="{esc(route["label"])}" data-permit-steps-url="{esc(route["checklist-url"])}"></template>'
        for route in dmv_workbench_routes() if route["state"] not in available
    )
    guides = f"\n    {guides}" if guides else ""
    return f'''<section class="dmv-source-card" data-dmv-state-alternative hidden>
    <h3>State not listed in this tool</h3>
    <p>Use your state's permit steps instead of applying another state's rules.</p>
    <p><a href="dmv-practice.html#state-paths" data-dmv-state-guide-link>Browse state permit guides</a></p>{guides}
  </section>'''


def render_dmv_requirements_finder(records):
    if not records:
        return ""
    options = "".join(
        f'<option value="{esc(item["value"])}" '
        f'data-agency="{esc(item["agency"])}" '
        f'data-format="{esc(item["format"])}" '
        f'data-format-text="{esc(item["formatText"])}" '
        f'data-pass="{esc(item["passRule"])}" '
        f'data-pass-text="{esc(item["passText"])}" '
        f'data-source="{esc(item["source"])}" '
        f'data-source-url="{esc(item["manualUrl"])}" '
        f'data-source-label="{esc(item["manualLabel"])}" '
        f'data-documents="{esc(item["documents"])}" '
        f'data-focus="{esc(item["focus"])}" '
        f'data-practice-target="{esc(item["practiceTarget"])}" '
        f'data-mixed-practice-url="{esc(item["mixedPracticeUrl"])}" '
        f'data-sign-url="{esc(item["signUrl"])}" '
        f'data-checklist-url="{esc(item["checklistUrl"])}" '
        f'data-score-url="{esc(item["scoreUrl"])}">{esc(item["label"])}</option>'
        for item in records
    )
    rows = []
    for item in records:
        next_links = ""
        if item["mixedPracticeUrl"]:
            next_links = f'<a href="{esc(item["mixedPracticeUrl"])}" data-dmv-state-link data-dmv-state="{esc(item["label"])}" data-dmv-path="practice">Mixed practice</a> '
        next_links += f'<a href="{esc(item["signUrl"])}" data-dmv-state-link data-dmv-state="{esc(item["label"])}" data-dmv-path="road_signs">Road signs</a>'
        next_links += f' <a href="{esc(item["checklistUrl"])}" data-dmv-state-link data-dmv-state="{esc(item["label"])}" data-dmv-path="checklist">Permit steps</a>'
        next_links += f' <a href="{esc(item["scoreUrl"])}" data-dmv-state-link data-dmv-state="{esc(item["label"])}" data-dmv-path="score">Score check</a>'
        rows.append(f"""<tr data-requirements-row data-state-name="{esc((item["label"] + " " + item["agency"] + " " + item["format"] + " " + item["passRule"]).lower())}">
  <th scope="row">{esc(item["label"])}</th>
  <td>{esc(item["agency"])}</td>
  <td><a href="{esc(item["manualUrl"])}" target="_blank" rel="noopener">{esc(item["manualLabel"])}</a></td>
  <td><strong>{esc(item["format"])}</strong><span>{esc(item["formatText"])}</span></td>
  <td><strong>{esc(item["passRule"])}</strong><span>{esc(item["passText"])}</span></td>
  <td>{next_links}</td>
</tr>""")
    default = records[0]
    return f"""<section class="requirements-finder tool-block" id="requirements-finder" data-dmv-requirements>
  <div class="tool-section-head">
    <span class="eyebrow">Requirements finder</span>
    <h2>Choose a state and see the permit-test path</h2>
    <p class="section-intro">Use this as a fast planning map: official source first, then test format, passing rule, documents, signs, and practice links. Final rules always come from the state agency.</p>
  </div>
  <p data-requirements-fallback><a href="#compare-states">Compare published state rules</a></p>
  <div class="requirements-grid" data-requirements-interactive hidden>
    <aside class="requirements-control">
      <label>Choose state <select data-requirements-state><option value="" disabled hidden>Choose a listed state</option>{options}</select></label>
      <div class="dmv-source-card" data-dmv-state-details>
        <span data-requirements-agency>{esc(default["agency"])}</span>
        <strong data-requirements-state-title>{esc(default["label"])} permit-test requirements</strong>
        <p data-requirements-focus>{esc(default["focus"])}</p>
      </div>
      <div class="requirements-actions" data-dmv-state-details>
        <a href="{esc(default["manualUrl"])}" target="_blank" rel="noopener" data-requirements-source>Official source</a>
        <a href="{esc(default["mixedPracticeUrl"])}" data-requirements-practice{' hidden' if not default["mixedPracticeUrl"] else ''}>Mixed practice</a>
        <a href="{esc(default["signUrl"])}" data-requirements-signs>Road signs</a>
        <a href="{esc(default["checklistUrl"])}" data-requirements-checklist>Permit steps</a>
        <a href="{esc(default["scoreUrl"])}" data-requirements-score>Score check</a>
      </div>
    </aside>
    <div class="requirements-snapshot" data-dmv-state-details>
      <article><span>Test format</span><strong data-requirements-format>{esc(default["format"])}</strong><p data-requirements-format-note>{esc(default["formatText"])}</p></article>
      <article><span>Passing rule</span><strong data-requirements-pass>{esc(default["passRule"])}</strong><p data-requirements-pass-note>{esc(default["passText"])}</p></article>
      <article><span>Site practice benchmark</span><strong data-requirements-target>{esc(default["practiceTarget"])}</strong><p>Road-sign scores are separate from a full mixed set and do not establish an official passing result.</p></article>
      <article><span>Documents</span><strong>Verify before visiting</strong><p data-requirements-documents>{esc(default["documents"])}</p></article>
    </div>
    {render_dmv_comparison_alternative(records)}
  </div>
  <div class="source-matrix requirements-table" id="compare-states" data-state-filter-scope>
    <div class="section-head-row">
      <div>
        <span class="eyebrow">Compare states</span>
        <h3>Permit test format, passing rule, and official source</h3>
      </div>
      <div class="state-filter compact-filter" data-requirements-interactive hidden>
        <label for="requirements-filter">Filter table</label>
        <input id="requirements-filter" type="search" placeholder="Type Florida, 50 questions, 80%..." data-requirements-filter data-state-filter>
      </div>
    </div>
    <div class="source-matrix-scroll">
      <table>
        <thead><tr><th>State</th><th>Agency</th><th>Official source</th><th>Format</th><th>Passing rule</th><th>Next step</th></tr></thead>
        <tbody>{"".join(rows)}</tbody>
      </table>
    </div>
    <p class="state-filter-empty" data-state-empty hidden>No matching state or requirement yet.</p>
  </div>
</section>"""


def render_dmv_requirements_page():
    records = dmv_requirements_page_records()
    source_links = "".join(
        f'<li><a href="{esc(item["manualUrl"])}" target="_blank" rel="noopener">{esc(item["label"])}: {esc(item["manualLabel"])}</a></li>'
        + (
            f'<li><a href="{esc(item["ruleReferenceUrl"])}" target="_blank" rel="noopener">{esc(item["label"])}: {esc(item["ruleReferenceLabel"])}</a></li>'
            if item.get("ruleReferenceUrl") else ""
        )
        for item in records
    )
    faq = render_faq([
        {
            "q": "Are these DMV permit-test requirements official?",
            "a": "No. This is an independent planning tool. Use the linked DMV, DPS, MVC, PennDOT, FLHSMV, or Secretary of State source for final requirements.",
        },
        {
            "q": "Why do some states show a practice target instead of an official score?",
            "a": "The site keeps the practice target separate from official rules. A practice target helps you decide whether to study more, while the agency source controls the real test requirement.",
        },
        {
            "q": "What should I do after checking my state requirements?",
            "a": "Open the official source for the full exam scope. Use the mixed practice if it is offered for your state, or use the sign drill just for sign recognition. Then confirm documents, appointment, fees, and retake rules.",
        },
    ])
    body = f"""<section class="hero tool-hero">
  <div>
    <p class="eyebrow">DMV requirements by state</p>
    <h1>DMV permit test requirements by state.</h1>
    <p class="lede">Compare official-source links, test format, passing rule, document reminders, road-sign practice, and state checklist paths before permit-test day.</p>
    {render_last_updated(DMV_REQUIREMENTS_PAGE["lastUpdated"])}
    <div class="hero-actions">
      <a href="#requirements-finder">Choose state</a>
      <a href="#compare-states">Compare table</a>
      <a href="dmv-permit-test-study-plan.html">Study plan</a>
      <a href="dmv-permit-test-passing-score-calculator.html">Passing score</a>
      <a href="dmv-test-day-checklist.html">Document checklist</a>
      <a href="road-signs-practice-test.html">Road signs</a>
    </div>
  </div>
</section>
<section class="trust-strip">
  <div><span>Coverage</span><strong>{len(records)} state paths</strong></div>
  <div><span>Source priority</span><strong>Official agency links</strong></div>
  <div><span>Use case</span><strong>Format, pass rule, documents</strong></div>
  <div><span>Updated</span><strong>{esc(DMV_REQUIREMENTS_PAGE["lastUpdated"])}</strong></div>
</section>
{render_dmv_requirements_finder(records)}
<section class="content-section">
  <h2>How to use this before a DMV permit test</h2>
  <p>Start with the state selector, open the official source, then use the practice and checklist links as supporting tools. If the official source and this page ever differ, the official source wins.</p>
</section>
<section class="content-section">
  <h2>Which section should you study next?</h2>
  <ul>
    <li><strong>Georgia:</strong> A practice result of 16/20 in rules and 14/20 in signs is short on signs. Review signs rather than relying on the combined 30/40.</li>
    <li><strong>Virginia:</strong> A practice result of 9/10 in signs is short even if you got all the general questions right in a separate drill. Review the missed sign before the general section.</li>
    <li><strong>Arizona and Ohio:</strong> A 75% score meets the Ohio knowledge cutoff in a 40-question round but falls short of Arizona's 80% cutoff. Use the rule for the test you are actually taking.</li>
  </ul>
</section>
<section class="sources">
  <h2>Official state sources</h2>
  <ul>{source_links}</ul>
</section>
{faq}
{render_related(["florida-class-e-knowledge-exam-tlsae", "florida-dmv-permit-documents-checklist", "florida-dmv-permit-practice-test", "florida-dmv-road-signs-practice", "dmv-permit-test-mistake-log", "dmv-permit-test-question-of-the-day", "dmv-permit-test-study-plan", "dmv-permit-test-passing-score-calculator", "dmv-test-day-checklist", "road-signs-practice-test", "regulatory-traffic-signs-practice-test"])}"""
    return page_shell(
        DMV_REQUIREMENTS_PAGE["title"],
        DMV_REQUIREMENTS_PAGE["description"],
        f"/{DMV_REQUIREMENTS_SLUG}.html",
        body,
        "tool-page requirements-page",
    )


def render_dmv_score_calculator(records):
    if not records:
        return ""
    options = "".join(
        f'<option value="{esc(item["value"])}" '
        f'data-state="{esc(item["label"])}" '
        f'data-agency="{esc(item["agency"])}" '
        f'data-questions="{esc(item["questions"])}" '
        f'data-minimum-questions="{esc(item["minimumQuestions"])}" '
        f'data-correct="{esc(item["correct"])}" '
        f'data-percent="{esc(item["percent"])}" '
        f'data-section-questions="{esc(item["sectionQuestions"])}" '
        f'data-section-correct="{esc(item["sectionCorrect"])}" '
        f'data-section-included="{str(item["sectionIncluded"]).lower()}" '
        f'data-primary-score-label="{esc(item["primaryScoreLabel"])}" '
        f'data-primary-total-label="{esc(item["primaryTotalLabel"])}" '
        f'data-rule="{esc(item["rule"])}" '
        f'data-miss="{esc(item["miss"])}" '
        f'data-note="{esc(item["scoreNote"])}" '
        f'data-source-url="{esc(item["scoreRuleUrl"])}" '
        f'data-source-label="{esc(item["scoreRuleLabel"])}" '
        f'data-sign-url="{esc(item["signUrl"])}" '
        f'data-primary-topic="{esc(item["primaryTopic"])}" '
        f'data-official-practice-url="{esc(item["officialPracticeUrl"])}" '
        f'data-practice-url="{esc(item["signUrl"])}" '
        f'data-checklist-url="{esc(item["testDayUrl"])}" '
        f'data-test-day-label="{esc(item["testDayLabel"])}" '
        f'data-test-day-is-permit-guide="{str(item["testDayIsPermitGuide"]).lower()}">{esc(item["label"])}</option>'
        for item in records
    )
    default = records[0]
    return f"""<section class="score-calculator tool-block" id="score-calculator" data-dmv-score-calculator>
  <div class="tool-section-head">
    <span class="eyebrow">Score calculator</span>
    <h2>How many questions can you miss on the DMV permit test?</h2>
    <p class="section-intro">A state's passing percentage, test length and any extra sign requirement determine how many answers you can miss.</p>
  </div>
  <div class="score-manual" data-score-fallback>
    <h3>Find the pass rule without the calculator</h3>
    <p>Use the <a href="#score-table">state table</a>. If the state gives a percentage but no fixed count, <a href="#score-manual-math">see a worked miss-limit example</a>.</p>
  </div>
  <div class="score-grid" data-score-interactive hidden>
    <aside class="score-control">
      <label>Choose state <select data-score-state><option value="" disabled hidden>Choose a listed state</option>{options}</select></label>
      <div class="score-official" data-dmv-state-details>
        <span data-score-agency>{esc(default["agency"])}</span>
        <strong data-score-rule>{esc(default["rule"])}</strong>
        <p data-score-note>{esc(default["scoreNote"])}</p>
      </div>
      <div class="score-actions" data-dmv-state-details>
        <a href="{esc(default["scoreRuleUrl"])}" target="_blank" rel="noopener" data-score-source>Official source</a>
        <a href="{esc(default["signUrl"])}" data-score-practice>Road-sign practice</a>
        <a href="{esc(default["testDayUrl"])}" data-score-checklist>{esc(default["testDayLabel"])}</a>
      </div>
    </aside>
    <form class="score-panel" data-dmv-state-details novalidate>
      <div class="score-stat-row">
        <article><span data-score-length-label>Official length</span><strong data-score-questions>{esc(default["questions"] or "Use source")}</strong><p data-score-length-note>Questions on the state knowledge test when the source gives a fixed number.</p></article>
        <article><span>Need correct</span><strong data-score-correct>{esc(default["correct"] or default["rule"])}</strong><p>Minimum correct answers or percentage rule.</p></article>
        <article><span>Can miss</span><strong data-score-miss>{esc(default["miss"])}</strong><p>Exact when the question count and pass mark are fixed.</p></article>
      </div>
      <div class="practice-score-check">
        <div>
          <label for="score-correct" data-score-correct-label>Practice correct</label>
          <input id="score-correct" type="number" min="0" max="100" step="1" data-score-input-correct>
        </div>
        <div>
          <label for="score-total" data-score-total-label>Practice total</label>
          <input id="score-total" type="number" min="1" max="100" step="1" data-score-input-total>
        </div>
        <button type="button" data-score-use-official disabled>Enter your own total</button>
      </div>
      <div role="status"><p data-score-count-answer hidden></p></div>
      <div class="practice-score-check" data-score-section hidden>
        <div>
          <label for="score-section-correct" data-score-section-label>Road signs correct</label>
          <input id="score-section-correct" type="number" min="0" step="1" data-score-section-correct aria-describedby="score-section-note">
        </div>
        <p id="score-section-note" data-score-section-note></p>
      </div>
      <button class="score-check-submit" type="submit" data-score-check>Check practice score</button>
      <div class="score-result" aria-live="polite">
        <p><b>State-rule comparison</b></p>
        <span data-score-percent>--</span>
        <strong data-score-status>Enter your practice score.</strong>
        <p data-score-message></p>

        <div class="score-next-step" data-score-next hidden>
          <strong data-score-next-title>Choose the next review step</strong>
          <p data-score-next-copy></p>
          <a href="{esc(default["signUrl"])}" data-score-next-link data-dmv-state-link data-dmv-state="{esc(default["label"])}" data-dmv-path="practice">Open road-sign practice</a>
        </div>
      </div>
    </form>
    {render_dmv_comparison_alternative(records)}
  </div>
</section>"""


def render_dmv_score_answers(records):
    cards = []
    for item in records:
        if item.get("answer"):
            answer = item["answer"]
        elif isinstance(item["questions"], int) and isinstance(item["correct"], int):
            answer = (
                f'{item["label"]} uses {item["questions"]} questions for this path. '
                f'You need {item["correct"]} correct, so the basic miss limit is {item["miss"]}.'
            )
        else:
            answer = (
                f'The published passing rule for {item["label"]} is {item["percent"]}% for this path. '
                "Enter the current test length in the calculator to see the matching correct-answer target and miss limit."
            )
        sample = item["officialPracticeUrl"] if (
            item["questions"] and not item["sectionQuestions"] and not item["minimumQuestions"]
        ) else ""
        practice_label = f'Open {item["agency"]} sample practice' if sample else "Review state rules"
        cards.append(f"""<article class="score-answer-card" id="{esc(item["value"])}-permit-test-passing-score">
  <span>State answer</span>
  <h3>How many questions can you miss on the {esc(item["label"])} permit test?</h3>
  <p><strong>{esc(answer)}</strong></p>
  <p>{esc(item["scoreNote"])}</p>
  <div class="score-answer-actions">
    <a href="{esc(item["scoreRuleUrl"])}" target="_blank" rel="noopener">Verify official rule</a>
    <a href="{esc(sample or item["permitUrl"])}">{esc(practice_label)}</a>
    <a href="{esc(item["testDayUrl"])}">{esc(item["testDayLabel"])}</a>
  </div>
</article>""")
    return f"""<section class="content-section score-answer-section" id="state-score-answers">
  <span class="eyebrow">Direct answers by state</span>
  <h2>How many questions can you miss on each permit test?</h2>
  <p class="section-intro">These state paths use current official agency sources. Use the exact answer when a fixed test length is published; otherwise enter the question count shown for your test.</p>
  <div class="score-answer-grid">{"".join(cards)}</div>
</section>"""


def render_dmv_score_table():
    rows = []
    for guide in sorted(STATE_GUIDES.values(), key=lambda item: item["state"]):
        if score := guide.get("score"):
            total, correct, percent, extra = score
            mark = f"{correct} ({percent}%)"
            miss = str(total - correct)
            rule = guide.get("scoreUrl", guide["url"])
            if extra:
                miss += " overall, plus the sign rule below"
        elif percent := guide.get("percent"):
            total = "At least 35" if guide.get("minimum") else "Use actual test length"
            mark = f"{percent}%"
            miss = "7 if given 35" if guide.get("minimum") else "Depends on length"
            rule = guide["facts"][0][2]
        else:
            continue
        rows.append(
            f'<tr><th scope="row">{esc(guide["state"])}</th><td>{esc(total)}</td><td>{esc(mark)}</td>'
            f'<td>{esc(miss)}</td><td><a href="{esc(rule)}">Official source</a></td></tr>'
        )
    return f"""<section class="content-section source-matrix" id="score-table" aria-label="Permit test miss limits by state">
  <div class="source-matrix-scroll"><table><thead><tr>
    <th scope="col">State</th><th scope="col">Questions</th><th scope="col">Correct to pass</th>
    <th scope="col">Can miss</th><th scope="col">Source</th>
  </tr></thead><tbody>{"".join(rows)}</tbody></table></div>
  <p><strong>New York:</strong> At least 2 of the 4 road-sign questions must be correct, even if you meet the overall minimum.</p>
  {render_last_updated(DMV_SCORE_PAGE["lastUpdated"])}
</section>"""


def render_dmv_score_page():
    guides = {guide["state"]: guide for guide in STATE_GUIDES.values() if guide.get("score") or guide.get("percent")}
    records = [record for record in dmv_score_records() if record["label"] in guides]
    for record in records:
        guide = guides[record["label"]]
        record.update(permitUrl=guide["slug"] + ".html#practice", signUrl=guide["slug"] + ".html#sign-check")
        if record["label"] == "Pennsylvania":
            record["percent"] = ""
        if guide.get("minimum"):
            record.update(questions="", correct="", miss="7 if your test has 35 questions")
    source_links = "".join(
        f'<li><a href="{esc(item["scoreRuleUrl"])}" target="_blank" rel="noopener">{esc(item["label"])}: {esc(item["scoreRuleLabel"])}</a></li>'
        for item in records
    )
    faq = render_faq([
        {
            "q": "How many questions can I miss on the DMV permit test?",
            "a": "It depends on the state. For example, Florida and New Jersey use 40 correct out of 50, so the basic miss count is 10. Pennsylvania uses 15 correct out of 18, so the basic miss count is 3.",
        },
        {
            "q": "Why does New York mention road-sign questions separately?",
            "a": "New York's learner permit rule includes both an overall score and a road-sign condition. You need at least 14 correct overall and at least 2 of the 4 road-sign questions.",
        },
        {
            "q": "Do Georgia and Virginia use one combined passing score?",
            "a": "No. Georgia requires 15 correct on each of its two 20-question parts. Virginia requires all 10 sign questions correct before 24 correct answers on the 30-question general section.",
        },
        {
            "q": "Can a practice score guarantee I will pass?",
            "a": "No. A practice score is a readiness signal, not an official result. Use the state source for final rules and retake one weak-area round before test day.",
        },
    ])
    body = f"""<section class="hero slim-hero">
  <div>
    <h1>{esc(DMV_SCORE_PAGE["title"])}</h1>
    <p class="lede">Compare official passing rules below. Use the calculator when you know the length of the test you are taking.</p>
  </div>
</section>
{render_dmv_score_table()}
{render_dmv_score_calculator(records)}
{render_dmv_score_answers(records)}
<section class="content-section score-query-guide">
  <h2>Three practice scores that need different next steps</h2>
  <div class="score-answer-grid">
    <article class="score-answer-card">
      <h3>New York: 14 of 20, but only 1 of 4 signs</h3>
      <p>The overall target is met, but the sign requirement is not. The one sign answer is already included in the 14; do not add it again. Review signs before repeating the whole test.</p>
    </article>
    <article class="score-answer-card">
      <h3>Georgia: 14 of 20 on rules and 18 of 20 on signs</h3>
      <p>The 32 correct answers combined do not replace Georgia's two 15-of-20 requirements. Keep the sign score and practice the road rules you missed.</p>
    </article>
    <article class="score-answer-card">
      <h3>Virginia: 9 of 10 signs, no general score</h3>
      <p>Virginia requires all 10 signs before the general section. Leave the general score blank if you only took signs. A section not taken is not a score of zero.</p>
    </article>
  </div>
</section>
<section class="content-section" id="score-manual-math">
  <h2>Work out the miss limit by hand</h2>
  <p>If the state gives a percentage, multiply your actual test length by that percentage, round the required correct answers up to a whole number, then subtract that number from the test length.</p>
  <p><strong>Example: 37 questions at an 80% threshold.</strong> The threshold is 29.6, so you need at least 30 correct and can have up to 7 misses. This is a math example, not an official test length.</p>
  <p>Use the published minimum correct answers for a fixed-length test. Check any separate sign condition before relying on the overall number.</p>
</section>
<section class="content-section">
  <h2>Why the miss count is not enough by itself</h2>
  <p>A state may have a separate sign rule, a minimum question count, or a different process by applicant type. Treat the miss count as planning math, then open the state source before making test-day decisions.</p>
  <p><strong>Example: New York, 16 out of 20 overall and 1 out of 4 on signs.</strong> The overall score clears 14, but the result still misses the sign requirement by one. Review the missed signs, then try another round that scores signs separately. The sign answers are already part of the 16, so do not add them again. <a href="https://dmv.ny.gov/new-york-state-drivers-manual-and-practice-tests/chapter-1-driver-licenses">New York DMV written-test rule</a>.</p>
</section>
<section class="sources">
  <h2>Official state sources</h2>
  <ul>{source_links}</ul>
</section>
{faq}
{render_related(["florida-class-e-knowledge-exam-tlsae", "florida-dmv-permit-documents-checklist", "florida-dmv-permit-practice-test", "florida-dmv-road-signs-practice", "dmv-permit-test-mistake-log", "dmv-permit-test-question-of-the-day", "dmv-permit-test-study-plan", "dmv-permit-test-requirements-by-state", "dmv-test-day-checklist", "road-signs-practice-test"])}"""
    return page_shell(
        DMV_SCORE_PAGE["title"],
        DMV_SCORE_PAGE["description"],
        f"/{DMV_SCORE_SLUG}.html",
        body,
        "tool-page score-page",
        page_schema(DMV_SCORE_PAGE["title"], DMV_SCORE_PAGE["description"], url_for(f"/{DMV_SCORE_SLUG}.html"), "WebApplication"),
    )


def render_dmv_hub(hub):
    collections = []
    for section in hub.get("sections", []):
        links = render_tool_links(section.get("links", []))
        heading = section["heading"].lower()
        anchor = "permit-tests" if "permit" in heading else "road-signs" if "sign" in heading else ""
        section_id = f' id="{anchor}"' if anchor else ""
        collections.append(f'<section class="hub-section"{section_id}><h2>{esc(section["heading"])}</h2><div class="tool-grid">{links}</div></section>')
    body_sections = "".join(
        f'<section class="content-section"><h2>{esc(section["heading"])}</h2><p>{esc(section["text"])}</p></section>'
        for section in hub.get("body", [])
    )
    body = f"""<section class="hero hub-hero dmv-hub-hero">
  <div class="home-hero-grid">
    <div>
      <p class="eyebrow">{esc(hub["heroKicker"])}</p>
      <h1>{esc(hub["title"])}</h1>
      <p class="lede">{esc(hub["summary"])}</p>
      {render_last_updated(hub.get("lastUpdated"))}
      <div class="hero-actions">
        <a href="#state-paths">Choose state</a>
        <a href="dmv-permit-test-question-of-the-day.html">Daily question</a>
        <a href="dmv-permit-test-mistake-log.html">Mistake log</a>
        <a href="florida-dmv-road-signs-practice.html#practice">Florida rules</a>
        <a href="dmv-test-day-checklist.html?state=florida">Florida checklist</a>
        <a href="florida-class-e-knowledge-exam-tlsae.html">Class E map</a>
        <a href="florida-dmv-permit-documents-checklist.html">Florida docs</a>
        <a href="dmv-permit-test-study-plan.html">Study plan</a>
        <a href="dmv-permit-test-passing-score-calculator.html">Passing score</a>
        <a href="dmv-permit-test-requirements-by-state.html">Requirements</a>
        <a href="florida-dmv-road-signs-practice.html#sign-check">Florida signs</a>
        <a href="#permit-tests">Permit tools</a>
        <a href="#official-sources">Official sources</a>
        <a href="dmv-test-day-checklist.html">Checklist</a>
      </div>
    </div>
    {render_home_practice_panel()}
  </div>
</section>
{render_dmv_journey_dashboard()}
{render_florida_dmv_cluster()}
{render_dmv_launcher("Start with your state")}
{render_dmv_source_matrix()}
{''.join(collections)}
{body_sections}
{render_ad("Future ad")}"""
    return page_shell(hub["title"], hub["description"], f'/{hub["slug"]}.html', body, "hub-page dmv-hub-page")


def render_home():
    cards = []
    for section in DATA["home"]["sections"]:
        if section.get("hubSlug"):
            hub = next((hub for hub in HUBS if hub["slug"] == section["hubSlug"]), None)
            if hub is None:
                continue
            links = (
                f'<a href="{esc(hub["slug"])}.html"><strong>{esc(hub["title"])}</strong>'
                f'<span>{esc(hub["description"])}</span></a>'
            )
        else:
            links = render_tool_links(section.get("links", []))
        cards.append(f'<section class="home-group"><h2>{esc(section["heading"])}</h2><div class="tool-grid">{links}</div></section>')
    body = f"""<section class="hero home-hero dmv-home-hero pocket-home-hero">
  <div class="home-hero-grid">
    <div>
      <p class="eyebrow">DMV-first road sign practice</p>
      <h1>DMV permit test practice and road signs</h1>
      <p class="lede">Start with road signs by state, then drill regulatory signs, flashcards, shape/color lookup, Florida source checks, and permit-test planning tools.</p>
      {render_last_updated(DATA["home"].get("lastUpdated"))}
      {render_home_pocket_tabs()}
      <div class="hero-actions home-quick-links">
        <a class="home-worksheet-link" href="dmv-road-signs-cheat-sheet.html#online-worksheet">Road signs worksheet</a>
        <a href="road-sign-learning-loop.html">Road sign contrast lab</a>
      </div>
    </div>
    {render_home_road_sign_panel()}
  </div>
</section>
{render_dmv_journey_dashboard()}
{render_home_state_preview()}
{render_dmv_launcher("Choose your state DMV path")}
{render_home_tool_roles()}
{render_florida_dmv_cluster()}
{''.join(cards)}
{render_ad("Future ad")}
{render_home_bottom_nav()}"""
    return page_shell(DATA["home"]["title"], DATA["home"]["description"], "/", body, "home-page")


def render_trust(page):
    content = "".join(
        f'<section class="content-section"><h2>{esc(section["heading"])}</h2><p>{esc(section["text"])}</p></section>'
        for section in page["content"]
    )
    links = ""
    if page.get("links"):
        items = "".join(f'<li><a href="{esc(link["url"])}">{esc(link["label"])}</a></li>' for link in page["links"])
        links = f'<section class="sources"><h2>Useful links</h2><ul>{items}</ul></section>'
    body = f"""<section class="hero slim-hero">
  <div>
    <p class="eyebrow">TestDayTools</p>
    <h1>{esc(page["title"])}</h1>
    <p class="lede">{esc(page["description"])}</p>
    {render_last_updated(page.get("lastUpdated"))}
  </div>
</section>
{content}
{links}"""
    return page_shell(page["title"], page["description"], f'/{page["slug"]}.html', body, "trust-page")


def render_state_guide(guide):
    slug = guide["slug"]
    tool = TOOL_BY_SLUG[slug]
    state, manual = guide["state"], guide["manual"]
    source = guide["url"]
    score = guide.get("score")
    facts = list(guide["facts"])
    if score:
        total, correct, percent, extra = score
        score_text = f"{state}'s exam has {total} questions. You need {correct} correct ({percent}%), so you can miss up to {total - correct}. {extra}".strip()
        rule_url = guide.get("scoreUrl", source)
        facts.insert(0, ("Questions and passing score", f"{correct} of {total} ({percent}%). {extra}".strip(), rule_url))
    elif guide.get("minimum"):
        score_text = "Illinois requires at least 35 questions and 80% correct. On a 35-question test, that means 28 correct and up to 7 missed; use the actual length if your test is longer."
        rule_url = facts[0][2]
    elif guide.get("percent"):
        score_text = f"{state} publishes a {guide['percent']}% passing score. Check the length of your actual exam before calculating how many you can miss."
        rule_url = facts[0][2]
    else:
        score_text = "Michigan has different routes for teens and adults. The 70% grade applies to teen Segment 1, not the adult written exam. Start with the rules for the route you are taking."
        rule_url = facts[0][2]
    fact_rows = "".join(
        f'<tr><th scope="row">{esc(label)}</th><td>{esc(value)}</td>'
        f'<td><a href="{esc(url)}">Official source</a></td></tr>'
        for label, value, url in facts
    )
    rules, questions = [], []

    def question(kind, prompt, answer, explanation, section, url=None):
        reference = (f'<strong>Source:</strong> <a href="{esc(url)}">{esc(section)}</a>'
                     if url else f'<strong>Manual:</strong> {esc(section)}')
        return (
            f'<details data-guide-question="{kind}"><summary>{len(questions) + 1}. {esc(prompt)}</summary>'
            f'<p><strong>Answer:</strong> {esc(answer)}</p>'
            f'<p>{esc(explanation)}</p><p>{reference}</p></details>'
        )

    for section, label, explanation, prompt1, answer1, prompt2, answer2, *support in guide["rules"]:
        citation = f'<a href="{esc(support[0])}">{esc(section)}</a>' if support else esc(section)
        rules.append(f'<li><strong>{esc(label)}</strong> {esc(explanation)} <small>({citation})</small></li>')
        for prompt, answer in ((prompt1, answer1), (prompt2, answer2)):
            questions.append(question("state", prompt, answer, explanation, section))
    state_questions = "".join(questions)
    practice = guide["signPractice"]
    pairs, checks = [], []
    for pair in practice["pairs"]:
        image = pair["image"]
        art = render_road_sign_image(image, ROAD_SIGN_RECALL_CUES[image])
        start = len(questions)
        for prompt, answer, explanation in pair["cases"]:
            questions.append(question("sign", prompt, answer, explanation, pair["source"], pair["url"]))
        pairs.append(
            f'<article class="state-sign-question state-sign-pair">{art}<h3>{esc(pair["title"])}</h3>'
            f'<div>{"".join(questions[start:])}</div></article>'
        )

    meanings = {item["image"]: item["meaning"] for item in road_sign_image_records()}
    for image, prompt, answer in practice["checks"]:
        art = render_road_sign_image(image, ROAD_SIGN_RECALL_CUES[image])
        check = question("sign", prompt, answer, meanings[image], guide["signs"])
        questions.append(check)
        checks.append(f'<article class="state-sign-question">{art}{check}</article>')
    next_steps = "".join(
        f'<li><a href="{esc(url)}">{esc(label)}</a></li>'
        for label, url in (guide["next"], *guide.get("links", []))
    )
    body = f"""<section class="hero slim-hero">
  <div>
    <h1>{esc(tool["title"])}</h1>
    <p class="lede">{esc(score_text)} <a href="{esc(rule_url)}">Check the official rule</a>.</p>
  </div>
</section>
<section class="content-section" id="official-details" data-guide-state="{esc(state.lower().replace(" ", "-"))}">
  <h2>{esc(state)} test facts</h2>
  <div class="table-wrap"><table><thead><tr><th scope="col">Topic</th><th scope="col">What to know</th><th scope="col">Source</th></tr></thead>
  <tbody>{fact_rows}</tbody></table></div>
  {render_last_updated(tool["lastUpdated"])}
  <p>Checked against: <a href="{esc(source)}">{esc(manual)}</a>.</p>
</section>
<section class="content-section">
  <h2>Rules to know in {esc(state)}</h2>
  <ul>{"".join(rules)}</ul>
</section>
<section class="content-section" id="practice">
  <h2>Practice {esc(state)} rules</h2>
  <p>Say what you would do before opening the answer. If you miss a scenario, review the named section in the handbook before trying the second example.</p>
  {state_questions}
  <h2 id="sign-check">Road sign self-check</h2>
  <p>For each sign, decide what you would do in both situations before opening either answer. Which detail changes your decision?</p>
  {"".join(pairs)}
  <h3>Four quick sign checks</h3>
  {"".join(checks)}
  <p><a href="dmv-road-signs-cheat-sheet.html">Full printable road sign reference</a></p>
  <p><a href="road-signs-practice-test.html">Take the picture quiz</a> to practice answering without seeing the solution first.</p>
</section>
{render_state_rule_practice(tool.get("stateRulePractice"))}
{render_examples(tool)}
<section class="sources" id="sources">
  <h2>Official next steps</h2>
  <ul>{next_steps}</ul>
</section>"""
    return page_shell(
        tool["title"], tool["description"], f"/{slug}.html", body, "tool-page state-guide",
        extra_head='<link rel="stylesheet" href="assets/road-sign-materials.css">',
    )


def render_merge_redirect(destination):
    canonical = esc(url_for(f"/{destination}.html"))
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Page moved | TestDayTools</title>
  <link rel="canonical" href="{canonical}">
  <meta http-equiv="refresh" content="0; url={canonical}">
</head>
<body><p>This study guide has moved. <a href="{canonical}">Continue to the updated guide</a>.</p></body>
</html>
"""


def write(path, content):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content.encode("utf-8"))


def build(output=None):
    write_output = output or write

    def output(path, content):
        if path.endswith(".html"):
            content = clean_links(
                content, path, origin=SITE["url"], redirects=MERGED_SLUGS,
                unavailable=ARCHIVED_SLUGS | ARCHIVED_STATES | UNPUBLISHED_SNAPSHOTS,
                canonical=True,
            )
        write_output(path, content)
    write_road_sign_images(output)
    write_contrast_lessons(output)
    publisher_id = SITE.get("adsenseVerification", {}).get("publisherId", "").removeprefix("ca-")
    if publisher_id:
        output("ads.txt", f"google.com, {publisher_id}, DIRECT, f08c47fec0942fa0\n")
    output("index.html", render_home())
    contrast_path = f"/{ROAD_SIGN_LEARNING_LOOP_SLUG}.html"
    urls = {path: lastmod_for_path(path) for path in ("/", contrast_path)}

    def emit_page(slug, page):
        output(f"{slug}.html", page)
        path = f"/{slug}.html"
        urls[path] = lastmod_for_path(path)

    for hub in HUBS:
        emit_page(hub["slug"], render_hub(hub))
    renderers = (
        (DMV_DAILY_SLUG, render_dmv_daily_question_page),
        (DMV_MISTAKE_LOG_SLUG, render_dmv_mistake_log_page),
        (DMV_STUDY_PLAN_SLUG, render_dmv_study_plan_page),
        (ROAD_SIGN_FLASHCARDS_SLUG, render_road_sign_flashcards_page),
        (ROAD_SIGN_CHEAT_SHEET_SLUG, render_road_sign_cheat_sheet_page),
        (ROAD_SIGN_SHAPES_SLUG, render_road_sign_shapes_page),
        (DMV_SCORE_SLUG, render_dmv_score_page),
    )
    for slug, render in renderers:
        emit_page(slug, render())
    for tool in DATA["tools"]:
        # Retired noindex pages are checked-in snapshots, not build outputs.
        slug = tool["slug"]
        if not tool.get("indexable", True) or slug in ARCHIVED_SLUGS | ARCHIVED_STATES or slug in MERGED_SLUGS:
            continue
        if slug in STATE_GUIDES:
            emit_page(slug, render_state_guide(STATE_GUIDES[slug]))
        else:
            emit_page(slug, render_tool(tool))
        if tool.get("calendarDownload"):
            output(tool["calendarDownload"]["filename"], render_calendar_file(tool["calendarDownload"]))

    for page in DATA["trustPages"]:
        emit_page(page["slug"], render_trust(page))
    for slug, destination in MERGED_SLUGS.items():
        output(f"{slug}.html", render_merge_redirect(destination))

    sitemap_urls = "\n".join(
        sitemap_entry(path, lastmod)
        for path, lastmod in urls.items()
    )
    output("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n{sitemap_urls}\n</urlset>\n')
    output("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['url'].rstrip('/')}/sitemap.xml\n")


def check_build():
    drift = []
    count = 0

    def compare(path, content):
        nonlocal count
        count += 1
        target = ROOT / path
        if not target.is_file() or target.read_bytes() != content.encode("utf-8"):
            drift.append(path)

    build(compare)
    return count, drift


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the static site.")
    parser.add_argument("--check", action="store_true", help="Report stale or missing outputs without editing files.")
    if parser.parse_args().check:
        count, drift = check_build()
        if drift:
            raise SystemExit("Regenerate the changed outputs before publishing:\n  " + "\n  ".join(drift))
        print(f"Verified {count} generated outputs; no files changed.")
    else:
        build()
        print("Built static site pages.")
