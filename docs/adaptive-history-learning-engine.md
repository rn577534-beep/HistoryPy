# Adaptive History Learning Engine

HistoryPy provides `create_learning_path(dataset, event_id)` to turn a
researcher-curated event into a learner-controlled seven-part study journey.
It builds on `learning_experience_data()`; it does not generate new historical
claims or replace source criticism.

## Quick start

```python
from historypy import (
    LearningPreferences, create_learning_path, load_dataset,
)

dataset = load_dataset("research-dataset.json")
preferences = LearningPreferences(
    preferred_formats=("story", "map", "timeline"),
    language="bn",
)
path = create_learning_path(
    dataset,
    event_id="event-001",
    preferences=preferences,
    study_minutes=25,
)

for card in path["learning_path"]:
    print(card["title"], card["recommended_minutes"], card["available"])
```

## What the engine does

- Builds seven connected sections: story, historical mystery, map, timeline,
  events elsewhere, storyboard, and evidence explorer.
- Lets learners state a preferred starting format. This is a flexible
  presentation preference, not a fixed or scientifically diagnosed learning
  style. Learners can switch formats when the preference allows it.
- Allocates a suggested time budget across the seven sections.
- Offers optional revisits at 1, 3, 7, 14, and 30 days. These revisit the
  original material; they are not quizzes, scores, or graded assessments.
- Marks sections with limited data as unavailable or sparse rather than
  fabricating missing historical material.

## Assessment lock

The assessment object remains locked and unavailable. Quiz & Challenge is
not created or exposed by this engine. It is only to be implemented after a
learner explicitly says **"আমাকে টেস্ট কর"**.

## Integrity and limitations

- The engine reorganizes existing curated records; it does not independently
  verify historical truth or source authenticity.
- It does not infer causes, consequences, missing facts, or undocumented scenes.
- A review schedule is a learning aid, not a guarantee of retention or exam
  performance.
- The preferred format is a user choice, not evidence that one modality is
  universally better for that learner.
- The language preference is recorded for a future presentation layer; this
  data engine does not automatically translate historical source text.
