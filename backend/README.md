# Puja Guide: backend

Python API for the Puja Guide app. It holds the verified content library, answers questions only from priest-reviewed records (with citations), sends anything it can't answer to a priest review queue, serves guided puja sessions, and handles the beta: invite codes, daily question limits, feedback and usage stats.

> **Sample content is a placeholder.** Everything in `data/sample_content.json` (and the starter `data/content.json`) is marked `draft` and hasn't been reviewed by a priest. Replace it with priest-written content before inviting families.

For setup, adding content and deployment, see the main README one folder up.

## How it fits together

```
puja_guide/
  config.py         settings from environment variables (see .env.example)
  models.py         database tables: content, review queue, waitlist, usage, events, feedback
  traditions.py     the user's tradition profile and matching rules
  seed.py           loads or replaces content from JSON
  content_sheet.py  converts the content spreadsheet <-> content JSON, with checks
  retrieval.py      turns visible records into chunks; BM25 search filtered by tradition
  guardrails.py     question checks (deity role-play, astrology, medical, caste/politics)
                    and answer checks (must cite sources, no deity voice)
  llm.py            prompt + Claude API client (plain HTTPS) + offline client
  answer.py         the Ask pipeline
  beta.py           invite codes, daily limits, events, stats
  content.py        puja lists, guided sessions, festivals
  api.py            FastAPI endpoints
data/content.json          the content the hosted server loads on every start
data/sample_content.json   draft sample library
templates/                 the content spreadsheet template
tests/                     pytest suite (set TEST_DATABASE_URL to run it on Postgres)
```

**Ask pipeline:** check the invite code and daily limit → guard the question → check the tradition is live → retrieve records for that tradition → if nothing verified matches, log a gap for priests and say so → otherwise Claude answers only from those records → check the answer cites real sources and doesn't speak as a deity → return it with citations.

**Content workflow:** every record moves `draft` → `priest_reviewed` → `live`, set in the spreadsheet's status column. With `ALLOW_DRAFT_CONTENT` off, only `live` records reach users.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health`, `/config` | Open: server check, and whether an invite code is needed |
| GET | `/invite/check` | Checks the `X-Invite-Code` header |
| GET | `/regions` | Traditions for the selector; `is_live=false` = coming soon |
| GET | `/pujas` | Pujas with a version for the user's tradition |
| GET | `/pujas/{id}/session` | Guided session: meaning, samagri, steps, mantras in the chosen script |
| GET | `/festivals` | Festivals for the user's tradition |
| POST | `/ask` | Ask a question (optionally mid-puja with `puja_id` + `step_order`) |
| POST | `/report` | "Report a problem" on an answer |
| POST | `/events` | `puja_started` / `puja_completed` (beta metrics) |
| POST | `/feedback` | Rating (1–5) and/or message |
| POST | `/waitlist` | Join the waitlist for a coming-soon tradition |
| GET | `/review/stats` | Beta metrics (review key) |
| GET | `/review/feedback` | All feedback (review key) |
| GET | `/review/queue` | Gaps and reports for priests (review key) |
| GET | `/waitlist/demand` | Signups per tradition (review key) |
| POST | `/review/items/{id}/resolve` | Close a review item (review key) |
| POST | `/review/records/{type}/{id}/status` | Change a record's status (local use; in production use the sheet) |

App endpoints need the `X-Invite-Code` header when `INVITE_CODES` is set. Review endpoints need `X-Review-Key` when `REVIEW_API_KEY` is set. Profile query parameters on the GET endpoints: `region`, `sub_region` (`telangana`/`andhra`), `sampradaya`, `script` (`transliteration`, `english`, `original`).

## Next steps after the beta

- **Panchang:** compute tithi, nakshatra and festival dates by location (Swiss Ephemeris via `pyswisseph`, or `skyfield`). Check the licence before commercial use.
- **Better retrieval:** swap BM25 for embeddings in Postgres + pgvector once the library grows.
- **User accounts:** save profiles, family customs and puja history across devices.
- **App store versions:** build with Expo EAS for TestFlight and Google Play.
