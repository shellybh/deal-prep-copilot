# Deal-Prep Copilot

[![CI](https://github.com/shellybh/deal-prep-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/shellybh/deal-prep-copilot/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**English** · [עברית](#עברית)

An AI research assistant for B2B meetings. You give it a company name and the meeting type, and about three minutes later you get a briefing in Hebrew or English. It has a one-page summary and a 12-section appendix, and every fact points to a source: either a web page or a document from the seller's own knowledge base.

## Demo

**Live demo:** [deal-prep-copilot.streamlit.app](https://deal-prep-copilot.streamlit.app/). Sample briefings open without an access code. Live runs need one (ask me), because the demo runs on free-tier quotas. If the app has been idle it shows a sleep screen: click "Yes, get this app back up!" and it is ready in about 30 seconds.

**1-minute video** (narrated walkthrough: a live run, an English and a Hebrew briefing, and the architecture):

https://github.com/user-attachments/assets/fb1dc1e1-28fb-47b4-8f5e-72aecbc0eefa

[Download the MP4](docs/video/deal-prep-copilot-demo.mp4) (3 MB) if the player doesn't load.

![Browsing the sample briefings: English, then Hebrew (right-to-left), then the glossary](docs/images/demo.gif)

> **Where it started.** This began as a demo project in an AI developer course. The course supplied the initial idea, the initial prompt, and the demo dataset: NexaStream's internal documents, the competitor battle cards and the CRM export. I designed and wrote the architecture, the agents, the research and RAG pipelines, the evaluation, the demo mode and all the decisions in [`DECISIONS.md`](DECISIONS.md). I used Claude Code as an AI coding assistant during development; the design decisions were mine to make and approve.

### Screenshots

**The form and the sample briefings.** Visitors without an access code see the samples; a code holder also sees the briefings from their own session.

![The home page: meeting form, demo scenario and the sample briefings in the sidebar](docs/images/home.png)

**A live run in progress.** Each stage reports what it found as it finishes: sources, Tavily credits, research rounds and internal excerpts.

![A live run: identification, web, competitor and internal research done, strategic analysis running](docs/images/progress.png)

**An English briefing.** A one-page summary, then the 12-section appendix. Every line ends with its sources, and analysis is labeled as such.

![An English sample briefing for a strategic partnership meeting with Snowflake](docs/images/briefing-en.png)

**A Hebrew briefing, right-to-left.** Meeting strategy, recommended questions and next steps, each marked as a recommendation and cited.

![A Hebrew sample briefing, rendered right-to-left: meeting strategy, questions and next steps](docs/images/briefing-he.png)

**Sample output** (saved runs, readable without any keys): [QuantaLake, English](evals/agent_runs/2026-11-25_quantalake_en_sales_ui.md) · [monday.com, Hebrew](evals/agent_runs/2026-11-25_monday_he_sales_ui_v2.md)

## How it works

1. **Identifies the company** from the web or the knowledge base. It stops and asks for the website instead of guessing, and a fictional company comes back as "not identified".
2. **Research Agent** (tool-calling, `gemini-3.5-flash-lite`):
   - hybrid search over internal documents (pgvector + Postgres full-text, combined with RRF)
   - web research in Hebrew and English through Tavily, with a credit cap
   - competitor sources

   Each source gets a credibility tier (1 official … 4 other) and a publish date. A date is never guessed.
3. **Completeness check in code.** It runs a bounded extra round only for searches that never ran.
4. **Analysis & Writing Agent** (`gemini-3.5-flash`): opportunities and risks with importance and rationale, a meeting strategy, questions and next steps. The analysis is tailored to the meeting type (sales or partnership).
5. **Quality checks**:
   - a fact without a valid source is relabeled *unverified*
   - uncited analysis is dropped
   - Hebrew words partly written in Arabic letters are fixed
   - a small-model judge removes generic statements ("the market is competitive")

The briefing labels every item: fact, internal document, user-provided, AI analysis or AI recommendation, plus low confidence and conflicting sources. Gaps go under *Missing information* instead of being filled in.

### Architecture

```mermaid
flowchart TB
    UI["Streamlit UI<br/>demo mode: samples, access code, daily cap"] --> G

    subgraph G["LangGraph orchestrator"]
        direction LR
        I[Identify company] --> R[Research Agent]
        R --> C{Complete?}
        C -- "searches missing" --> X[Extra round] --> C
        C -- yes --> A[Analysis]
        A --> W[Writer<br/>fallback: small model on 503 / quota]
        W --> Q[Quality checks<br/>+ generic judge]
    end

    G <--> KB[("Supabase<br/>pgvector + FTS hybrid_search<br/><i>Research Agent</i>")]
    G <--> T["Tavily web + news<br/><i>Research Agent</i>"]
    G <--> LLM["Gemini flash / flash-lite<br/><i>all agent steps</i>"]
    G --> DB[("Supabase<br/>runs, stages, briefings,<br/>sources, claims, usage")]
```

- **Two agents, not six.** The brief described an orchestrator plus five specialists. I merged them into two agents with Pydantic contracts at every boundary, so they can be split again later. The reasons are in D36.
- **Every run is persisted stage by stage** (7 stages × 5 statuses), with retries. A failed stage gives a partial briefing that is marked as incomplete, not a crash.
- **Usage logging:** tokens per LLM call and Tavily credits per research step.

More detail is in [`ARCHITECTURE.md`](ARCHITECTURE.md): the "as built" sections, §6.0 onwards.

## Evaluation

I ran the same 7 companies through the Phase 2B single agent (the baseline) and through the two-agent graph, with Tavily results cached so both modes saw the same sources (`evals/agent_eval.py`, logged in [`TESTING.md`](TESTING.md)).

| Company (language, meeting) | 2B: bullets / cited % | Graph: bullets / cited % (claims) | Generic statements, median of 3 judge runs (2B → graph) |
|---|---|---|---|
| Snowflake (en, sales) | 21 / 86 | 51 / 98 | 3 → 2 |
| monday.com (he, sales) | 19 / 95 | 55 / 95 | 3 → 3 |
| QuantaLake (en, sales, KB only) | 21 / 95 | 49 / 94 | 0 → 2 |
| Wix (he, partnership) | 15 / 100 | 60 / 98 | 0 → 7 |
| Siemens (en, partnership) | 12 / 100 | 62 / 98 | 0 → 2 |
| Databricks (he, sales) | 21 / 81 | 55 / 96 | 1 → 4 |
| Zorbex Dynamics (fictional) | not identified ✓ | not identified ✓ | – |

_Graph cited % counts claim lines only (`cited_pct_main`). Each insight also has "why it matters", "how to address" and rating sub-lines that share the citation of their title line; counting those as uncited, the graph's rate is 65–92% (QuantaLake 65, monday.com 75, Databricks 80, Wix 82, Snowflake 92, Siemens 92). Both numbers are in `evals/results/`._

**How I read it:**
- The graph writes 2.5–4× more content with a similar citation rate on claims: up to 2 points lower for QuantaLake, Wix and Siemens, the same for monday.com, and 12–15 points higher for Snowflake and Databricks.
- It adds what the baseline lacks: an existing-relationship check from the CRM, risks, a meeting strategy and questions.
- It costs about 4× the tokens and takes 1.5–3 minutes instead of under 1 minute.
- **The generic-statement judge is noisy.** Wix scored 9 / 0 / 7 on the *same* text, so I don't rank the two modes by that column.

There is also a retrieval eval: hit@1, hit@5, MRR and answer@5 for hybrid vs semantic vs keyword search, across chunking strategies (`evals/retrieval_eval.py`).

**Does the cited source actually support the claim?** `cited %` only checks that a line has a citation. So I sampled 20 cited lines from the six graph briefings above (17 facts, 3 untagged analysis lines) and compared each with the text the agent saw for its sources (cached web snippets or the knowledge-base section). **14 supported, 6 partially supported, 0 unsupported.** No invented facts or wrong citations; the partial cases are drift: a company quote turned into an industry trend, an article date used as the announcement date, non-Fortune-500 customers given as Fortune 500 examples, and untagged "why it matters" lines that overstate. The check was done by Claude in a development session (not by the pipeline's own model), once, on n = 20 (`evals/faithfulness_sample.py`, `evals/results/20261130-faithfulness_check.json`).

## Limitations

- **Analysis sub-lines carry no tag of their own:** "why it matters" lines under an opportunity or risk can read as facts, and the faithfulness check found them the most likely to overstate.
- **Industry Overview** is often generic: the judge doesn't check that section.
- **The latest financials** are sometimes a year old.
- **Facts backed only by tier-4 sources** (for example a headquarters city) are marked low confidence.
- **News varies between runs:** live runs aren't cached.
- **Hebrew wording** has occasional typos.
- **The competitor section** sometimes lists our own competitors even when the target company has no link to them.
- **Two request fields** (`compare_with` and `focus`) are accepted but not used by the agents yet.
- **The extra research round is covered by unit tests only:** in every live run so far the first round already met the completeness criteria, so the extra round never triggered.
- **If both flash and the flash-lite fallback fail at the writing step**, the run ends as failed with no briefing shown. The research is saved in the database, but the UI doesn't show a partial briefing for this case. (If analysis fails, the UI does show a partial briefing.)
- **The retrieval eval is saturated:** 18 queries, written from the same documents they search (hybrid scores 1.0 on every metric). It catches regressions but doesn't show real-world recall; a harder, independently written query set is future work.

## How it copes with free-tier limits

Everything runs on free tiers with no credit card. The tightest limit is Gemini flash at **20 requests per day**, and rejected requests count too.

- **Model per role (D41):**
  - the research tool loop runs on flash-lite (500 requests per day)
  - only analysis and writing use flash, so a run needs about 2 flash calls
  - a daily-quota 429 is not retried, and the SDK's silent retries are turned off for flash
- **Fallback writer:** if flash returns 503 "high demand" on every writing attempt, or has used up its daily quota, the writer tries once on flash-lite. The briefing then says it was written by the fallback model, instead of losing the research already paid for.
- **Public demo mode (D39):**
  - visitors read pre-generated sample briefings, which costs nothing
  - a live run needs an access code
  - a site-wide daily cap is counted atomically in Postgres (`claim_demo_run`) and resets with the Gemini quota
  - fail closed: no code configured, or no counter reachable, means no live runs
- **Tavily credits:** each run has a credit cap by depth (Quick 8, Standard 20, In-depth 40), and eval runs use a response cache.
- **Supabase keepalive:** free projects pause after about a week idle. A GitHub Actions workflow makes one read-only call three times a day.

## Key design decisions

The full log with context and alternatives is in [`DECISIONS.md`](DECISIONS.md).

- **D33:** a working single agent first, then the knowledge-base management API.
- **D36:** two agents instead of six, built so they can be split again later.
- **D37:** Hebrew + English search with a Tavily credit budget per depth.
- **D38:** a portfolio MVP scope. Editing, PDF export and organization management were moved to future work.
- **D40:**
  - the completeness check runs in code with no LLM call
  - meeting-type tailoring is config injected into one prompt per role
  - the generic-statement check is a small-model judge, because the prompt rule alone was ignored
- **D41:** a model per role, after measuring the free-tier quotas.

## Tech stack

| Layer | Technology |
|---|---|
| UI | Streamlit (Community Cloud) |
| Agents | LangGraph, LangChain, Pydantic contracts |
| LLM + embeddings | Google Gemini (AI Studio free tier): `gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-001` (1536 dims) |
| Web research | Tavily |
| Database | Supabase: Postgres + pgvector + full-text search, RLS, versioned SQL migrations |
| Backend extras | FastAPI knowledge-base API with roles and RLS, plus a DB-backed job queue for ingestion (built in the early phases, not used by the demo UI) |
| Tests / CI | pytest (283 unit tests, plus integration tests against a dev project), gitleaks, GitHub Actions |

## About the demo data

The knowledge base holds synthetic internal documents of **NexaStream**, a fictional analytics company. The course provided them:
- pricing guides
- competitor battle cards
- customer case studies
- sales playbooks
- a small CRM export of past deals ([`crm_historical_win_loss_data_2025_2026.csv`](crm_historical_win_loss_data_2025_2026.csv)), indexed as a regular searchable document

Every briefing is written from NexaStream's point of view. The external research is real, through Tavily, and the internal facts come from these synthetic documents. In a real deployment, an organization would load its own documents through the knowledge-base API or `backend/ingest_data.py`.

## Run it locally

Windows, Python 3.12:

```
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env          # fill in Gemini, Tavily and Supabase keys
```

macOS / Linux, Python 3.12:

```
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env            # fill in Gemini, Tavily and Supabase keys
```

1. **Database:** apply `supabase/migrations/` in order (`supabase link --project-ref <ref>`, then `supabase db push`).
2. **Knowledge base:** `cd backend` and `python ingest_data.py`. It indexes `rag_knowledge_base/` and the CRM CSV, and it is safe to re-run.
3. **UI:** `streamlit run app.py` from the repo root. Set `DEMO_MODE=off` in `.env` for local development. Without it, demo mode is on and live runs need a code.
4. **CLI:**
   - from `backend/`: `python agent.py --company "monday.com" --website monday.com --country Israel --language he`
   - add `--single` for the 2B baseline
   - exit code 3 means the company wasn't identified
5. **Tests:** `cd backend`, then `python -m pytest -q` for the unit tests. Add `-m integration` to run them against a real Supabase dev project.

Deployment is described in [`deployment_guide.md`](deployment_guide.md).

## Future work

- **Agents:** split the Research Agent into parallel internal / web / competitor agents (D36).
- **Briefings:** editing with an immutable original, version comparison, PDF export (a Hebrew RTL spike passed), follow-up research.
- **Product:**
  - an organization profile and personal profiles
  - templates
  - an admin settings UI with versions and rollback
  - feedback and claim reports
  - per-user quotas and cost views
- **UI:**
  - a React frontend: a skeleton was built and set aside for Streamlit (D39)
  - a knowledge-base management screen: the API exists
- **Ingestion:** OCR for scanned PDFs.

## License

Code: [MIT](LICENSE). The demo dataset (`rag_knowledge_base/` and the CRM CSV) came from the course and is not covered by the license.

---

This was developed in a private repository in November 2026 and published here with a condensed history.

---

<div dir="rtl">

# עברית

[English](#deal-prep-copilot) · **עברית**

עוזר מחקר מבוסס AI לפגישות B2B. מזינים שם חברה וסוג פגישה, ותוך כשלוש דקות מקבלים תדריך בעברית או באנגלית: סיכום של עמוד אחד ונספח של 12 פרקים, וכל עובדה מפנה למקור: דף אינטרנט או מסמך ממאגר הידע של המוכר עצמו.

## הדגמה

**הדגמה חיה:** [deal-prep-copilot.streamlit.app](https://deal-prep-copilot.streamlit.app/). תדריכי הדוגמה נפתחים בלי קוד גישה. הרצה חיה דורשת קוד (אפשר לבקש ממני), כי ההדגמה רצה על מכסות חינמיות. אם האפליקציה לא הייתה בשימוש זמן מה, יופיע מסך שינה: לוחצים על "Yes, get this app back up!" והיא מוכנה תוך כ-30 שניות.

**סרטון של דקה** (הדרכה מוקראת: הרצה חיה, תדריך באנגלית ותדריך בעברית, והארכיטקטורה): [לצפייה בסרטון](https://github.com/user-attachments/assets/fb1dc1e1-28fb-47b4-8f5e-72aecbc0eefa) · [הורדת ה-MP4](docs/video/deal-prep-copilot-demo.mp4) (3 MB).

![דפדוף בתדריכי הדוגמה: אנגלית, אחר כך עברית (מימין לשמאל), ואז מילון המונחים](docs/images/demo.gif)

> **איך זה התחיל.** הפרויקט התחיל כפרויקט הדגמה בקורס מפתחי AI. הקורס סיפק את הרעיון הראשוני, את הפרומפט הראשוני ואת נתוני ההדגמה: המסמכים הפנימיים של NexaStream, כרטיסי הקרב מול מתחרים וייצוא ה-CRM. את הארכיטקטורה, הסוכנים, צינורות המחקר וה-RAG, ההערכה, מצב ההדגמה וכל ההחלטות שב-[`DECISIONS.md`](DECISIONS.md) תכננתי וכתבתי בעצמי.

### צילומי מסך

**הטופס ותדריכי הדוגמה.** מבקרים בלי קוד גישה רואים את הדוגמאות; מי שיש לו קוד רואה גם את התדריכים מהסשן שלו.

![דף הבית: טופס הפגישה, תרחיש ההדגמה ותדריכי הדוגמה בסרגל הצד](docs/images/home.png)

**הרצה חיה בתהליך.** כל שלב מדווח מה מצא כשהוא מסתיים: מקורות, קרדיטים של Tavily, סבבי מחקר וקטעים פנימיים.

![הרצה חיה: זיהוי, מחקר רשת, מתחרים ומחקר פנימי הסתיימו, הניתוח האסטרטגי רץ](docs/images/progress.png)

**תדריך באנגלית.** סיכום של עמוד אחד, ואחריו נספח של 12 פרקים. כל שורה מסתיימת במקורות שלה, וניתוח מסומן כניתוח.

![תדריך דוגמה באנגלית לפגישת שותפות אסטרטגית עם Snowflake](docs/images/briefing-en.png)

**תדריך בעברית, מימין לשמאל.** אסטרטגיית פגישה, שאלות מומלצות וצעדים הבאים, כל אחד מסומן כהמלצה ומלווה במקור.

![תדריך דוגמה בעברית מימין לשמאל: אסטרטגיית פגישה, שאלות וצעדים הבאים](docs/images/briefing-he.png)

**פלט לדוגמה** (הרצות שמורות, אפשר לקרוא בלי שום מפתח): [QuantaLake, באנגלית](evals/agent_runs/2026-11-25_quantalake_en_sales_ui.md) · [monday.com, בעברית](evals/agent_runs/2026-11-25_monday_he_sales_ui_v2.md)

## איך זה עובד

1. **מזהה את החברה** מהרשת או ממאגר הידע. כשהיא לא בטוחה היא עוצרת ומבקשת את אתר החברה במקום לנחש, וחברה בדיונית חוזרת כ"לא זוהתה".
2. **סוכן המחקר** (קריאה לכלים, `gemini-3.5-flash-lite`):
   - חיפוש היברידי במסמכים הפנימיים (pgvector + חיפוש טקסט מלא של Postgres, משולבים ב-RRF)
   - מחקר רשת בעברית ובאנגלית דרך Tavily, עם תקרת קרדיטים
   - מקורות על מתחרים

   כל מקור מקבל דרגת אמינות (1 רשמי … 4 אחר) ותאריך פרסום. תאריך אף פעם לא מנוחש.
3. **בדיקת שלמות בקוד.** סבב מחקר נוסף ומוגבל רץ רק לחיפושים שלא רצו בכלל.
4. **סוכן הניתוח והכתיבה** (`gemini-3.5-flash`): הזדמנויות וסיכונים עם חשיבות ונימוק, אסטרטגיית פגישה, שאלות וצעדים הבאים. הניתוח מותאם לסוג הפגישה (מכירה או שותפות).
5. **בדיקות איכות**:
   - עובדה בלי מקור תקף מסומנת מחדש כ*לא מאומתת*
   - ניתוח בלי מקור מוסר
   - מילים בעברית שנכתבו חלקית באותיות ערביות מתוקנות
   - שופט מבוסס מודל קטן מסיר אמירות כלליות ("השוק תחרותי")

התדריך מסמן כל פריט: עובדה, מסמך פנימי, מידע מהמשתמש, ניתוח AI או המלצת AI, וגם ביטחון נמוך ומקורות סותרים. פערים נכנסים תחת *מידע חסר* במקום שימולאו.

### ארכיטקטורה

התרשים (זהה לזה שבחלק האנגלי):

</div>

```mermaid
flowchart TB
    UI["Streamlit UI<br/>demo mode: samples, access code, daily cap"] --> G

    subgraph G["LangGraph orchestrator"]
        direction LR
        I[Identify company] --> R[Research Agent]
        R --> C{Complete?}
        C -- "searches missing" --> X[Extra round] --> C
        C -- yes --> A[Analysis]
        A --> W[Writer<br/>fallback: small model on 503 / quota]
        W --> Q[Quality checks<br/>+ generic judge]
    end

    G <--> KB[("Supabase<br/>pgvector + FTS hybrid_search<br/><i>Research Agent</i>")]
    G <--> T["Tavily web + news<br/><i>Research Agent</i>"]
    G <--> LLM["Gemini flash / flash-lite<br/><i>all agent steps</i>"]
    G --> DB[("Supabase<br/>runs, stages, briefings,<br/>sources, claims, usage")]
```

<div dir="rtl">

- **שני סוכנים, לא שישה.** האפיון תיאר מתזמר וחמישה סוכנים מתמחים. איחדתי אותם לשני סוכנים עם חוזי Pydantic בכל גבול, כך שאפשר לפצל אותם שוב בהמשך. הנימוקים ב-D36.
- **כל הרצה נשמרת שלב אחר שלב** (7 שלבים × 5 סטטוסים), עם ניסיונות חוזרים. שלב שנכשל נותן תדריך חלקי שמסומן כלא שלם, ולא קריסה.
- **רישום שימוש:** טוקנים לכל קריאת LLM וקרדיטים של Tavily לכל שלב מחקר.

פירוט נוסף ב-[`ARCHITECTURE.md`](ARCHITECTURE.md): הפרקים "as built", מסעיף 6.0 והלאה.

## הערכה

הרצתי את אותן 7 חברות דרך הסוכן היחיד של שלב 2B (קו הבסיס) ודרך הגרף של שני הסוכנים, עם תוצאות Tavily שמורות כך ששני המצבים ראו את אותם מקורות (`evals/agent_eval.py`, מתועד ב-[`TESTING.md`](TESTING.md)).

| חברה (שפה, פגישה) | 2B: נקודות / % עם מקור | גרף: נקודות / % עם מקור (טענות) | אמירות כלליות, חציון של 3 הרצות שופט (2B → גרף) |
|---|---|---|---|
| Snowflake (en, מכירה) | 21 / 86 | 51 / 98 | 3 → 2 |
| monday.com (he, מכירה) | 19 / 95 | 55 / 95 | 3 → 3 |
| QuantaLake (en, מכירה, מאגר ידע בלבד) | 21 / 95 | 49 / 94 | 0 → 2 |
| Wix (he, שותפות) | 15 / 100 | 60 / 98 | 0 → 7 |
| Siemens (en, שותפות) | 12 / 100 | 62 / 98 | 0 → 2 |
| Databricks (he, מכירה) | 21 / 81 | 55 / 96 | 1 → 4 |
| Zorbex Dynamics (בדיונית) | לא זוהתה ✓ | לא זוהתה ✓ | – |

_אחוז הציטוט של הגרף סופר רק שורות טענה (`cited_pct_main`). לכל תובנה יש גם שורות משנה של "why it matters", "how to address" ודירוג, שחולקות את הציטוט של שורת הכותרת; אם סופרים אותן כשורות בלי ציטוט, האחוז של הגרף הוא 65–92% (QuantaLake 65, monday.com 75, Databricks 80, Wix 82, Snowflake 92, Siemens 92). שני המספרים נמצאים ב-`evals/results/`._

**איך אני קוראת את זה:**
- הגרף כותב פי 2.5–4 יותר תוכן, עם שיעור מקורות דומה בטענות: נמוך בעד 2 נקודות ב-QuantaLake, ב-Wix וב-Siemens, זהה ב-monday.com, וגבוה ב-12–15 נקודות ב-Snowflake וב-Databricks.
- הוא מוסיף מה שחסר בקו הבסיס: בדיקת קשר קיים מה-CRM, סיכונים, אסטרטגיית פגישה ושאלות.
- הוא עולה בערך פי 4 בטוקנים ולוקח 1.5–3 דקות במקום פחות מדקה.
- **השופט של האמירות הכלליות רועש.** Wix קיבל 9 / 0 / 7 על *אותו* טקסט, ולכן אני לא מדרגת את שני המצבים לפי העמודה הזו.

יש גם הערכת אחזור: hit@1, hit@5, MRR ו-answer@5 לחיפוש היברידי מול סמנטי מול מילות מפתח, על פני כמה שיטות חיתוך (`evals/retrieval_eval.py`).

**האם המקור המצוטט באמת תומך בטענה?** `cited %` רק בודק שיש בשורה ציטוט. לכן דגמתי 20 שורות עם ציטוט מששת תדריכי הגרף שבטבלה (17 עובדות ו-3 שורות ניתוח בלי תווית), והשוויתי כל אחת לטקסט שהסוכן ראה במקורות שלה (קטעי אינטרנט שמורים או הסעיף ממאגר הידע). **14 נתמכות, 6 נתמכות חלקית, 0 לא נתמכות.** אין עובדות מומצאות ואין ציטוטים שגויים; המקרים החלקיים הם סטייה: ציטוט של החברה שהפך למגמה בענף, תאריך הכתבה במקום תאריך ההודעה, לקוחות שאינם ב-Fortune 500 כדוגמאות ל-Fortune 500, ושורות "why it matters" בלי תווית שמגזימות. הבדיקה נעשתה על ידי Claude בסשן פיתוח (לא על ידי המודל של המערכת), פעם אחת, על n = 20 (`evals/faithfulness_sample.py`, `evals/results/20261130-faithfulness_check.json`).

## מגבלות

- **לשורות הניתוח המשניות אין תווית משלהן:** שורות "why it matters" מתחת להזדמנות או לסיכון עלולות להיקרא כעובדות, ובדיקת הנאמנות מצאה שהן הנוטות ביותר להגזים.
- **סקירת התעשייה** יוצאת לרוב כללית: השופט לא בודק את הפרק הזה.
- **הנתונים הפיננסיים האחרונים** לפעמים בני שנה.
- **עובדות שנשענות רק על מקורות בדרגה 4** (למשל עיר המטה) מסומנות בביטחון נמוך.
- **החדשות משתנות בין הרצות:** הרצות חיות לא נשמרות במטמון.
- **בניסוח העברי** יש מדי פעם שגיאות הקלדה.
- **פרק המתחרים** מציג לפעמים את המתחרים שלנו גם כשלחברת היעד אין קשר אליהם.
- **שני שדות בבקשה** (`compare_with` ו-`focus`) מתקבלים אבל הסוכנים עוד לא משתמשים בהם.
- **סבב המחקר הנוסף מכוסה רק בבדיקות יחידה:** בכל ההרצות החיות עד עכשיו הסבב הראשון כבר עמד בקריטריוני השלמות, כך שהסבב הנוסף לא הופעל אף פעם.
- **אם גם flash וגם מודל הגיבוי flash-lite נכשלים בשלב הכתיבה**, ההרצה מסתיימת ככושלת ולא מוצג תדריך. המחקר נשמר במסד הנתונים, אבל הממשק לא מציג תדריך חלקי במקרה הזה. (אם הניתוח נכשל, הממשק כן מציג תדריך חלקי.)
- **הערכת האחזור רוויה:** 18 שאילתות שנכתבו מתוך אותם מסמכים שהן מחפשות בהם (החיפוש ההיברידי מקבל 1.0 בכל מדד). היא תופסת רגרסיות אבל לא מראה recall בעולם האמיתי; סט שאילתות קשה יותר שנכתב באופן עצמאי הוא עבודה עתידית.

## איך זה מתמודד עם מגבלות השכבה החינמית

הכול רץ על שכבות חינמיות בלי כרטיס אשראי. המגבלה הצפופה ביותר היא Gemini flash עם **20 בקשות ביום**, וגם בקשות שנדחו נספרות.

- **מודל לכל תפקיד (D41):**
  - לולאת הכלים של המחקר רצה על flash-lite (500 בקשות ביום)
  - רק ניתוח וכתיבה משתמשים ב-flash, כך שהרצה צריכה בערך 2 קריאות flash
  - שגיאת 429 של מכסה יומית לא מנוסה שוב, והניסיונות החוזרים השקטים של ה-SDK כבויים עבור flash
- **כותב גיבוי:** אם flash מחזיר 503 "high demand" בכל ניסיון כתיבה, או שמכסתו היומית נגמרה, הכותב מנסה פעם אחת על flash-lite. התדריך מציין אז שנכתב על ידי מודל הגיבוי, במקום לאבד את המחקר שכבר שולם עליו.
- **מצב הדגמה ציבורי (D39):**
  - מבקרים קוראים תדריכי דוגמה שנוצרו מראש, וזה לא עולה כלום
  - הרצה חיה דורשת קוד גישה
  - תקרה יומית לכל האתר נספרת באופן אטומי ב-Postgres (`claim_demo_run`) ומתאפסת יחד עם מכסת Gemini
  - נכשל לסגור (fail closed): אין קוד מוגדר, או שאי אפשר להגיע למונה, ואז אין הרצות חיות
- **קרדיטים של Tavily:** לכל הרצה יש תקרת קרדיטים לפי עומק (מהיר 8, רגיל 20, מעמיק 40), והרצות ההערכה משתמשות במטמון תשובות.
- **שמירת Supabase ער:** פרויקטים חינמיים מושהים אחרי כשבוע בלי פעילות. workflow של GitHub Actions מבצע קריאה אחת לקריאה בלבד שלוש פעמים ביום.

## החלטות תכנון מרכזיות

היומן המלא עם ההקשר והחלופות נמצא ב-[`DECISIONS.md`](DECISIONS.md).

- **D33:** קודם סוכן יחיד שעובד, ואחר כך ה-API לניהול מאגר הידע.
- **D36:** שני סוכנים במקום שישה, בנויים כך שאפשר לפצל אותם שוב בהמשך.
- **D37:** חיפוש בעברית ובאנגלית עם תקציב קרדיטים של Tavily לפי עומק.
- **D38:** היקף MVP לתיק עבודות. עריכה, ייצוא ל-PDF וניהול ארגון הועברו לעבודה עתידית.
- **D40:**
  - בדיקת השלמות רצה בקוד בלי קריאת LLM
  - ההתאמה לסוג הפגישה היא קונפיגורציה שמוזרקת לפרומפט אחד לכל תפקיד
  - בדיקת האמירות הכלליות היא שופט מבוסס מודל קטן, כי המודל התעלם מכלל שהופיע רק בפרומפט
- **D41:** מודל לכל תפקיד, אחרי מדידת המכסות החינמיות.

## טכנולוגיות

| שכבה | טכנולוגיה |
|---|---|
| ממשק | Streamlit (Community Cloud) |
| סוכנים | LangGraph, LangChain, חוזי Pydantic |
| LLM ו-embeddings | Google Gemini (שכבה חינמית של AI Studio): `gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-001` (1536 ממדים) |
| מחקר רשת | Tavily |
| מסד נתונים | Supabase: Postgres + pgvector + חיפוש טקסט מלא, RLS, מיגרציות SQL עם גרסאות |
| תוספות בצד השרת | API של FastAPI לניהול מאגר הידע עם תפקידים ו-RLS, ותור משימות במסד הנתונים לקליטת מסמכים (נבנו בשלבים המוקדמים, ממשק ההדגמה לא משתמש בהם) |
| בדיקות / CI | pytest (283 בדיקות יחידה, ועוד בדיקות אינטגרציה מול פרויקט פיתוח), gitleaks, GitHub Actions |

## על נתוני ההדגמה

מאגר הידע מכיל מסמכים פנימיים סינתטיים של **NexaStream**, חברת אנליטיקה בדיונית. הקורס סיפק אותם:
- מדריכי תמחור
- כרטיסי קרב מול מתחרים
- סיפורי לקוח
- ספרי מכירות (playbooks)
- ייצוא CRM קטן של עסקאות עבר ([`crm_historical_win_loss_data_2025_2026.csv`](crm_historical_win_loss_data_2025_2026.csv)), שמאונדקס כמסמך רגיל שאפשר לחפש בו

כל תדריך נכתב מנקודת המבט של NexaStream. המחקר החיצוני אמיתי, דרך Tavily, והעובדות הפנימיות מגיעות מהמסמכים הסינתטיים האלה. בפריסה אמיתית ארגון היה טוען את המסמכים שלו דרך ה-API של מאגר הידע או דרך `backend/ingest_data.py`.

## הרצה מקומית

Windows, ‏Python 3.12:

</div>

```
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env          # fill in Gemini, Tavily and Supabase keys
```

macOS / Linux, Python 3.12:

```
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env            # fill in Gemini, Tavily and Supabase keys
```

<div dir="rtl">

1. **מסד נתונים:** להחיל את `supabase/migrations/` לפי הסדר (`supabase link --project-ref <ref>`, ואז `supabase db push`).
2. **מאגר ידע:** `cd backend` ואז `python ingest_data.py`. הוא מאנדקס את `rag_knowledge_base/` ואת קובץ ה-CSV של ה-CRM, ואפשר להריץ אותו שוב בבטחה.
3. **ממשק:** `streamlit run app.py` מתיקיית השורש. לפיתוח מקומי מגדירים `DEMO_MODE=off` ב-`.env`. בלי זה מצב ההדגמה פעיל והרצות חיות דורשות קוד.
4. **CLI:**
   - מתוך `backend/`: `python agent.py --company "monday.com" --website monday.com --country Israel --language he`
   - מוסיפים `--single` לקו הבסיס של 2B
   - קוד יציאה 3 אומר שהחברה לא זוהתה
5. **בדיקות:** `cd backend`, ואז `python -m pytest -q` לבדיקות היחידה. מוסיפים `-m integration` כדי להריץ אותן מול פרויקט פיתוח אמיתי ב-Supabase.

הפריסה מתוארת ב-[`deployment_guide.md`](deployment_guide.md).

## עבודה עתידית

- **סוכנים:** לפצל את סוכן המחקר לסוכנים מקבילים: פנימי / רשת / מתחרים (D36).
- **תדריכים:** עריכה עם שמירת המקור ללא שינוי, השוואת גרסאות, ייצוא ל-PDF (ניסוי RTL בעברית עבר), מחקר המשך.
- **מוצר:**
  - פרופיל ארגון ופרופילים אישיים
  - תבניות
  - ממשק הגדרות מנהל עם גרסאות ושחזור
  - משוב ודיווח על טענות שגויות
  - מכסות למשתמש ותצוגות עלות
- **ממשק:**
  - ממשק React: נבנה שלד והונח בצד לטובת Streamlit (D39)
  - מסך לניהול מאגר הידע: ה-API כבר קיים
- **קליטת מסמכים:** OCR ל-PDF סרוקים.

## רישיון

הקוד: [MIT](LICENSE). נתוני ההדגמה (`rag_knowledge_base/` וקובץ ה-CSV של ה-CRM) הגיעו מהקורס ואינם מכוסים ברישיון.

---

הפרויקט פותח במאגר פרטי בנובמבר 2026 ופורסם כאן עם היסטוריה מקוצרת.

</div>
