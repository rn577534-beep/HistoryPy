# Student-facing visual history learning

HistoryPy can compose a researcher-curated dataset into a seven-part learning
view for one recorded event:

1. **Story** — the event summary, recorded context, and tags.
2. **Historical mystery** — inquiry prompts plus claims explicitly linked to the event.
3. **Map** — only places explicitly linked to the event; coordinates are labelled
   as recorded coordinates, not reconstructed historical borders.
4. **Timeline** — event chronology that preserves date precision, calendar, and
   uncertainty.
5. **What happened elsewhere?** — other events are included only when their
   explicit date intervals overlap, their calendars match, and they have distinct
   recorded places. An empty result is not evidence that nothing else happened.
6. **Complete visual storyboard** — background, event, recorded people and places,
   claims/evidence counts, and open research questions.
7. **Evidence explorer** — linked claims, support/contradiction relations, source
   metadata, and locators or quotations when recorded.

The builder does not infer causal relationships, consequences, event links, or
missing dates. Researchers must add sourced claims and explicit relationships.
A source link is not proof of authenticity or truth.

## Python API

```python
from historypy import load_dataset, learning_experience_data

dataset = load_dataset("research-dataset.json")
view = learning_experience_data(dataset, event_id="event-001")
```

The returned structure is JSON-ready and can power a custom interactive
frontend, mobile app, map, timeline, or classroom platform. Existing
`render_visualization_html` remains available for the general research graph,
timeline, and coordinate-plot report.

## Assessment is intentionally separate

This seven-part learning view contains no quiz, score, grading, or test control.
An assessment experience should only be initiated after the learner explicitly
asks to be tested. This release does not silently start or insert a test.

## Limitations

- "Elsewhere" is constrained to events in the same dataset and comparable,
  explicitly bounded intervals on the same named calendar.
- Places without coordinates are still listed but cannot be plotted on a map.
  No geocoding or map tiles are silently fetched.
- The storyboard is a structured visual outline, not an automatically verified
  historical reconstruction.
- Historical interpretations remain subject to source criticism and human review.


## Learner preference behavior

- The HTML view opens on the learner's valid `recommended_start` section rather
  than always forcing the story tab. Invalid or missing values safely fall back
  to the story.
- The document language follows the declared learner language when it is
  Bengali (`bn` / `bn-BD`) or English; unsupported values fall back to English.
- This language setting labels the interface document for assistive technology.
  It does not silently translate historical source text or dataset content.


## Bengali learner interface

The HTML renderer supports Bengali interface labels when the learner language is
`bn` or begins with `bn-`. It localizes the seven navigation labels and the
main interface headings while preserving dataset-authored historical text,
quotations, source titles, and evidence notes verbatim. The document language
is also set for assistive technologies. English remains the fallback.


## Learner-selected study route

The ordered `preferred_formats` preference defines the beginning of the
learning route. Remaining sections are appended in the standard order, so a
learner can choose an evidence-first, map-first, timeline-first, or other route
without losing access to any of the seven sections. The HTML navigation follows
that same route and opens on its first selected section. This changes
presentation order only; it never changes evidence or historical conclusions.


## Visual chronology and storyboard

The HTML learner view renders the chronology as a vertical timeline with the
selected event highlighted. It preserves the recorded date strings and does
not invent intermediate dates. The storyboard is rendered as responsive cards:
plain-text context remains text, recorded people/places become named records,
and claim/evidence summaries remain structured lists and counts. Missing
records remain visibly empty rather than being filled with imagined scenes.


## Dated memory revisits

`build_memory_review_schedule(study_date)` turns the optional 1/3/7/14/30-day
review rhythm into explicit calendar dates and names the learning sections to
revisit at each point. It accepts an ISO date or a Python date/datetime and
returns data only; it does not send notifications, store learner data, ask quiz
questions, score answers, or guarantee retention. The schedule is optional and
non-graded.


## Command-line learner experience

Generate a standalone HTML study experience from a dataset event:

```bash
historypy learn dataset.json EVENT_ID --language bn --output study.html
```

Choose a route by repeating `--section` in the preferred order, for example
`--section map --section timeline --section story`. All seven sections remain
available. Use `--format json` to export the structured learning path instead
of HTML. The command does not fetch or invent historical facts; it renders the
records already present in the dataset. Bengali interface labels do not
translate source quotations or English dataset content.


For a guided, sequential reading experience without direct section switching,
add `--guided`:

```bash
historypy learn dataset.json EVENT_ID --language bn --guided --output study.html
```

The learner moves through the chosen route with Previous/Next controls. Without
`--guided`, all seven section tabs remain directly selectable.


## Accessible reading display controls

The standalone HTML learner view includes accessible controls to increase or decrease
reading text size and toggle wider line spacing. These controls affect only the
currently open document, use bounded size steps, and do not save or transmit learner
preferences.


## Print-friendly study notes

The HTML view includes a print action and print stylesheet. Printing hides interactive
navigation controls and expands all seven study sections so the learner can keep a
paper copy or save a PDF through the browser's print dialog. Source text and recorded
evidence remain unchanged; print output does not add inferred facts.
