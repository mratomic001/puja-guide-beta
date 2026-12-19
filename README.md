# Puja Guide (beta)

A Telugu-first guide to pujas at home: step-by-step puja mode, festivals, and an Ask feature that answers only from priest-reviewed sources.

```
backend/    Python API (FastAPI): content, Ask with Claude, invite codes, limits, stats
app/        Expo app: runs on iPhone, Android and the web
render.yaml one-click hosting on Render (database + API + web app)
```

Commands below are for Windows PowerShell.

---

## 1. Run it on your laptop

You need two PowerShell windows.

**Window 1: the server**

```powershell
cd ~\Documents\puja-guide-beta\backend
python -m venv .venv          # first time only (use "py" if "python" isn't found)
.venv\Scripts\activate
pip install -r requirements.txt   # first time only
python -m puja_guide.seed         # first time only: loads the sample content
$env:ALLOW_DRAFT_CONTENT="true"; uvicorn puja_guide.api:app --reload
```

For real AI answers, add your key to that last line:
`$env:ALLOW_DRAFT_CONTENT="true"; $env:LLM_PROVIDER="anthropic"; $env:ANTHROPIC_API_KEY="your-key"; uvicorn puja_guide.api:app --reload`

**Window 2: the app**

```powershell
cd ~\Documents\puja-guide-beta\app
npm install                   # first time only
npx expo start --web
```

Locally there's no invite code (none are set), so the app goes straight to setup.

---

## 2. Add real content (with your priest)

Content lives in a spreadsheet: `backend/templates/puja_content_template.xlsx`. It's pre-filled with the sample pujas so you can see the format, and its **Instructions** tab explains every column.

1. Upload the template to Google Sheets and share it with your priest, or fill it in together.
2. The priest writes the pujas, steps, mantras and samagri. You fill in the ids and sources.
3. When a row is approved, set its **status** to `live` and put the priest's name in **reviewed_by**.
4. Download it as `.xlsx` (File > Download > Microsoft Excel) into `backend\templates\`.
5. Convert it (Window 1, with the environment active):

   ```powershell
   python -m puja_guide.content_sheet import templates\puja_content.xlsx data\content.json
   ```

   If anything's wrong (a missing mantra, a typo in an id, steps out of order), it lists each problem with its tab and row instead of saving. Fix those and run it again.

6. Try it locally: `python -m puja_guide.seed data\content.json --replace`, then restart the server.
7. Publish it: commit and push `data/content.json` (see step 3). Render redeploys and loads it automatically.

**The draft library.** `backend/templates/puja_content_draft.xlsx` (same data as `data/content.json`) has 20 pujas, 26 festivals, 42 prayers and 875 Learn entries: the whole Bhagavad Gita (Telugu script and meanings for every verse), the Mahabharata and Ramayana book by book, the Vedas and Upanishads, the Puranas, Hindu basics, life events and Telugu heritage. Everything is marked `draft` for your priest to check. Start the priest's review from that file instead of the empty template. The app's **Learn** tab shows these entries; Ask uses them too.

**Texts from other sites and books.** Paste them into `.txt` files in `backend\my_sources\` and push. They're added to the library when the server starts. `backend\my_sources\README.txt` explains the optional header (title, source, which puja step to show it on).

---

## 3. Put the beta online

### a) Put the project on GitHub (one time)

1. Create a free account at github.com.
2. Install **GitHub Desktop** (desktop.github.com) and sign in.
3. **File > Add local repository**, choose the `puja-guide-beta` folder. When it says this isn't a repository yet, click **create a repository**, then **Create repository**.
4. Click **Publish repository**. Keep **"Keep this code private"** ticked.

Later changes: GitHub Desktop shows what changed. Write a short summary, click **Commit to main**, then **Push origin**.

### b) Deploy on Render (one time)

1. Create a free account at render.com and connect your GitHub account.
2. **New > Blueprint**, then choose your `puja-guide-beta` repo. Render reads `render.yaml`.
3. Render asks for three values:
   - **ANTHROPIC_API_KEY**: your Claude API key.
   - **INVITE_CODES**: one code per family, separated by commas, e.g. `RAO-FAMILY,REDDY-FAMILY,PRIYA-2027`.
   - **EXPO_PUBLIC_CONTACT_EMAIL**: the email testers can contact, shown on the privacy page.
4. Click **Apply**. The first build takes a few minutes.
5. Check the addresses. Open the **puja-guide-api** service and look at its URL.
   - If it's exactly `https://puja-guide-api.onrender.com`, you're set.
   - If Render gave it a different address, open **puja-guide-web > Environment**, set `EXPO_PUBLIC_API_URL` to the real API address, save, then **Manual Deploy > Deploy latest commit**.
6. Open the **puja-guide-web** URL on your phone, enter one of your invite codes, and try a puja.

**Good to know**

- **Free servers sleep** after 15 minutes of no use, and take about a minute to wake. The app shows "Connecting…" meanwhile. The paid "Starter" plan stays awake.
- **The free database expires 30 days after it's created.** Before then, upgrade it in Render (puja-guide-db > Upgrade), or your feedback and stats are deleted after a grace period. Content is safe either way, since it reloads from `data/content.json`.
- **Changing settings later** (invite codes, limits, `ALLOW_DRAFT_CONTENT`): puja-guide-api > Environment, edit, then save. The server restarts with the new values.

---

## 4. Run the beta

**Invite testers:** add a code for each family to `INVITE_CODES`, then send them the web link and their code. On a phone they can use **Share > Add to Home Screen** so it opens like an app.

**See how it's going:** open `https://puja-guide-api.onrender.com/docs` (your API address + `/docs`), then:

| Endpoint | Shows |
|---|---|
| `GET /review/stats` | active and returning testers, pujas started and finished, questions answered, average rating |
| `GET /review/feedback` | every feedback message, with the tester's code |
| `GET /review/queue` | questions the app couldn't answer, and reported answers, for your priest |
| `GET /waitlist/demand` | waitlist signups by tradition |

Click an endpoint, **Try it out**, paste your review key into `x-review-key`, then **Execute**. The key is under puja-guide-api > Environment > `REVIEW_API_KEY`.

**Cost guards:** each tester gets 30 questions a day (`ASK_DAILY_LIMIT`), and everyone combined gets 500 (`ASK_GLOBAL_DAILY_LIMIT`). Also keep a monthly spend limit set in the Claude Console.

---

## 5. Before you invite families

- [ ] Real content from your priest is in `data/content.json`, with the pujas you want shown set to `live`
- [ ] `ALLOW_DRAFT_CONTENT` set to `false` on Render (otherwise unreviewed sample pujas show too)
- [ ] Contact email set, and the privacy page reads right to you
- [ ] One invite code per family, kept in a list of who has which
- [ ] Spend limit set in the Claude Console
- [ ] Decided whether to upgrade the database before day 30
- [ ] Tried a full puja, an Ask question and feedback on your own phone
