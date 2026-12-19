# VC Manager – User guide

## In brief

VC Manager is where the fund follows its **deals** and its **portfolio companies**: rounds, cap tables, our position, documents, reports and events.

- **Where:** in a browser at <https://leo.internet-box.ch>, on a computer, iPad or phone. Nothing to install.
- **What you need:** a user account from the administrator, and an authenticator app on your phone (Microsoft or Google Authenticator).

Three principles shape the whole app:

1. **Each fund is a separate space.** You always work inside one fund, chosen at the top left. Nothing is shared between funds.
2. **Deal flow and portfolio are kept apart.** A deal is evaluated in the **Pipeline**; when we invest, its round goes to a company in the **Portfolio**.
3. **Claude proposes, you decide.** What Claude reads in an email or finds on the web arrives as a **suggestion**; it becomes data only when someone clicks **Accept**.

**Section 12** says precisely how the app works: the states of deals, companies, tasks, reports, documents, emails and suggestions, and what changes them. Read it once: much of what the app does by itself is explained there.

In this guide, button and page names are in **bold**, as on screen. Dates are always written **YYYY-MM-DD** (e.g. 2026-11-20), on the pages and when you type them.

## 1. First login

The first time, the app asks you to set up two-factor authentication; you cannot get in without it.

1. Open the app and sign in with the user name and password you received.
2. On your phone, open the authenticator app and add an account by scanning the **QR code** on screen (in Microsoft Authenticator: **Other account**).
3. Type the 6-digit code and click **Next**.
4. Open **Security** (menu under your name) and generate your **backup tokens**. Keep them outside the computer, e.g. in your password manager.

From then on you need your user name, password and the current code. If you lose your phone, sign in with a backup token or ask the administrator to reset your two-factor authentication.

## 2. The screen

**Top left:** **VC Manager**, the version number in grey (hover it for the full version), and the **fund** you are working in. Click the fund to switch to another; you only see the funds the administrator gave you.

**Top right:** the menu.

| Menu | What you find there |
| --- | --- |
| **Home** | Key figures of the fund and **To do**: what needs attention, most urgent first |
| **Pipeline** | The deals, in columns by stage |
| **Portfolio** | The companies we invested in, with stake, value, multiple, IRR, runway |
| **Reports** | The companies' periodic reports, and the fund's quarterly investor report |
| **Documents** | All the documents of the fund, readable on the page, with search and questions to Claude |
| **Your name** | **Inbox** (emails sent to the app), **Data** (administrators), **Manual**, **Security**, **Log out** |

Three things work the same on every page:

- **Edit** on a card turns it into a small form; change the values and click **Save**, without leaving the page.
- **Each action sits next to what it changes**: *＋ Record a round* in the capital card, the drop zone on the Documents page, *Add* in People, *＋ Figures* in Figures, *＋ Note*, *＋ Date* and *＋ News* in Notes and agenda. **⋯ More** (top right of a company page) holds the few actions on the whole company; on a deal page, **All fields** opens every field of the deal in Data.
- **Tabs** inside a card (e.g. *Rounds and cap table* · *If the company is sold*) switch what the card shows. Long lists keep a fixed height and scroll.

## 3. Home

Home answers two questions: how is the fund doing, and what is there to do.

**Key figures:** invested, value today, multiple and IRR, deals in the pipeline, reports received this quarter, companies with less than 12 months of runway.

**To do** is one list, most urgent first: overdue in red, the next 7 days in orange. Each line has a button that takes you where to act.

| Kind | When it appears |
| --- | --- |
| **Deal** | A next step or a round deadline within 14 days, or already past |
| **Report** | A company report to request, to chase, or missing |
| **Claude** | Suggestions to review, one line per company or deal |
| **Alert** | A runway below 6 months, or a cap table that does not add up |
| **Inbox** | An email Claude could not attribute to a company (administrators also see emails sent without the fund in the address) |

Lines disappear by themselves when the matter is settled. The chips above the list show one kind only.

On the right: **Coming up** (board meetings, assemblies, round deadlines, milestones and report deadlines in the next 30 days), the **Pipeline** by stage, and **Recent financing rounds** of our companies.

## 4. Deal flow

### 4.1 A new deal

A deal comes in three ways:

- **Pipeline › New deal**: choose an existing company or type a new name, add what you know (round, size, pre-money, our ticket, deadline). Everything can be completed later.
- **An email** to the app mailbox (section 8): Claude creates the company and the deal under *Sourced*.
- **⋯ More › New follow-on deal** on a portfolio company, for a further round.

### 4.2 The deal page

- **Stages**, under the title: Sourced · Qualified · Review · Due diligence · Term sheet · Invested, and apart On hold · Passed. Click a stage to move the deal; every change is logged.
- **Key figures of the round**: round size, pre- and post-money, our ticket and the stake it gives, amount committed so far, deadline, lead investor. **✎ Edit the round** changes them.
- **Round and investors**, two tabs:
  - **Investors in this round**: each investor with type, role and status (contacted → signed), and the bar of what is committed. Add one at the bottom, or click **+ Add to this round** next to an existing investor of the company.
  - **Funding history of the company**: its past rounds.
- **Notes and agenda**: notes of calls and meetings, the dates ahead, news (as on a company page, section 5.1).
- **Documents**: files of the deal; click one to read it.
- On the right: **Next step** (what to do and by when), **Company**, **People**, **More details** (source, notes, stage history).

### 4.3 Web search with Claude

At the bottom of a company or deal page, **Search the web** asks Claude to look for the company's description, past rounds, investors, people and news. It never starts on its own.

The search takes one to three minutes; you can leave the page. Each finding comes with its source; click **Accept** or **Reject** (or **Accept all** / **Reject all**). A line at the top of the page says when suggestions are waiting.

### 4.4 We invest: bring to portfolio

When the round closes, click **Invested** in the stages, or **Bring to portfolio** at the top right (shown from *Term sheet* on). The app asks where the round goes:

- **New portfolio company**: the company enters the portfolio, with its documents, people and notes;
- **Add to a company already in the portfolio** (proposed when the name matches): for a follow-on; the deal's documents move there.

Then the round form opens (section 5.3). The deal stays in the pipeline as *Invested*; its card opens the portfolio company.

## 5. Portfolio companies

### 5.1 The company page

- **Key figures**: invested, value today, multiple and IRR, our stake, cash and runway, next event.
- **Capital and our position** (section 5.2).
- **Notes and agenda**, three lists:
  - **Notes**: what we learned — calls, meetings, emails, notes, each with its date, a title, the person met and the whole text (write during the call). A note can point to a document (the recording, the minutes). Record a call with **● Record** and ask for its summary: the note is written for you, linked to the recording. Emails read by the app become notes too.
  - **Agenda**: board meetings and general assemblies, and anything dated ahead — next ones first, then past ones. A date ahead shows in Home (*Coming up*) and in Governance (next general assembly). Convocations read in emails are proposed by Claude.
  - **News**: headline, link and text; Claude's web search proposes them.
  Click an entry to read it all, **✎ Edit** or **Delete**.
- At the top right: **📄 Documents** opens the Documents page on this company (its documents are there, not on the company page), **● Record** records a meeting with it.
- On the right:
  - **Company**: description, website, legal name, sector, location; **Edit** to change.
  - **Figures**: company value, runway, cash, burn, revenue, headcount.
  - **Milestones**: regulatory, clinical, commercial steps — ahead first, then reached; **＋ Milestone** to add one.
  - **Governance**: our board role, reporting frequency and days to send the report, last report, assemblies, data room. The report to obtain is in **Tasks** (section 5.5).
  - **People**: management, board and every other contact, CEO and CFO first.
- **⋯ More** (top right): a new follow-on deal, a revaluation between rounds (e.g. a write-down), share classes and events and all the fields in Data.

### 5.2 Capital and our position

One table tells the capital of the company and our part in it, from top to bottom, like its history.

- **One line per layer of the capital**, in order of time: founders' common shares, each financing round, convertible loans, the option pool.
- **For each round**: date, price per share, post-money, shares, terms (liquidation preference), lead and amount raised. Rounds we did not join are in **grey** (*not joined*): they explain the dilution.
- **In the green columns, our part**: what we put in (in the fund's currency), our shares, our stake after the round.
- **Last line**: the total fully diluted, our total invested, our shares and our stake today.

Two more tabs: **If the company is sold** (type a sale price, e.g. *100M*, to see what we receive given each class's preference and seniority) and **Co-investors**.

**Simple or full detail.** Most companies are followed in **simple** detail: only our position and the rounds; the total of shares is worked out from the latest round (post-money ÷ price per share), so the stake is an estimate (≈). Keep the company's complete cap table as a document. For the few companies followed closely, switch to **full** detail (link under the table): the shares of every class and the option pool are recorded, the app checks they add up, and the exit simulation is available.

### 5.3 Recording a financing round

**＋ Record a round**, at the top of the capital card (or the form that opens after *Bring to portfolio*):

1. **The round**: name, closing date, price per share, amount raised, pre- or post-money.
2. **Our participation**: our shares, or the amount; the app works out the other from the price. Leave empty for a round we did not join; record it anyway, it explains the dilution.
3. **Record the round**.

In full detail the form also asks, the first time, for the shares outstanding before the round, and after it for the option pool and warrants.

Other cases:

- **A round without our part**, old or new: **＋ Record a round** as well, leaving our participation empty.
- **Convertible loans, an SPV, a position at the value reported by the fund** (no shares): **Data › Investments**, with the right instrument, date, amount and currency.
- **Cap table from documents**: **📄 From documents**, at the top of the capital card; tick the closing documents (certificate of incorporation, disclosure schedule, schedule of purchasers); Claude proposes the cap table, you check and accept it. If it disagrees with what is recorded, nothing is saved and the card says what to correct. For several rounds, start with the oldest.

### 5.4 How the figures are calculated

- **Value of our stake:** our shares × price per share of the latest valuation (or post-money × our stake). Positions without shares use the value reported by the fund.
- **Multiple and IRR:** on the money actually invested and received, plus today's value, in the fund's currency.
- **Exchange rates:** loaded every day from the European Central Bank. A rate typed in **Data › Exchange rates**, or the real rate typed on an investment, takes precedence.
- **Runway:** cash ÷ monthly burn, less the months since the figures; orange below 12 months, red below 6.

The **Portfolio** page lists every company of the fund with these figures and the totals.

### 5.5 Tasks

One list of what the fund has to do, in **Home › To do**, in the **Tasks** card of each company and deal, and on the **Tasks** page (*All tasks*, in To do).

- **＋ Task**: what (sign the waiver, pay the Series C instalment, send the proxy…), the kind (signature, payment, send / reply, prepare a meeting, other), the due date, the company and notes.
- On each task: **✓ Done**; **⏰** snoozes it for a week, two weeks, a month or until a date (it is hidden until then, and comes back); **✕** not needed (you can say why). Done or not needed, a task stays in *Done or not needed* on the Tasks page, with who closed it and when, and can be **reopened**.
- **Tasks made by the fund's rules.** For now one rule: the **periodic report** of each portfolio company. For the latest period that ended it makes one task, “Q3 2026 report from …”, due the number of days after the period set for the company (Governance › *Days to send the report*, 30 by default). It is made once: what you decide on it stays. It closes by itself when a report of the period arrives (a document tagged Investor report, Financials or Board material, uploaded, sent by email or filed from To verify). On the task: **Request** prepares the email to ask for it (marking it sent snoozes the task for 14 days, then it comes back if nothing arrived), **✓ Received** when it came by other ways, **Not expected** when there is no report for that period. No task is made for a company whose reporting is set to **No periodic reports**, nor for periods that ended before our first investment.
- Next: more rules (general assemblies and board meetings to prepare, deal deadlines, payments of committed rounds) and tasks proposed by Claude from emails.

## 6. Company reports

Each portfolio company sends a report at the end of every period (quarterly, unless **Governance › Reporting** says otherwise; **No periodic reports** when it sends none), within the **days to send the report** set in Governance (30 by default; e.g. 120 for annual accounts). Periods that ended before our first investment are not asked for. Each report to obtain is also a **task** (section 5.5): it closes by itself when the report arrives. The app tells you where each one stands; it prepares the emails, but you send them from your own mailbox.

The report to obtain is a task: in the company's **Tasks** card and on **Home**. The **Reports** page shows all companies at once.

| Status | Meaning, and what to do |
| --- | --- |
| **Request to send** | The period has ended and nobody has asked. **Prepare the request** writes the email to the CEO and CFO; **Open in my mail program**, send it, then click **Mark as sent**. |
| **Requested, waiting** | Sent less than 14 days ago. |
| **No answer: send a reminder** | 14 days without an answer; the prepared text becomes a reminder. |
| **Missing (past the deadline)** | The deadline has passed, still no report. |
| **Not expected** | Someone clicked **Not expected** on the task: no report for that period. |
| **Received** | A report, financial statements or board material dated after the period end is in the company's documents, or someone clicked **Received**. |

The easiest way to file a report: forward the company's email to the app mailbox (section 8).

## 7. Quarterly investor report

**Reports › Quarterly investor report** prepares the fund's Word report, on the model of the previous one.

1. **The model.** The first time, upload the Word file of the latest report (**Upload the model**). Its cover, fund information, logos and disclaimer are kept; the quarter, the dates and the sections are rewritten. After your final edits in Word, upload the report you sent: it becomes the model of the next quarter.
2. **Open the report** of the quarter.
3. **Section 1 – Fund updates:** write the executive summary and, if you wish, the key highlights. The investments of the quarter are listed by the app. Enter committed capital, drawdowns and distributions from the backoffice.
4. **Section 2 – Portfolio valuation:** calculated by the app, one line per investment. The *Round* column comes from the *round* field of each investment (Data › Investments).
5. **Section 3 – Companies updates:** tick the companies to include. **Draft with Claude** writes the update from the company's reports and board papers of the quarter, in the style of the previous report. Read and correct it.
6. **Save and download Word**, then finish in Word (page breaks, table of contents, logos of new companies).

## 8. Emails to the app

Forward or write an email about a company to the app mailbox, and it is filed within about two minutes.

- **Address:** the app mailbox with the fund's short name, e.g. `lakegrowthventuresmanager+LGV2@gmail.com`. **Inbox** (menu under your name) shows the address of the current fund.
- **Who can send:** only authorised senders, and only when the mail server confirms the email really comes from them.
- **No mailbox at hand?** Save the email as .eml (Outlook: *File › Save As*; Gmail: *⋮ › Download message*) and upload it in **Inbox**.

What happens:

1. Claude reads the email and its attachments (PDF, images, Word, Excel).
2. It recognises the company, or creates it. An email about a round opens a deal under *Sourced*; a report or a convocation from a portfolio company goes to that company, without a deal.
3. The attachments are saved in **Documents**, with a tag and a folder; the email becomes a note in **Notes and agenda**.
4. Round figures, investors, people, key terms, upcoming meetings and the figures of a report arrive as **suggestions** on the page, to accept or reject.

If Claude cannot tell which company it is, the email waits in **Inbox**: choose the company and click **Analyse again**.

Tips: one company per email, its name in the subject, documents as PDF, Word (.docx) or Excel (.xlsx).

## 9. Documents

The **Documents** page is made for browsing, in three columns separated by thin lines. Drag a line to change the width of a column (or select it and use the arrow keys); double-click it to go back to the usual widths. The widths are remembered on each computer.

- **Left:** choose a company (or all), then a **tag**: investor reports, cap tables, agreements, board material, financial statements, charter… When a company is chosen, its **folders** appear below (e.g. *Series B*, with all the papers of that round). Below them, the **drop zone** for uploading, and **New folder**.
- **Middle:** the documents, as **thumbnails** (▦, the first page) or as a **list** (☰), switched above the list and remembered on each computer. Next to it, the order: date of the document, date uploaded, name (when searching, also the most relevant). Click a document to read it.
- **Choosing several**, as in Paperbrain: **Ctrl+click** (Cmd+click on a Mac) adds or removes one, **Shift+click** takes all those in between. On a tablet, press **Select** first, then tap them. **All** takes the whole page, **Done** or Esc clears the choice. With two or more chosen, the right column lists them and lets you give them all one tag (or, in To verify, file or delete them). Search and Ask Claude then look only at the chosen ones.
- **Right:** the document itself: PDFs page by page; Word, Excel and PowerPoint through a PDF copy made by the server (a few seconds the first time); images as they are. **Download** gives the file as it was uploaded (for Word, Excel and PowerPoint the real file, not the PDF copy).
  - **Zip archives** (closing sets, data-room exports) show the list of files inside, with their folders, dates and sizes; a click opens a PDF or an image right there (**← Contents of the zip** goes back), anything else is downloaded. A file protected by a password shows a 🔒. The search finds a zip by the names of the files inside and by the text of the PDF, Word and Excel files in it, and Claude reads that text too. Its thumbnail is a card with the first names.
  - **Audio and video** (mp3, m4a, wav… mp4, mov, webm…) play in the browser's own player, full screen included; playback starts at once and you can jump anywhere. The thumbnail of a video is a frame from its start; the date of the document is the recording date written in the file. Formats the browser cannot play (AVI, WMV, some MKV) show a message: use **Download**.
  - **Recording a meeting.** **● Record**, next to the drop zone and at the top of a company page, records in the browser: **This microphone** (a meeting in the room, a call on the loudspeaker; also from a phone) or **Microphone + a meeting's sound** (Teams, Zoom or Meet: the browser asks which window or tab to share; tick *Share audio*; on a Mac the meeting must run in a browser tab, on Windows the apps work too with Chrome or Edge). Keep the page open while recording; **Pause** and **Stop and save**. The recording is then saved: on a company (or with a company chosen on the Documents page) it is filed there, tagged *Meeting / call*; otherwise it waits in To verify, and once transcribed its company and tag are suggested again from what was said. It is always transcribed. If the upload fails, *Save the recording on this computer* keeps it. Tell the participants that you are recording.
  - **Transcripts.** Recordings up to 30 minutes are turned into text on their own when they arrive (also when they come by email); longer ones with **🎙 Transcribe**. It is done on the server itself (Whisper): the recording does not leave it, and it takes about half to the whole length of the recording, one recording at a time. The transcript appears below the player, line by line with its time: click a time to listen from there; the line being spoken is highlighted; **Find in the transcript** keeps the lines with a word. The text is stored with the document in the database (so it is in the backups): the search finds a recording by what was said, and **Ask Claude** answers on it as on a PDF. **⬇ .txt** downloads it. **✨ Summarize** has Claude write a summary (key points, figures, decisions, next steps), kept with the document; it costs a few cents and shows in *Costs*. The transcript can mishear names and numbers: check them against the recording. It does not tell who is speaking.

Above the list, a box for your words or your question, and two buttons (Enter only starts a new line, so nothing starts by mistake). Both work on **the documents listed below** (the company, tag and folder chosen on the left), or **only on the chosen ones** if at least one is chosen; the line next to the buttons says which.

- **Search** finds the documents containing all your words, in their text, title or file name. It works as in Paperbrain: accents are ignored (*societa* finds *società*), words are matched by their root (*preference* finds *preferences* and *preferred*) and as the beginning of a word (*liquid* finds *liquidation*). The best matches come first, with the words highlighted. Scanned images have no text: they are found by title and file name only.
- **Ask Claude** answers a question in plain words, e.g. *"What liquidation preference do the Series B shares have?"*. Claude reads the chosen documents (as files, so that tables stay readable), or looks among those listed for the ones that matter, and answers citing them; click one to open it. The answer appears in a minute or so.

**Uploading.** Below the search box is a thin dashed area. Drag files or whole folders from your computer onto it (or anywhere on the page), or click it to choose files (or *a folder*). You don't say which company they belong to: the app suggests it, and you correct it in To verify if needed. A company chosen at the top of the left column counts as certain.
- **Company and tag both known** (a company chosen at the top and a tag on the left, or files dropped on a tag of a chosen company): the files are filed straight away.
- **Otherwise they go to 📥 To verify** (at the top of the left column). There each file gets a suggested company and tag, a title and a date, each with a **confidence**: green from 85%, orange from 60%, red below. What you chose when dropping counts as certain (*chosen*). Claude makes the suggestion when it is configured; it reads the text (or the PDF itself if it is a scan) and takes the folder names into account. Without Claude, the suggestion comes from company names and typical words in the file and folder names and in the text.
- **Email attachments** are treated the same way: they wait in To verify, with the company of the email as a strong hint. When Claude cannot tell the email's company, its attachments still wait in To verify and get their own suggestion.
- In To verify, **✓** files a document as suggested. Choose several and use **File the selected as suggested** (or the buttons in the right column), or **Delete** them. Click a document to read it: above it, change company, tag, title or date, then **File**.
- A dropped folder becomes a folder of the company with the same name, without a first folder named after the company itself (*NeuroPath/Board 2026* becomes *Board 2026*). Sub-folders become folders such as *Series C / Legal*. Hidden system files are skipped. A file already there is not added twice.
- **Automatic filing** (administrators: user menu → *Settings*): when it is on, a document whose company and tag both reach the chosen confidence (e.g. 90%) is filed without asking. In Data it is marked *Filing: filed automatically*. The same page shows how often the suggestions you confirmed were right, which helps you choose the level.
- Each suggestion by Claude costs a few cents (see *Questions and costs*). New files wait behind questions, so a large folder does not slow your questions down.

**Correcting a document.** Above the document you are reading, **✎ Correct company, tag, folder, title or date** opens a small form; **Save**. Choosing a folder of another company moves the document to that company too. Moved to another company, a document leaves its folder (folders belong to a company) and its link to a round of the old company. If the other company already has the same file, nothing is moved and you are told. *All fields* opens the full record in Data (notes, links to investments).
- **Several at once:** choose them (Ctrl/Cmd+click, Shift+click) and, in the right column, set the tag, the company or the folder for all, or simply **drag them onto a tag or a folder** on the left.

**Deleting and the trash.** **🗑 Delete** above a document (or in the right column for the chosen ones, or dragging them onto **🗑 Trash** at the bottom of the left column) asks for confirmation and moves them to the **trash**. From that moment they are gone from every list, search, Claude question and company page. In the trash you can **Restore** them, or **Delete for good**. After 30 days they are deleted for good by themselves, file included. **Empty the trash** deletes them all at once. Only editors and administrators can delete; every change and deletion is in the change history.

**Questions and costs.** Every question to Claude is kept. *Costs* (next to the buttons, and *Questions and costs* under each answer) lists yours, newest first. You can search them, click one to read the answer again with the documents it cites, or remove it from the list. At the top: what Claude cost this month, last month and in total, for everything it did in this fund (questions, web research, emails, cap tables, report drafts), and how much of that was questions. The amounts are estimates in US dollars from the tokens used and Anthropic's list prices (`AI_PRICE_INPUT_PER_MTOK`, `AI_PRICE_OUTPUT_PER_MTOK` and `AI_PRICE_PER_WEB_SEARCH` in `.env`). The invoice in the Anthropic console is the reference.

## 10. What Claude does

Claude is used in five places. Only the first one starts by itself; the others start when you click.

| Function | Starts | What Claude receives | What comes out |
| --- | --- | --- | --- |
| Email analysis | When an email arrives (authorised senders only) | The email and its attachments | Company, deal, documents and activity filed; facts as suggestions |
| Web search | **Search the web** | The company's name and known facts | Suggestions with sources |
| Cap table from documents | **📄 From documents** (capital card) | The documents you tick | A proposed cap table to accept |
| Company update for the investor report | **Draft with Claude** | The company's reports of the quarter | A draft text in the report, to correct |
| Questions on documents | **Ask Claude** | The documents of the company and tag, or the chosen ones | An answer citing the documents |

The text of these documents and emails is sent to Anthropic. Calculations (cap table, values, IRR, exit), report statuses, the To do list and the Word report are done by the app itself, without Claude.

## 11. Funds, users and Data (administrators)

- **New fund:** fund menu (top left) › **＋ New fund…**: name, short name (e.g. LGV3), currency, optionally the Word model of the investor report. The fund starts empty.
- **Who sees which fund:** fund menu › **Funds and access…** › **Edit** › *People who see this fund*. Administrators see every fund; someone without a fund sees a page asking to contact an administrator.
- **Users and roles:** user menu › **Users** (administrators). Each row: the role, the funds a viewer or editor sees (an admin sees all), active or not, and **reset** of two-factor login for a lost phone; **Save** on the row. **New user** creates one with a one-time password, shown once, to send privately. You cannot remove your own admin role, and there is always at least one admin. (The same is in **Data › Users**.) A **viewer** sees and changes nothing; an **editor** adds and changes data and accepts suggestions; an **admin** also manages users and funds. **Reset two-factor authentication** helps a colleague who lost their phone.
- **Data** holds every table with every field, for what the pages do not show: investments, valuations, figures, share classes and events, exchange rates, Claude jobs and their cost. The **column on the left** stays in place and lists the tables by subject (Pipeline, Companies and people, Capital, Monitoring, Documents, Reports, Claude and email, Settings); type in its box to filter. Click a table: its list opens on the right, with search and filters; click a line to open its form (main fields first, the rest under **More details**); **+** next to a table adds a new line. Every change is logged (who, what, when) in **Settings › Log entries**.

## 12. How the app works: states and rules

The app is not only a place to store data: some things change by themselves, and some of your actions have effects elsewhere. This chapter says, for each kind of element, **in which states it can be**, **what moves it from one state to another** (you, or the app by itself) and **what it changes elsewhere**. When something surprises you, the answer should be here.

Three rules hold everywhere:

- **Claude never changes data by itself.** It proposes (suggestions, filing of documents); a person accepts. The two exceptions are switched on by an administrator and said below: automatic filing of documents above a confidence, and the note written from the summary of a recording you asked for.
- **What a rule decided once is not decided again.** A task made by a rule, a document already filed, an email already received: the app recognises them and never makes them twice.
- **Nothing important is deleted at once.** Documents go to the trash for 30 days; tasks and suggestions closed stay listed with who closed them; every change to the data is in the change history (Data › Log entries).

### 12.1 Deals

A deal is a round we are evaluating, in the Pipeline. It always works on a **pipeline company** (status *Prospect*), never directly on a portfolio company (section 4).

| Stage | Meaning |
| --- | --- |
| **Sourced** | Arrived, not yet looked at. |
| **Qualified** | First meeting done; worth a look. |
| **Review** | Being analysed. |
| **Due diligence** | Checking in depth. |
| **Term sheet** | Negotiating or signing terms. |
| **Invested** | We invested; the round is in the portfolio. |
| **On hold** | Paused, outside the funnel. |
| **Passed** | We said no, outside the funnel. |

**What changes the stage:** only you, by clicking a stage on the deal page (any stage, forwards or backwards). Every change is kept in the deal's history with its date.

- From **Qualified** on, the deal must belong to a fund. With a single fund it is set by itself; with several, the app asks you to choose it first (Round card › Edit).
- **Invested** first asks *where the round goes in the portfolio* (**Bring to portfolio**): either the pipeline company becomes a portfolio company (status *Portfolio*, with its documents, contacts and notes), or the round is added to a company already in the portfolio — then the deal's documents move there, its contacts are copied if not already known, and the pipeline company is archived if it has no other open deal.
- **Invested** and **Passed** set the closing date (today, if empty).
- An email about a company that already has an open deal adds to that deal; an email about a new company may create a deal at **Sourced** (section 12.6).

**Effects:** open deals (Sourced to Term sheet, and On hold) are listed in the Pipeline and in a notice at the top of the company page. A deal's **next step** or **round deadline** within 14 days appears in Home › To do (overdue in red); round deadlines between 14 and 30 days ahead appear in *Coming up*.

### 12.2 Companies

| Status | Meaning |
| --- | --- |
| **Prospect** | A company of the deal flow (the pipeline company of a deal). |
| **Portfolio** | We hold an investment. Reports are expected, figures and capital are followed. |
| **Exited** | We sold; shown with *Show exited*. |
| **Written off** | Lost; shown with *Show exited*. |
| **Archived** | Kept for history (e.g. a pipeline twin after its round went to an existing portfolio company); not listed. |

**What changes it:** *Prospect → Portfolio* happens by itself with **Bring to portfolio**; *Prospect → Archived* likewise in the case above. Every other change is made by hand in Data (company › status).

**Effects of Portfolio:** the company gets the capital card, figures, milestones and governance, and the **report rule** applies to it (section 12.4). A company in the portfolio whose deal was a follow-on keeps a separate pipeline twin for the new deal; the portfolio record changes only when a round is recorded.

### 12.3 Tasks

A task is something the fund has to do: by hand (＋ Task) or made by a **rule** (for now only the periodic reports).

| State | Meaning |
| --- | --- |
| **Open** | To do. Shown in Home › To do, in the Tasks card of its company or deal, on the Tasks page. |
| **Snoozed** | Open, but hidden until a date (⏰). On that day it comes back by itself. |
| **Done** | Closed: done (✓), with who and when. |
| **Not needed** | Closed without doing it (✕ or *Not expected*), with the reason if given. |

**What changes it:**

| Action | Result |
| --- | --- |
| **✓ Done** | Done. For a report task (**✓ Received**): also marks the report of that period as received. |
| **⏰** 1 week / 2 weeks / 1 month / a date | Snoozed until then. |
| **✕** / **Not expected** | Not needed. For a report task: that period's report is *Not expected*. |
| **Reopen** | Open again. For a report task: the report of that period is no longer counted as received by hand. |
| A rule (by itself) | Makes the task once; closes it when what it waits for happens (12.4). |

A task made by a rule has a fixed key (e.g. *report, NeuroPath, 2026-09-30*): it is made **once**. Closed by you, it stays closed; the rule will not make it again.

**Order in To do:** overdue first (red), then alerts, then what is due within 7 days, then the rest by date.

### 12.4 Periodic reports

For each **portfolio** company the app expects a report at the end of every period.

**Settings of the company** (Governance › Edit):

- **Reporting**: monthly, quarterly, every six months, annual, or **No periodic reports**. Empty means quarterly.
- **Days to send the report**: how long after the end of the period (30 by default; e.g. 120 for annual accounts).

**The period asked for** is the latest that has ended (on 2026-12-19 for a quarterly report: Q3, ended 2026-09-30). The current period is never asked before it ends. Periods that ended **before our first investment** are not asked for. With *No periodic reports* nothing is asked.

**The task.** For that period the rule makes one task, “Q3 2026 report from …”, due on the end of the period plus the days to send. The rule runs when Home, the Tasks page or the company page is opened, and every few hours in the background.

**The state of the report** is worked out each time from the facts:

| State | When | Shown as |
| --- | --- | --- |
| **Request to send** | Nothing sent yet, deadline not passed. | Task open. |
| **Requested, waiting** | The request was marked sent less than 14 days ago. | Task snoozed (hidden) for those 14 days. |
| **No answer: send a reminder** | 14 days or more after the request, still no report, deadline not yet passed. | Task open again; **Request** prepares the reminder. |
| **Missing (past the deadline)** | Deadline passed, no report, and no request in the last 14 days. | Task overdue (red); **Request** prepares the request or the reminder. |
| **Received** | A document tagged **Investor report**, **Financials** or **Board material** dated on or after the end of the period is in the company's documents (or, without a date, was uploaded after it) — or someone clicked **✓ Received**. | Task closed by itself (“Report received: …”). |
| **Not expected** | Someone clicked **Not expected** on the task. | Task closed (Not needed). |

**How a report arrives:** uploaded on the Documents page with one of the three tags; forwarded by email (its attachment waits in To verify, or is filed by itself with automatic filing; 12.5, 12.6); or filed from **To verify** with one of the three tags. As soon as it is filed, the next run of the rule closes the task.

**What can surprise:** a report tagged *Other* does not count — change its tag. A report with a date before the end of the period counts for the earlier period, not this one. Setting a company to *No periodic reports* closes its open report tasks (“no longer sends periodic reports”).

### 12.5 Documents

| State | Meaning |
| --- | --- |
| **Filed** | Has a company and a tag. Listed under the company, searchable, read by Claude. |
| **To verify** | New, waiting for its company and tag to be confirmed. Not listed under any company, not read by Claude's answers; listed in 📥 To verify. |
| **Filed automatically** | Filed by the app because its suggestion was confident enough (only when automatic filing is on). Behaves as Filed. |
| **In the trash** | Deleted: hidden everywhere, restorable for 30 days. |

**How a document arrives:**

| Way in | Result |
| --- | --- |
| Dropped with a company **and** a tag chosen (e.g. on a tag of a chosen company) | **Filed** at once. |
| Dropped otherwise | **To verify**, with a suggested company and tag. |
| Attachment of an email | **To verify**, with the email's company as a strong hint (also when the email's company was not recognised). |
| Recorded with **● Record** on a company page (or on the Documents page with a company chosen) | **Filed** there, tagged *Meeting / call*. Otherwise: To verify. |

**Suggestions in To verify:** Claude (or, without Claude, the names in the file and folder names and in the text) proposes a company and a tag, each with a confidence. What you chose when dropping counts as certain. For a recording, the suggestion is made again once its transcript is ready.

**What changes the state:**

| Action | Result |
| --- | --- |
| **✓** / **File the selected as suggested** / **File** | To verify → Filed. A folder is created from the folder it was dropped in. If the company already has the same file, the new copy is removed. |
| Automatic filing (Settings, administrators) | To verify → Filed automatically, when **both** company and tag reach the chosen confidence. |
| **Correct company, tag…** / dragging onto a tag or folder | Filed stays Filed, with new values. Moved to another company, it leaves its folder and its link to a round; refused if that company already has the file. |
| **🗑 Delete** | → In the trash. |
| **Restore** | In the trash → back as it was. If the same file was filed again meanwhile, the copy in the trash is deleted instead. |
| 30 days in the trash, **Delete for good**, **Empty the trash** | Gone for good, with its file. |

**A file is never kept twice for the same company** (same content, whatever the name): uploading it again says “already here”.

**Recordings (audio, video):** transcript *waiting → transcribing → done* (or *failed*, with **Try again**). Recordings up to 30 minutes, and every recording made with ● Record, are transcribed by themselves; longer ones with **🎙 Transcribe**. **✨ Summarize** writes the summary and, for a filed recording, the note of the call in Notes (12.7).

### 12.6 Emails

| State | Meaning |
| --- | --- |
| **Received** | Stored; being analysed or waiting for its fund. |
| **Processing** | Claude is reading it. |
| **Done** | Read: note written, attachments in To verify, suggestions waiting. |
| **Company not recognised** | Claude could not tell the company: choose it in Inbox and analyse again. Its attachments already wait in To verify. |
| **Sender not allowed** | Not analysed: the sender is not on the allowed list, or the mail server could not confirm it comes from that address. |
| **Failed** | Something went wrong (e.g. Claude not configured); **Analyse again** in Inbox. |

**What an analysed email does:** finds the company (or creates a pipeline company), adds to the open deal or creates one at **Sourced** (not for a portfolio company sending a report, unless it is about a new round), writes a note *Email* on the company or deal, puts the attachments in To verify, and makes **suggestions** (12.8) for what it read: round terms, investors, people, dates of meetings, figures. An email received twice is stored once. An email sent without the fund in the address waits for an administrator to choose the fund.

### 12.7 Notes, agenda and news

An entry is in one of three lists, by its kind and date:

| List | What goes there |
| --- | --- |
| **Agenda** | Board meetings and general assemblies (any date), and **any entry dated in the future**. Ahead first, then past. |
| **News** | Entries of kind News. |
| **Notes** | Everything else: calls, meetings, emails, notes dated today or before. |

So a meeting planned for next week is in the Agenda, and moves to Notes by itself once its day has passed (unless it is a board meeting or general assembly, which stay in the Agenda).

**Effects:** a **general assembly** dated ahead is the company's *Next general assembly* (Governance, key figures) and shows in Home › *Coming up*; the latest one past is the *Last general assembly*. Board meetings and meetings ahead within 30 days also show in Coming up. Entries come from you, from emails (a note *Email*; convocations become dates in the Agenda once their suggestion is accepted), from Claude's web search (news, once accepted) and from the summary of a recording (a note linked to it).

### 12.8 Suggestions from Claude

| State | Meaning |
| --- | --- |
| **Pending** | Waiting for a decision, at the bottom of the company or deal page; counted in Home › To do. |
| **Accepted** | Applied to the data. |
| **Rejected** | Not applied. |

**Accept** applies it: a company detail is written, a round detail set, an investor added to the round, a person added or updated, a past round added to the funding history, a date added to the Agenda, a news item added, figures added (values already there are kept), a cap table recorded. If it cannot be applied (e.g. a wrong date), it stays pending with the reason. Nothing changes until someone accepts. The same suggestion is not proposed twice while it is pending.

### 12.9 Claude's work in the background

Questions, web searches, emails, cap tables, report drafts, filing suggestions and summaries are **jobs**, done one at a time by the worker: *queued → running → done* or *failed* (with the reason). Questions and other jobs go before filing suggestions, so a large folder never delays a question. A job left *running* for 45 minutes (e.g. the server restarted) is marked failed. Transcriptions are done by a separate service, one recording at a time, and never delay Claude's jobs. What each job cost is in *Costs*.

### 12.10 Home

- **To do** gathers: open tasks (12.3), deals with a next step or deadline within 14 days, runway below 6 months, cap table checks that do not add up, pending suggestions (one line per company or deal), emails to sort out, documents to verify.
- **Coming up** (next 30 days): agenda dates, planned milestones, round deadlines beyond 14 days, and the date the current reports are due.
- **Key figures** are computed each time from the investments, valuations and figures of the fund.

### 12.11 Funds and who sees what

Every element belongs to one fund. You see the fund chosen at the top left, and only the funds you were given (administrators see all). A new element takes the fund you are working in, or the fund of its company or deal. Claude's jobs read only the documents of their own fund.

## 13. Common problems

| Problem | What to do |
| --- | --- |
| "Entered token is not valid" at login | Wait for the next code and type it quickly; check that the phone's clock is set automatically. |
| Lost or new phone | Sign in with a backup token, or ask the administrator to reset your two-factor authentication. |
| The page still looks old after an update | Reload with **Ctrl+Shift+R**; check the version next to **VC Manager**. |
| Value of our stake is empty | Record the round with its price per share, or add a valuation (**⋯ More › Revalue the company**). |
| Multiple or IRR missing for EUR/USD amounts | An exchange rate is missing: add it in **Data › Exchange rates**. |
| A warning under the capital table | In full detail: check that every class has its issued shares and that our shares match the share register. |
| An email does not appear in **Inbox** | Check that it was sent from an authorised address to the fund's address; wait two minutes. |
| "Company not recognised" on an email | In **Inbox**, choose the company and click **Analyse again**. |
| A Word or Excel file cannot be shown | Click **Download** to get it. |

For the administrator: installation, updates, backups and the Claude and mailbox settings are described in the deployment guide (DEPLOY.md in the code repository).
