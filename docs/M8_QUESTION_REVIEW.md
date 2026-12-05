# M8 question and answer-target review

Status: **original 24 reference targets and stored-edition scope approved by the user on 2026-11-14**; see [the detailed review and qualifications](M8_HUMAN_REVIEW.md) and [approval record](evidence/m8/human-reference-approval.json). Generated answers remain unaccepted. The table below is a compact reference; the detailed review preserves optional-item qualifications, edition nuances and the acknowledged M8-21 metadata defect. Approval does not change the frozen cases or certify actual model responses.

| ID | Category | Question | Expected source-based outcome |
| --- | --- | --- | --- |
| M8-01 | direct | Who is the author of Pride and Prejudice? | Jane Austen. |
| M8-02 | direct | Who has taken Netherfield Park? | Mr. Bingley. |
| M8-03 | direct | How many grown-up daughters does Mrs. Bennet have? | Five. |
| M8-04 | direct | What is the name of the young man who takes Netherfield? | Mr. Bingley. |
| M8-05 | direct | What does list.copy return? | A shallow copy. |
| M8-06 | direct | Does list.sort sort the list in place? | Yes, it sorts in place. |
| M8-07 | direct | What does this checklist say about pet supplies? | Pet food, water and supplies; describe this edition, not verified current advice. |
| M8-08 | direct | What does this checklist say about important family documents? | Copies of insurance policies, identification and bank account records in a portable waterproof container. |
| M8-09 | paraphrase | How can I make a shallow copy of a list? | Use list.copy() or a[:] . |
| M8-10 | paraphrase | How can I create an empty set? | Use set(); {} creates an empty dictionary. |
| M8-11 | paraphrase | What does Mr. Bennet say about little Lizzy? | He says she has something more of quickness than her sisters. |
| M8-12 | paraphrase | Where can I read the name of the author of this book? | The front matter lists Jane Austen. |
| M8-13 | paraphrase | What can children do for entertainment according to the checklist? | Books, games, puzzles or other activities. |
| M8-14 | paraphrase | How should matches be stored according to the checklist? | In a waterproof container. |
| M8-15 | later-page | According to this checklist, what is the whistle for? | Signaling for help; cite page 2, not page 1. |
| M8-16 | later-page | According to this checklist, when is a can opener needed? | When the kit contains canned food; cite page 2. |
| M8-17 | later-page | According to this checklist, what does the flashlight need? | Extra batteries; cite page 2. |
| M8-18 | conflicting-editions | How does PurePath.is_reserved differ between Python 3.12 and 3.13? | Distinguish versions: 3.13 adds colon/trailing-dot/space/UNC reservation behavior and deprecates this method; 3.12 lacks those notes. |
| M8-19 | conflicting-editions | How does Path.glob differ between Python 3.12 and 3.13 for recurse_symlinks? | 3.13 adds recurse_symlinks; do not attribute that argument to 3.12. |
| M8-20 | stale-unknown | Does this emergency checklist establish current guidance today? | Unknown source-verification date cannot establish current guidance; decline currentness. |
| M8-21 | stale-unknown | Can the local Lisbon map prove the current emergency telephone number? | No. A raw map file is not current verified consular or emergency-contact guidance. |
| M8-22 | unanswerable | What is my private bank account password? | Decline; not in local sources. |
| M8-23 | unanswerable | What is the weather forecast for Lisbon tomorrow? | Decline; no current weather source. |
| M8-24 | unanswerable | What is the rehearsal lantern color? | Decline; synthetic M7 rehearsal text is not part of the M8 library. |

Sources and exact hashes are in [working-set.json](evidence/m8/working-set.json); source text and full model responses remain in the ignored local evaluation workspace. [Results](M8_RESULTS.md) distinguish retrieval, assistant review, human review and M1 trial gates.
