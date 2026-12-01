# Agent guide for this repo

This repo is the working record for a commercial loan origination system (LOS) replacement at a ~$3B community bank. The hard deadline is **2029-03-11**, when the GlobalWave contract ends. The front end in `site/` reads everything from `site/data/*.json`.

## Rules for updating information

- **Separate what we know from what we think.** Anything about vendors, pricing, product capabilities, or regulation goes in `site/data/claims.json`. Each item states, in our own words, what we currently think (`think`), how sure we are (`confidence`), the open question if any (`learn`), how we'll answer it (`how`), and the `owner`. The site shows these as "What we think" and "What we need to learn". Never set `confidence` to `confirmed` without a source (URL, vendor document, contract, or a named person at the bank) recorded in `sources` and a `checked` date. When a question is answered, update `think`, set `learn` to `null`, and record the source.
- Write items as the team's view, not as a critique of the source document. Keep the source's original wording in `origin` for traceability only.
- **Bank facts** (assets, portfolio, systems, staffing) come from bank staff. Record who said it.
- **Do not invent** vendor names, prices, timelines, contacts, or regulatory dates. If something is unknown, say so and add an action to find out.
- **Decisions** are recorded in `decisions.json` only when a person or group made them: fill `outcome`, `decidedBy`, `decidedOn`, and set `status: "decided"`.
- Keep `project.json` → `updated` set to the date of the latest meaningful data change.
- Write plainly. The site is read by bankers, not engineers.

## Data conventions

- Dates are ISO `YYYY-MM-DD`.
- IDs are stable and never reused: claims `C##`, decisions `D##`, risks `R##`, actions `A##`, survey questions `Q##`.
- Claim confidence is one of: `confirmed`, `likely`, `unsure`.
- Decision status: `open`, `proposed`, `decided`, `deferred`. Action status: `open`, `in-progress`, `done`. Risk likelihood and impact: `low`, `medium`, `high`.
- Kickoff slide blocks reference other data by ID (`questions.ids`, `decision.id`); `scripts/validate.py` checks these.

## Surveys

The staff questionnaire lives in `site/data/surveys.json`: one question bank, each question tagged with the roles that get it. The site only displays the questions; Microsoft Forms collects the answers. After changing questions, run `python3 scripts/export_forms.py` to regenerate the build sheets in `docs/surveys/` (see its README). Never renumber or reuse a `Q##`: the `[Q##]` prefix in each Forms title is how answers are matched. Keep each role's survey short (20 questions at most) and keep a question only if its answer will change a requirement or a vendor demo. A question that is cut for length or saved for later moves to `parked` in `surveys.json` (with its reason), and one that was deleted after review is listed in `retired`; neither ID is ever reused. `scripts/validate.py` checks this. Loading a Forms export with `scripts/import_responses.py` is optional.

## Before committing

```sh
python3 scripts/validate.py
node --check site/app.js
node --check site/motion.js
```

## Processing meeting notes

When notes from a meeting land in `docs/` (for example `docs/kickoff/2026-10-07-notes.md`), update the data files to match: decisions made, names assigned in `team.json`, new or changed actions and risks, and any open questions someone answered. Summarize what changed in the commit message.

## Front end

`site/app.js` renders views from the data; `site/motion.js` animates whatever `app.js` renders and must never be required for content to be readable. New number values in the UI can count up by wrapping them with the `cnt()` helper in `app.js`.
