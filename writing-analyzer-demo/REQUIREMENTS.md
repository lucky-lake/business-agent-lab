# Writing analyzer: product requirements

This file is a copy of the Notion page that Claude Code read in the Week 08 lecture, as the page stood on 2026-11-11 (last edited 2026-11-10 17:16 UTC). The page in Notion is the original. This copy does not change when the page changes.

Status: Draft product requirements, 2026-09-29. Revised 2026-11-11: the writer may ask for a drafted revision with blanks (instructor's decision; the instructor confirmed the assistant's reading of the option on 2026-11-11).

## Purpose

Help people improve requests they write to AI agents. The analyzer points to wording that may need thought, asks focused questions, and suggests cuts or replacements. The writer decides what to change. The writer writes every revision, or asks the analyzer to draft one from the writer's own notes and then completes it. It is a teaching example for Week 4 of Business Agent Design, but a person should also be able to use it outside class.

The product should help the writer retain ownership of the request. A longer prompt is not necessarily a better prompt.

## Core flow

1. The writer enters a request and chooses **Analyze this draft**.
2. The analyzer marks relevant passages when it finds useful feedback. A highlight means that the passage needs a question or more detail. A strike-through means that the analyzer suggests removing or replacing the words. If an important detail is absent, the analyzer puts a separate note beside the draft instead of marking unrelated words.
3. Hovering over or focusing a mark shows its question or suggestion. Clicking or tapping it opens a place to write a note tied to that passage. The writer can also respond to a separate note about missing information. Feedback can be inspected in any order.
4. A blank writing section appears below the reviewed draft. The writer scrolls down and writes a revision. No draft appears unless the writer asks for one (step 5).
5. As an option, after writing notes on the feedback, the writer can choose **Draft a revision from my notes**. The analyzer then writes a draft into the blank section, using only the reviewed draft and the writer's notes. For each question or missing detail that the writer left unanswered, the draft has a visible blank with a short label, not an invented detail. The writer fills the blanks and edits the draft freely.
6. The writer can analyze that revision. Each round stays above the next one on a long page. Earlier writing and feedback remain visible when the writer scrolls up. Only the newest draft is editable.

Notes on the most recently reviewed round remain editable while the writer prepares the next draft. They become read-only when the next draft is analyzed. This timing is a working assumption to test with users.

## Feedback requirements

- Each mark must point to the exact words it discusses and carry one clear question or suggestion. A suggestion may explain a possible change, but it must not apply that change automatically.
- Feedback about an absent detail has no text anchor. Show it as a separate note beside the draft, with a place for the writer's response. Raise it only when the omission could change the result.
- Feedback must be specific to the writer's request. It should identify gaps that could change the result, not enforce a fixed prompt template.
- The analyzer may return no marks when it has no useful feedback. It must not invent a defect to fill the page.
- The page must not present a single quality score or treat contextual uncertainty as a writing error.
- If an analysis fails or returns unusable marks, the writer's text and earlier rounds must remain intact. The page should explain the problem and allow another attempt.

The visual prototypes use fixed example feedback so the two styles can be compared. The working analyzer should instead accept new user-written requests and obtain structured feedback from an LLM through a server-side API. The provider and response format are not yet chosen.

## Saved data

Added 2026-11-11 (instructor's decision to save; the details below are the assistant's draft).

- The server saves each analyzed round to a database: the draft, the feedback returned, the writer's notes, whether the draft began as a drafted revision, the model name, and the time.
- Rounds from one visit share a random session identifier. Nothing identifies the writer, and there are no accounts.
- The page tells the writer, before the first analysis, that drafts and notes are saved.
- If saving fails, the analysis still appears and the writer's text stays intact.
- The browser never receives a database key that can read saved rounds.

## Interface direction

Use the **paper pad** direction. Show ruled paper, a red margin, and a separate place for notes. The digital-pad variant remains a comparison prototype, not the chosen design. Preserve the long-page reading order rather than returning to the earlier split-desk view.

The page should work with a keyboard and on touchscreens. Hover cannot be the only way to read feedback. Motion should clarify a deliberate move to the next draft; it must not animate text while the writer is reading. Respect reduced-motion settings.

## Outside the current scope

- Drafting a revision that the writer did not ask for, or silently applying suggestions.
- Inventing a detail the writer did not give. A drafted revision leaves a blank instead.
- Running the task described in the request.
- General grammar correction or grading English prose.
- Requiring every request to cover 5W1H or reach a target length.
- User accounts, and showing a writer their history on a later visit. Rounds remain visible during the current session.

## Acceptance checks

1. A new request can receive multiple independent marks, and each mark opens the correct feedback and note. Feedback about a missing detail appears beside the draft without a false highlight.
2. Both questions and suggested cuts or replacements are visually and semantically distinct.
3. A writer can revise, analyze again, and scroll back through earlier read-only rounds.
4. No AI-written text appears in the next draft unless the writer chooses **Draft a revision from my notes**. A drafted revision uses the writer's notes, contains one labelled blank for each unanswered question or missing detail, and invents no detail. The option is unavailable until the writer has written at least one note. A draft with unfilled blanks cannot be analyzed.
5. Keyboard and touch users can inspect marks and write notes without relying on hover.
6. Empty input, no useful feedback, network failure, and invalid model output have clear states that preserve the writer's text.
7. After a round is analyzed, the database holds one row with that round's draft, feedback, and notes. A failed save does not block the writer. The page states that drafts are saved.

## Open decisions

- What kinds of gaps warrant feedback, and how many marks are useful in one round?
- Which model, structured response format, and validation method should the working version use?
- The server now retains request text (see Saved data). What notice, retention period, and deletion method are needed before people outside the class enter real requests?
- Which requests and expected feedback will form the initial evaluation set?
