"""Accessible, dependency-free HTML presentation for adaptive history learning paths."""

# ruff: noqa: I001 - keep standard-library import grouping stable

from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import urlparse


_SECTION_IDS = ("story", "mystery", "map", "timeline", "elsewhere", "storyboard", "evidence")

_BENGALI_TITLES = {
    "story": "ইতিহাসের গল্প", "mystery": "ঐতিহাসিক রহস্য",
    "map": "মানচিত্রে স্থান", "timeline": "সময়রেখা",
    "elsewhere": "অন্যত্র কী ঘটেছিল?", "storyboard": "চিত্রভিত্তিক ধারাবিবরণী",
    "evidence": "প্রমাণ অনুসন্ধান",
}

_BENGALI_UI = {
    "intro": "গল্প, সময়, স্থান ও প্রমাণ নিজের গতিতে ঘুরে দেখুন।",
    "nav": "শেখার বিভাগসমূহ", "context": "নথিভুক্ত প্রেক্ষাপট", "topics": "বিষয়সমূহ",
    "questions": "অনুসন্ধানের প্রশ্ন", "claims": "নথিভুক্ত দাবি",
    "no_coordinates": "কোনো স্থানাঙ্ক নথিভুক্ত নেই।",
    "selected": "নির্বাচিত ঘটনা", "undated": "তারিখহীন নথি",
    "evidence_links": "প্রমাণের সংযোগ", "sources": "উৎসের তালিকা",
    "relation": "প্রমাণের সম্পর্ক", "source": "উৎস", "locator": "অবস্থান/পৃষ্ঠা",
    "open_source": "উৎস খুলুন", "coordinates": "নথিভুক্ত স্থানাঙ্কের আনুমানিক চিত্র", "empty": "এই ডেটাসেটে সংযুক্ত কোনো নথি নেই।",
    "footer": "ঐতিহাসিক উপাদান এই ডেটাসেটে দেওয়া নথি ও প্রমাণের মধ্যে সীমাবদ্ধ। স্থানাঙ্কের চিত্রটি আনুমানিক বিন্যাস, ঐতিহাসিক সীমানার মানচিত্র নয়। কোনো কুইজ বা পরীক্ষা অন্তর্ভুক্ত নেই।",
    "previous": "আগের অংশ", "next": "পরের অংশ", "guided": "ধাপে ধাপে শেখা",
    "reading": "পাঠের প্রদর্শন", "decrease": "লেখা ছোট করুন", "increase": "লেখা বড় করুন",
    "spacing": "লাইন ফাঁক বাড়ান", "print": "পাঠ্য প্রিন্ট করুন",
}


def _is_bengali(language: str) -> bool:
    return str(language).lower().startswith("bn")


def _ui(language: str, key: str, fallback: str) -> str:
    return _BENGALI_UI.get(key, fallback) if _is_bengali(language) else fallback



def _e(value: Any) -> str:
    return escape("" if value is None else str(value), quote=True)


def _list(values: list[Any], render, language: str = "en") -> str:
    if not values:
        return f'<p class="empty">{_e(_ui(language, "empty", "No linked records are available in this dataset."))}</p>'
    return "<ul>" + "".join(f"<li>{render(value)}</li>" for value in values) + "</ul>"


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    return value if parsed.scheme in {"http", "https"} and parsed.netloc else None


def _map_svg(places: list[dict[str, Any]], language: str = "en") -> str:
    located = [
        place for place in places
        if place.get("latitude") is not None and place.get("longitude") is not None
    ]
    if not located:
        return f'<p class="empty">{_e(_ui(language, "no_coordinates", "No recorded coordinates are available to plot."))}</p>'
    lats = [float(place["latitude"]) for place in located]
    lons = [float(place["longitude"]) for place in located]
    lat_span = max(max(lats) - min(lats), 0.000001)
    lon_span = max(max(lons) - min(lons), 0.000001)
    marks = []
    for place in located:
        x = 35 + (float(place["longitude"]) - min(lons)) / lon_span * 530
        y = 25 + (max(lats) - float(place["latitude"])) / lat_span * 230
        marks.append(
            f'<g><title>{_e(place.get("name", "Recorded place"))}</title>'
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="7"></circle>'
            f'<text x="{x + 11:.2f}" y="{y + 4:.2f}">{_e(place.get("name", ""))}</text></g>'
        )
    return (
        '<svg class="map-plot" viewBox="0 0 600 300" role="img" '
        f'aria-label="{_e(_ui(language, "coordinates", "Schematic plot of recorded place coordinates"))}">'
        '<rect x="0" y="0" width="600" height="300" rx="14"></rect>'
        + "".join(marks) + "</svg>"
    )




_BENGALI_STORYBOARD_STEPS = {
    "Background": "পটভূমি",
    "Event": "ঘটনা",
    "People and places": "ব্যক্তি ও স্থান",
    "Claims and evidence": "দাবি ও প্রমাণ",
    "Consequences and open questions": "পরিণতি ও অমীমাংসিত প্রশ্ন",
}


def _render_timeline(entries: list[dict[str, Any]], language: str) -> str:
    if not entries:
        return _list(entries, lambda item: "", language)
    rendered = []
    for item in entries:
        selected = bool(item.get("selected"))
        selected_label = _ui(language, "selected", "Selected event")
        marker = f'<span class="current">{_e(selected_label)}</span>' if selected else ""
        rendered.append(
            f'<li class="timeline-item{" selected" if selected else ""}">'
            f'<time>{_e(item.get("date"))}</time>'
            f'<div><strong>{_e(item.get("title"))}</strong>{marker}</div></li>'
        )
    return '<ol class="timeline">' + "".join(rendered) + "</ol>"


def _render_storyboard(steps: list[dict[str, Any]], language: str) -> str:
    if not steps:
        return _list(steps, lambda item: "", language)
    cards = []
    for item in steps:
        step = item.get("step", "Research note")
        heading = _BENGALI_STORYBOARD_STEPS.get(step, step) if _is_bengali(language) else step
        content = item.get("content")
        if isinstance(content, list):
            body = _list(content, lambda record: (
                f'<strong>{_e(record.get("name", "Recorded record"))}</strong>'
                + (f'<p>{_e(record.get("description"))}</p>' if record.get("description") else "")
                + (f'<small>{_e(_ui(language, "coordinates", "Recorded coordinates"))}: '
                   f'{_e(record.get("latitude"))}, {_e(record.get("longitude"))}</small>'
                   if record.get("latitude") is not None and record.get("longitude") is not None else "")
            ), language)
        elif isinstance(content, dict):
            claims = _list(content.get("claims", []), _e, language)
            evidence_label = _ui(language, "evidence_links", "Evidence links")
            body = f'{claims}<p class="note">{_e(evidence_label)}: {_e(content.get("evidence_links", 0))}</p>'
        else:
            body = f'<p>{_e(content)}</p>'
        cards.append(
            f'<article class="storyboard-step"><h3>{_e(heading)}</h3>{body}</article>'
        )
    return '<div class="storyboard">' + "".join(cards) + "</div>"


def _render_section(section: dict[str, Any], language: str = "en") -> str:
    key = section["id"]
    data = section.get("content") or {}
    if key == "story":
        return (
            f'<p class="lead">{_e(data.get("summary")) or "No summary has been recorded."}</p>'
            f'<h3>{_e(_ui(language, "context", "Recorded context"))}</h3><p>{_e(data.get("context")) or "No separate context note is recorded."}</p>'
            f'<h3>{_e(_ui(language, "topics", "Topics"))}</h3>{_list(data.get("tags", []), _e, language)}'
        )
    if key == "mystery":
        claims = _list(data.get("claims", []), lambda item: (
            f'<strong>{_e(item.get("statement"))}</strong>'
            + (f'<p>{_e(item.get("scope_note"))}</p>' if item.get("scope_note") else "")
        ), language)
        return (
            f'<h3>{_e(_ui(language, "questions", "Questions to explore"))}</h3>{_list(data.get("prompts", []), _e, language)}'
            f'<h3>{_e(_ui(language, "claims", "Recorded claims"))}</h3>{claims}'
        )
    if key == "map":
        places = _list(data.get("places", []), lambda item: (
            f'<strong>{_e(item.get("name"))}</strong>'
            + (f'<p>{_e(item.get("description"))}</p>' if item.get("description") else "")
            + (f'<small>Coordinates: {_e(item.get("latitude"))}, {_e(item.get("longitude"))}</small>'
               if item.get("coordinates_available") else f'<small>{_e(_ui(language, "no_coordinates", "No coordinates recorded."))}</small>')
        ), language)
        return f'{_map_svg(data.get("places", []), language)}{places}<p class="note">{_e(data.get("note"))}</p>'
    if key == "timeline":
        entries = _render_timeline(data.get("entries", []), language)
        return f'{entries}<p class="note">{_e(_ui(language, "undated", "Undated records"))}: {_e(data.get("undated_count", 0))}</p>'
    if key == "elsewhere":
        events = _list(data.get("events", []), lambda item: (
            f'<strong>{_e(item.get("date"))}: {_e(item.get("title"))}</strong>'
            + (f'<p>{_e(item.get("summary"))}</p>' if item.get("summary") else "")
            + (f'<small>Recorded places: {_e(", ".join(item.get("places", [])))}</small>'
               if item.get("places") else "")
        ), language)
        return f'{events}<p class="note">{_e(data.get("note"))}</p>'
    if key == "storyboard":
        return _render_storyboard(data, language)
    if key == "evidence":
        evidence = _list(data.get("items", []), lambda item: (
            f'<strong>{_e(item.get("claim"))}</strong>'
            f'<p>{_e(_ui(language, "relation", "Evidence relation"))}: {_e(item.get("relation"))}; {_e(_ui(language, "source", "source"))}: {_e(item.get("source_title"))}</p>'
            + (f'<p>{_e(_ui(language, "locator", "Locator"))}: {_e(item.get("locator"))}</p>' if item.get("locator") else "")
            + (f'<blockquote>{_e(item.get("quotation"))}</blockquote>' if item.get("quotation") else "")
            + (f'<p>{_e(item.get("interpretation_note"))}</p>' if item.get("interpretation_note") else "")
        ), language)
        sources = _list(data.get("sources", []), lambda item: (
            f'<strong>{_e(item.get("title"))}</strong> ({_e(item.get("source_type"))})'
            + (f' — {_e(item.get("language"))}' if item.get("language") else "")
            + (f' — <a href="{_e(_safe_url(item.get("url")))}" rel="noopener noreferrer">{_e(_ui(language, "open_source", "Open source"))}</a>'
               if _safe_url(item.get("url")) else "")
        ), language)
        return (
            f'<h3>{_e(_ui(language, "evidence_links", "Evidence links"))}</h3>{evidence}<h3>{_e(_ui(language, "sources", "Source catalogue"))}</h3>{sources}'
            f'<p class="note">{_e(data.get("note"))}</p>'
        )
    return '<p class="empty">This section is not available.</p>'


def render_learning_path_html(path: dict[str, Any], *, title: str | None = None) -> str:
    """Render a self-contained accessible HTML study experience."""
    if not isinstance(path, dict):
        raise TypeError("path must be a dictionary returned by create_learning_path")
    sections = path.get("learning_path")
    if not isinstance(sections, list):
        raise TypeError("path must contain a learning_path list")
    by_id = {item.get("id"): item for item in sections if isinstance(item, dict)}
    missing = set(_SECTION_IDS) - set(by_id)
    if missing:
        raise ValueError(f"learning_path is missing sections: {', '.join(sorted(missing))}")
    section_order = [item["id"] for item in sections if isinstance(item, dict)]
    if len(section_order) != len(_SECTION_IDS) or set(section_order) != set(_SECTION_IDS):
        raise ValueError("learning_path must contain each of the seven sections exactly once")

    heading = title or path.get("title") or "Explore a historical event"
    controls = path.get("learner_controls") or {}
    recommended_start = controls.get("recommended_start", "story")
    if recommended_start not in _SECTION_IDS:
        recommended_start = "story"
    active_index = section_order.index(recommended_start)
    guided = controls.get("allow_format_switching", True) is False
    language = controls.get("language_preference") or "en"
    html_language = "bn" if str(language).lower().startswith("bn") else "en"
    tabs, panels = [], []
    for index, key in enumerate(section_order):
        section = by_id[key]
        active = key == recommended_start
        selected = "true" if active else "false"
        tabindex = "0" if active else "-1"
        hidden = "" if active else " hidden"
        tabs.append(
            f'<button class="tab" id="tab-{key}" role="tab" aria-controls="panel-{key}" '
            f'aria-selected="{selected}" tabindex="{tabindex}">'
            f'{_e(_BENGALI_TITLES[key] if _is_bengali(language) else section.get("title", key.title()))}</button>'
        )
        panels.append(
            f'<section class="panel" id="panel-{key}" role="tabpanel" '
            f'aria-labelledby="tab-{key}"{hidden}>{_render_section(section, language)}</section>'
        )

    styles = """
    :root{color-scheme:light dark;font-family:system-ui,sans-serif}
    body{margin:0;background:#f4f6f8;color:#18212b;line-height:1.6}
    main{max-width:1000px;margin:auto;padding:clamp(16px,4vw,40px)}
    header,.panel{background:white;border:1px solid #d9e0e7;border-radius:16px;padding:24px}
    header{margin-bottom:18px}h1{line-height:1.2}h2{margin-top:0}
    .tabs{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0}
    .tab{border:1px solid #aeb9c5;border-radius:999px;padding:10px 14px;background:#fff;color:#18212b;cursor:pointer}
    .tab[aria-selected=true]{background:#1f3a56;color:#fff;border-color:#1f3a56}
    .sequence-controls{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:18px 0}
    .sequence-controls button{border:1px solid #aeb9c5;border-radius:10px;padding:10px 16px;background:#fff;color:#18212b;cursor:pointer}
    .sequence-controls button:disabled{opacity:.45;cursor:not-allowed}
    .tab:focus-visible,a:focus-visible{outline:3px solid #d18b00;outline-offset:3px}
    .panel{min-height:260px;font-size:var(--reading-size,1rem);line-height:var(--reading-leading,1.6)}.panel[hidden]{display:none}
    .reading-controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:14px 0}
    .reading-controls button{border:1px solid #aeb9c5;border-radius:10px;padding:8px 12px;background:#fff;color:#18212b;cursor:pointer}
    .reading-controls output{min-width:3.5em;text-align:center;font-variant-numeric:tabular-nums}
    li{margin:10px 0}h3{margin-top:24px}.lead{font-size:1.15rem}
    .timeline{list-style:none;position:relative;padding:8px 0 8px 28px;margin:20px 0}
    .timeline:before{content:"";position:absolute;left:8px;top:0;bottom:0;width:3px;background:#a9bac8}
    .timeline-item{position:relative;display:grid;grid-template-columns:minmax(110px, .35fr) 1fr;gap:14px;padding:12px 14px;border:1px solid #d9e0e7;border-radius:12px;margin:12px 0;background:#f9fbfc}
    .timeline-item:before{content:"";position:absolute;left:-26px;top:20px;width:11px;height:11px;border-radius:50%;background:#426a87;border:2px solid white}
    .timeline-item.selected{border-color:#426a87;background:#edf4f8}
    .storyboard{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin-top:18px}
    .storyboard-step{border:1px solid #d9e0e7;border-radius:14px;padding:16px;background:#f9fbfc}
    .storyboard-step h3{margin:0 0 10px}.storyboard-step ul{padding-left:20px}
    .storyboard-step p{margin:8px 0}
    .note,.empty,small{color:#526171}.current{font-size:.85em;font-weight:700}
    .map-plot{width:100%;max-height:360px;background:#e9eef2;border-radius:14px}
    .map-plot circle{fill:#1f587d;stroke:white;stroke-width:2}
    .map-plot text{font-size:13px;fill:#172a3a}
    blockquote{border-left:4px solid #71879a;margin:12px 0;padding-left:14px}
    footer{margin-top:18px;color:#526171;font-size:.9rem}
    @media print{
      body{background:#fff;color:#111}main{max-width:none;padding:0}
      header,.panel{background:#fff;border:0;border-radius:0;padding:12px 0}
      .tabs,.sequence-controls,.reading-controls{display:none!important}
      .panel[hidden]{display:block!important}.panel{min-height:0;break-inside:avoid;page-break-inside:avoid}
      .timeline-item,.storyboard-step{background:#fff;border-color:#bbb;break-inside:avoid}
      a{color:#111;text-decoration:underline}footer{color:#333}
    }
    @media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
    @media(prefers-color-scheme:dark){body{background:#111820;color:#e7edf3}
      header,.panel{background:#1a2632;border-color:#344454}.tab{background:#1a2632;color:#e7edf3}
      .tab[aria-selected=true]{background:#315d80;color:white}.map-plot{background:#263746}
      .timeline-item,.storyboard-step{background:#1d2c39;border-color:#344454}.timeline-item.selected{background:#263c4c}
      .map-plot text{fill:#e7edf3}.note,.empty,small,footer{color:#b7c4d0}}
    """
    script = """
    (() => {
      const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
      const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
      const previous = document.getElementById('previous-section');
      const next = document.getElementById('next-section');
      const counter = document.getElementById('section-counter');
      const readingMain = document.querySelector('main');
      const decreaseText = document.getElementById('decrease-text');
      const increaseText = document.getElementById('increase-text');
      const spacingToggle = document.getElementById('spacing-toggle');
      const readingSize = document.getElementById('reading-size');
      const printStudy = document.getElementById('print-study');
      let fontSize = 1;
      let wideSpacing = false;
      function updateReadingControls() {
        readingMain.style.setProperty('--reading-size', fontSize.toFixed(3) + 'rem');
        readingMain.style.setProperty('--reading-leading', wideSpacing ? '1.9' : '1.6');
        if (readingSize) readingSize.textContent = Math.round(fontSize * 100) + '%';
        if (spacingToggle) spacingToggle.setAttribute('aria-pressed', String(wideSpacing));
      }
      if (decreaseText) decreaseText.addEventListener('click', () => { fontSize = Math.max(0.875, fontSize - 0.125); updateReadingControls(); });
      if (increaseText) increaseText.addEventListener('click', () => { fontSize = Math.min(1.5, fontSize + 0.125); updateReadingControls(); });
      if (spacingToggle) spacingToggle.addEventListener('click', () => { wideSpacing = !wideSpacing; updateReadingControls(); });
      if (printStudy) printStudy.addEventListener('click', () => window.print());
      const guided = Boolean(previous && next);
      let activeIndex = Number(document.body.dataset.activeIndex || 0);
      function activate(index, focus) {
        activeIndex = Math.max(0, Math.min(index, tabs.length - 1));
        tabs.forEach((tab, i) => {
          const selected = i === activeIndex;
          tab.setAttribute('aria-selected', String(selected));
          tab.tabIndex = selected ? 0 : -1;
          panels[i].hidden = !selected;
        });
        if (counter) counter.textContent = String(activeIndex + 1) + '/' + String(tabs.length);
        if (previous) previous.disabled = activeIndex === 0;
        if (next) next.disabled = activeIndex === tabs.length - 1;
        if (focus && !guided) tabs[activeIndex].focus();
      }
      if (guided) {
        previous.addEventListener('click', () => activate(activeIndex - 1, false));
        next.addEventListener('click', () => activate(activeIndex + 1, false));
      } else {
        tabs.forEach((tab, index) => {
          tab.addEventListener('click', () => activate(index, false));
          tab.addEventListener('keydown', event => {
            let target = index;
            if (event.key === 'ArrowRight') target = (index + 1) % tabs.length;
            else if (event.key === 'ArrowLeft') target = (index - 1 + tabs.length) % tabs.length;
            else if (event.key === 'Home') target = 0;
            else if (event.key === 'End') target = tabs.length - 1;
            else return;
            event.preventDefault();
            activate(target, true);
          });
        });
      }
      updateReadingControls();
      activate(activeIndex, false);
    })();
    """
    return (
        f'<!doctype html><html lang="{_e(html_language)}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{_e(heading)}</title><style>{styles}</style></head><body data-active-index="{active_index}"><main>'
        f'<header><h1>{_e(heading)}</h1><p>{_e(_ui(language, "intro", "Explore the story, chronology, places, and evidence at your own pace."))}</p></header>'
        + f'<div class="reading-controls" role="group" aria-label="{_e(_ui(language, "reading", "Reading display"))}">'
        + f'<button id="decrease-text" type="button" aria-label="{_e(_ui(language, "decrease", "Decrease text size"))}">A−</button>'
        + '<output id="reading-size" aria-live="polite">100%</output>'
        + f'<button id="increase-text" type="button" aria-label="{_e(_ui(language, "increase", "Increase text size"))}">A+</button>'
        + f'<button id="spacing-toggle" type="button" aria-label="{_e(_ui(language, "spacing", "Increase line spacing"))}" aria-pressed="false">{_e(_ui(language, "spacing", "Line spacing"))}</button>'
        + f'<button id="print-study" type="button" aria-label="{_e(_ui(language, "print", "Print study notes"))}">{_e(_ui(language, "print", "Print"))}</button></div>'
        + f'<nav class="tabs" role="tablist" aria-label="{_e(_ui(language, "nav", "Learning sections"))}"{" hidden" if guided else ""}>{"".join(tabs)}</nav>'
        + (f'<div class="sequence-controls" aria-label="{_e(_ui(language, "guided", "Guided sequence"))}">'
           f'<button id="previous-section" type="button"{" disabled" if active_index == 0 else ""}>{_e(_ui(language, "previous", "Previous section"))}</button>'
           f'<span id="section-counter">{active_index + 1}/7</span>'
           f'<button id="next-section" type="button"{" disabled" if active_index == 6 else ""}>{_e(_ui(language, "next", "Next section"))}</button></div>' if guided else "")
        + f'{"".join(panels)}'
        + f'<footer>{_e(_ui(language, "footer", "Historical material is limited to the records and evidence supplied in the dataset. The coordinate view is schematic, not a historical boundary map. No quiz or test is included."))}</footer>'
        + f'<script>{script}</script></main></body></html>'
    )
