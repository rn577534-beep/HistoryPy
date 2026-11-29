# Interactive learning HTML renderer

\`render_learning_path_html(path)\` turns the JSON-ready output of
\`create_learning_path()\` into a responsive, self-contained HTML study page.

\`\`\`python
from pathlib import Path
from historypy import create_learning_path, render_learning_path_html

path = create_learning_path(dataset, "event-001")
html = render_learning_path_html(path)
Path("history-lesson.html").write_text(html, encoding="utf-8")
\`\`\`

The page has keyboard-accessible tabs for all seven learning sections, a
schematic plot of recorded coordinates, chronology, contemporaneous events,
storyboard, and linked evidence. It uses no external JavaScript, fonts,
analytics, or map tiles. Text from the dataset is HTML-escaped, and source
links are restricted to HTTP(S).

The coordinate plot is not a basemap or a historical boundary reconstruction.
Missing data is labelled rather than filled in. The page has no quiz, test,
score, grading, or assessment controls.
