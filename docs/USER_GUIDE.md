# VC Manager – User guide

## In brief

VC Manager is where the fund follows its **deals** and its **portfolio companies**: rounds, cap tables, our position, documents, reports and events.

- **Where:** in a browser at <https://leo.internet-box.ch>, on a computer, iPad or phone. Nothing to install.
- **What you need:** a user account from the administrator, and an authenticator app on your phone (Microsoft or Google Authenticator).

Three principles shape the whole app:

1. **Each fund is a separate space.** You always work inside one fund, chosen at the top left. Nothing is shared between funds.
2. **Deal flow and portfolio are kept apart.** A deal is evaluated in the **Pipeline**; when we invest, its round goes to a company in the **Portfolio**.
3. **Claude proposes, you decide.** What Claude reads in an email or finds on the web arrives as a **suggestion**; it becomes data only when someone clicks **Accept**.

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
  - **Governance**: our board role, reporting frequency, last report, assemblies, data room, and the latest period's **report** with its status (section 6).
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

## 5.5 Tasks

One list of what the fund has to do, in **Home › To do**, in the **Tasks** card of each company and deal, and on the **Tasks** page (*All tasks*, in To do).

- **＋ Task**: what (sign the waiver, pay the Series C instalment, send the proxy…), the kind (signature, payment, send / reply, prepare a meeting, other), the due date, the company and notes.
- On each task: **✓ Done**; **⏰** snoozes it for a week, two weeks, a month or until a date (it is hidden until then, and comes back); **✕** not needed (you can say why). Done or not needed, a task stays in *Done or not needed* on the Tasks page, with who closed it and when, and can be **reopened**.
- **Tasks made by the fund's rules.** For now one rule: the **periodic report** of each portfolio company. For the latest period that ended it makes one task, “Q3 2026 report from …”, due the number of days after the period set for the company (Governance › *Days to send the report*, 30 by default). It is made once: what you decide on it stays. It closes by itself when a report of the period arrives (a document tagged Investor report, Financials or Board material, uploaded, sent by email or filed from To verify). On the task: **Request** prepares the email to ask for it (marking it sent snoozes the task for 14 days, then it comes back if nothing arrived), **✓ Received** when it came by other ways, **Not expected** when there is no report for that period. No task is made for a company whose reporting is set to **No periodic reports**, nor for periods that ended before our first investment.
- Next: more rules (general assemblies and board meetings to prepare, deal deadlines, payments of committed rounds) and tasks proposed by Claude from emails.

## 6. Company reports

Each portfolio company sends a report at the end of every period (quarterly, unless **Governance › Reporting** says otherwise; **No periodic reports** when it sends none), within the **days to send the report** set in Governance (30 by default; e.g. 120 for annual accounts). Periods that ended before our first investment are not asked for. Each report to obtain is also a **task** (section 5.5): it closes by itself when the report arrives. The app tells you where each one stands; it prepares the emails, but you send them from your own mailbox.

The report of the latest period is shown in the company's **Governance** card, on the **Reports** page (all companies) and on **Home** (those needing action).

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

## 12. Common problems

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
