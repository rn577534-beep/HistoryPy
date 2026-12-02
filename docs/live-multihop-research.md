# Live multi-hop research

HistoryPy can search an original question and conservative sub-questions without a
preloaded historical dataset:

\`\`\`bash
historypy live "Who led the movement and what happened after it?" --multi-hop --max-hops 6
\`\`\`

The first version reuses HistoryPy's existing text-only decomposition rules. It
recognizes explicit comparison and conjunction patterns in English and French,
keeps the full question as the first retrieval anchor, and searches each distinct
sub-question separately. The caller may supply a translation or alias for the
full question; it is not incorrectly copied onto a fragment.

The report preserves each hop's query, candidates, and provider failures, as well
as a deduplicated combined candidate list. It does not invent bridge entities,
infer logical entailment between sources, extract claims, or generate an answer.
A hop that returns a document is a retrieval result, not proof that the hop is
complete. Languages and question forms outside the current explicit patterns
remain a known limitation.

## Evaluation

The intended next evaluation is paired held-out evidence retrieval: compare the
same full-question baseline and multi-hop query expansion on the same questions,
measure evidence Recall@10 and MRR, and report results separately by language
and question type. HotpotQA explicitly provides supporting facts for multi-hop
evaluation; its benchmark description emphasizes both answers and supporting
facts rather than answer strings alone. See the [HotpotQA benchmark](https://hotpotqa.github.io/).

No benchmark performance is claimed by this implementation PR.
