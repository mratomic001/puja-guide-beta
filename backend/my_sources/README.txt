MY SOURCES: add texts from any website or book to the app
=========================================================

Every .txt file in this folder becomes part of the app's library the next time
the server starts (on Render: after you commit and push in GitHub Desktop).
Files named README are ignored.

1. Open Notepad and paste the text: a stotram, an ashtottaram (108 names),
   a vrata katha, a translation, anything.
   - Telugu script works as-is.
   - Devanagari is turned into Telugu script automatically.
   - English is stored as English (good for stories and meanings).
   - .itx files downloaded from sanskritdocuments.org also work; just drop them in.

2. Optional: add these lines at the very top, then a line with three dashes.
   Leave out any line you don't need.

   title: Ganesha ashtottaram (108 names)
   kind: mantra
   source: stotranidhi.com
   url: https://stotranidhi.com/...
   link: vinayaka-chavithi 9
   meaning: The 108 names of Ganesha, offered with a flower each.
   ---
   (paste the text here)

   kind      mantra (default for Telugu/Devanagari) or scripture (default for English)
   source    where you got it; it shows on the answer's source list
   link      shows the text on a puja step: the puja's id and the step number.
             Several: vinayaka-chavithi 9, daily-puja 4
   work / reference   for scripture, e.g.  work: Bhagavad Gita  and  reference: 9.26
   status    draft (default), priest_reviewed or live

3. Save it here as UTF-8: in Notepad, File > Save as, pick this folder,
   type a name ending in .txt, and set Encoding to UTF-8.

4. Check it (optional), from the backend folder in PowerShell:
       .venv\Scripts\python -m puja_guide.my_sources
   It lists every file it understood and any problems.

5. Commit and push in GitHub Desktop. Render restarts and loads it.

Steps that say "If you have the 108 names" are ready for links:
   satyanarayana-vratam 10   varalakshmi-vratam 9    vinayaka-chavithi 9
   sri-rama-navami 8         deepavali 7             mangala-gowri-vratam 6
Run the check after linking; it tells you if a step number doesn't exist.

Copyrighted text (TTD books, modern translations) reaches every tester through the
app. That's fine for a private family beta; ask the publisher before going public.
