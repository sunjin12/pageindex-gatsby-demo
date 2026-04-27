# Demo queries — Why PageIndex beats vector RAG on long literary works

All queries run against *The Great Gatsby* (Project Gutenberg id 64317).
Run any of them with:

```
python -m src.cli compare "<question>"
```

| # | Question | Why PageIndex wins |
|---|---|---|
| 1 | *How does Nick's perception of Gatsby evolve from Chapter 1 to Chapter 9?* | Requires tracking a perspective across the entire book. PageIndex picks the relevant chapters via reasoning over chapter summaries; vector RAG returns lexically similar fragments and loses the temporal ordering. |
| 2 | *Trace the appearances of the green light and the eyes of Doctor T. J. Eckleburg — cite chapters.* | Symbol-tracking spans many chapters. PageIndex's output cites chapters explicitly; RAG returns chunk indices with no chapter information. |
| 3 | *Compare the party scene in Chapter 3 with the Plaza Hotel confrontation in Chapter 7.* | Section-bounded comparison. PageIndex can deliberately select **only** Chapter 3 and Chapter 7. Vector RAG mixes in unrelated chunks because "party" appears throughout. |
| 4 | *What happens in the final chapter, and how does the ending mirror the opening?* | Structural query (last chapter ↔ first chapter). PageIndex jumps directly to Chapter 1 and Chapter 9 by node reasoning; vector RAG has no notion of "first" or "last". |
| 5 | *List every interaction between Daisy and Gatsby in chronological order, with chapter references.* | Range + ordering + citations. PageIndex preserves chapter order natively in its tree; RAG chunks are returned by similarity score, not chronologically. |
| 6 | *Summarise Tom Buchanan's role across the novel, chapter by chapter.* | Character-arc query. PageIndex visits each chapter's summary and picks the ones in which Tom is prominent; RAG retrieves random Tom-mentioning chunks and over-weights one or two scenes. |
| 7 | *In which chapter does Myrtle die, and what is the immediate aftermath?* | Single-event query — even on this, PageIndex's answer comes back with `(Chapter 7)` whereas RAG returns `chunk #87` (no chapter info). The difference is **traceability**, even when both answers are correct. |

## What to watch for in the output

- **Citations.** PageIndex always cites concrete chapters (e.g. `(Chapter 5)`). The vector-RAG baseline can only cite chunk indices.
- **Coverage.** For multi-chapter questions, PageIndex tends to pick a handful of relevant chapters in chronological order; RAG returns lexical neighbours that may all sit in the same scene.
- **Off-topic retrieval.** Try a query like *"What is the plot of Chapter 6?"* — PageIndex goes straight to Chapter 6, while RAG often surfaces "party" chunks from elsewhere in the book.
