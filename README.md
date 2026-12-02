# Munimentum

Your own Microsoft 365 data, kept where you can reach it: Teams chats and
channels with the files they share, your organization, Outlook mail,
calendar, contacts, OneDrive files, SharePoint libraries and pages, Planner
boards, To Do lists and OneNote notebooks — exported through Microsoft Graph
and searchable offline, in the app or through an MCP client such as Claude.

**The magic:** all via delegated access, no admin consent required.

> **munimentum** *(Latin)* — a rampart; and, in medieval usage, a deed: the
> document you keep because it is the proof of what is yours. A walled
> place for records that would otherwise live only in someone else's cloud.

Nothing leaves your machine except the calls to Microsoft Graph — see
[PRIVACY.md](PRIVACY.md). Whether you may export the data is yours to check:
delegated access makes it possible, not permitted.

## Download and run

Bundles are attached to every [release](../../releases), nothing to install:
`Munimentum-macos-arm64.dmg` for Macs with Apple Silicon, `Munimentum-windows-x64.zip`
for Windows 10/11, `Munimentum-linux-x64.tar.gz` for Linux (glibc 2.39+).

On macOS drag the app to *Applications*; on Windows and Linux unpack the
archive. Windows asks once on first launch, because the build carries no
code-signing certificate: *More info* → *Run anyway*. The app has no window of
its own — it opens a page in your browser, and the power button at the top
right quits it. Started again while it runs, it only reopens that page. A newer
release is announced at start, notes and download link included.

## Signing in

Two ways, chosen under *Settings › Microsoft Access*; the first start
points there. Signing in stores a refresh token on this machine, readable
only by you; *Sign out* deletes it, and your password is never seen.

| | Needs | Lasts |
|---|---|---|
| **Access key** | nothing but the [Graph Explorer](https://developer.microsoft.com/en-us/graph/graph-explorer) | a few hours, then paste again |
| **Sign in** | one sign-in, optionally your own app registration | weeks — the schedule keeps running unattended |

## What it does

One page with three doors — **Build archive**, **Explore archive** and
**Cases** — two side rooms, *Insights* and *Settings*, and **Help**, which
walks you through the real interface in six chapters.

### Build archive

One line says how current the archive is, one button updates it. Below sit
the sources as cards; tick what should come along — nothing is preselected,
because any one source can mean tens of thousands of items.

| Source | What comes along |
|---|---|
| **Mail, calendar, contacts** | every folder you choose as `.eml`, `.ics`, `.vcf`; the calendar as a window of months back plus everything ahead, a series as one file with its exceptions |
| **Teams** | 1:1, group, meeting and channel chats as readable HTML; on request the files shared in them and the channels' file folders, minus the extensions you exclude (links to SharePoint pages from the start) |
| **OneDrive** | a mirror of your files, each held against Microsoft's own checksum, earlier versions kept |
| **SharePoint** | libraries – or single folders in them – behind the addresses you paste, each with its own cadence, with type filters, a size cap and a size preview; the sites' pages as standalone HTML |
| **Planner** | one `board.html` per plan: buckets, cards, checklists, comments; referenced files on request |
| **To Do** | one `list.html` per list: open and done tasks with steps, dates, notes, attachments |
| **OneNote** | every page as standalone HTML with its images and attachments, notebook by notebook |
| **Organization** | a chip on the Teams card: who reports to whom across the tenant, as Teams' profile card shows it – a manager who left kept in the line – kept as one file whose every change is a version; downloadable as CSV with each person's company; needs `User.Read.All`, which some tenants grant only with an admin's consent |
| **Added by hand** | what Microsoft 365 does not hold – a scanned letter, a contract, a mail handed over as a file: an `.eml`, `.ics` or `.vcf` is read as mail, appointment or contact, any other file is found by the title, date, people and description you type (its content is not read); a note can go with all files or with each; kept apart from Microsoft's, marked *added by hand* – a filter of its own in the search and an entry of *Files* –, taken in by a run of its own |

Every run asks Microsoft only for what changed and counts only that as new.
Deleted items stay in the archive with a marker — that is the point of keeping one — and nothing in it is ever deleted by a run: a replaced file keeps its
**earlier version**, and a **chain of checksums** records what lay here when. A
run shows progress, steps and log in its window. Which folders, chats and lists
come along is a list of include and exclude rules per source (*Show export
list*); a **schedule** repeats the run, and a **sync cadence** — always, daily,
weekly, monthly — can be set per source, per part of it or for a single folder.

### Explore archive

Five ways in: **Search**, **Calendar**, **Contacts**, **Files**, **Organization**
– the tenant in any version, by role, its changes, seniority, health, as CSV.
Only Search searches; the rest hand it source, month, folder or person.

**Search.** Three kinds, chosen in the field: *Text search* finds the words
that actually occur, best matches first — a phrase in quotes must occur as
it stands; *Similar search* finds related wording; *AI answer* answers a
question in a paragraph with source numbers. The last two need
[Ollama](#optional-ollama). Filters are a row of pills: person, source (several at once),
date, folder, file type, case, internal or external parties, items no
longer at Microsoft, what was added by hand, mails with an attachment, and the lines *From*, *To*,
*Cc*, *Bcc* for mail. Nothing searches until you press *Search*.

A chosen hit opens on the right with the facts its kind is known by — a mail
its lines, folder and attachments, each a download — then *Open original*,
*Add to case*, *Find similar*, *Note* (your own note on the item, earlier wordings kept; MCP clients read it), *Save as PDF* (mail, appointment, contact, to hand on: facts and text – a mail with its quoted history, HTML as text, attachments by name – ending with the original's name, SHA-256 and export time), a link to copy, and the content; below it,
its **versions**, a conversation and a file's checksums, each in a fold;
*List* clicked again gives it the whole width. **History** keeps each search by
its criteria, never its hits; **Saved** keeps them under a name, with the
case a search files into and whether it collects by itself.

A result has **three views**: *List*, the page the search answered;
*Timeline*, every hit in the order it happened under a band of months that
narrows the rows to one; and *People*, everyone the hits name by their last
contact, *external* marked. The last two take the whole result.

**Calendar** shows the appointments by week or month: every date of a series,
deleted ones marked, those recovered from invitation mails. **Contacts** merges
the Outlook address book – title, company, department, numbers – with everyone in the
communication, list or picture, one entry per address: mails received and sent, three pills narrow by origin, by what the mail says (*frequent contacts*) and hide your own domain, names without an address and whom you ignore, a signature (read automatically with each index run and marked on the card, so check it; *possible update* where it names a number or address the card lacks) –
and *Add to address book* or *Ignore* for who has no card: Munimentum's own card, kept in your profile; *Versions* shows what a card said before, field by field. **Files** walks the drives, originals a click away.

### Cases

A case collects what belongs to one matter — hits, whole result lists and
saved searches, from every source — without copying anything: it points at
items by a key that survives a rename or a move. Every hit carries a tick;
the chosen one offers *Add to case*, the ticked ones a bar above the list,
and *Whole result into a case…* takes all of them.

A case has a **casebook** of short dated notes, **folders** one level deep,
a filter field, three views — *Folders*, *Timeline*, *People* — and a
**remark** on every item saying why it is there – written in one window with the item's note. A saved search attached to
it says what it finds today that the case lacks — or, switched to
**automatic**, files that by itself with every run that updates the index.
Changed items are marked; *Compare* shows the version they came with.
**Export case…** writes one ZIP: originals by folder and source,
`index.html`, `timeline.html`, `items.csv`, the casebook, earlier versions
of changed items, and `SHA256SUMS.txt` with an `evidence/` folder anyone can
check without the app. *Close case* makes it read-only and records every
original's checksum; *Delete case* touches nothing in the archive.

### Insights

What the archive holds, computed per index run: messages, people and period,
the mirrored files, disk usage, and the **gaps** — months without a message.
On request a **completeness balance** against Microsoft for the sources you
tick: what is here, open, excluded, deleted but kept, and what Microsoft
refuses to hand out; *Fetch now* fetches what a row found open. **Archive and
bookkeeping** checks every export and its checksums against the disk, asking
nobody; a finding is fetched again, noted, or recorded as it lies — each asks
first, none deletes. **Runs** keeps every run with its log.

### Settings

Microsoft Access, Sources, Schedule, AI (Ollama), MCP clients, Profiles,
Evidence, App, Expert mode — one card each on one running page, every setting
with an **(i)** that says what changes. *Evidence* keeps earlier versions and can
have runs time-stamped (RFC 3161). The App card holds notifications, how long the
search history is kept, where case exports land, your organisation's mail domains
(what *external* means), your own addresses, what makes a frequent contact, how many people *Contacts*
lists, and *Report a problem*: a GitHub issue with the log, anonymised, yours to send.

## Search with an MCP client

A built-in MCP server hands the archive to Claude Code, Claude Desktop or any MCP
client on this machine only: every source with its filters, whose archive it is and
how far it reaches, item versions, the org chart on any day, its health in numbers,
your mail contacts (the ones you ignore marked), their signatures by address or name and the contacts you added, your cases to attach. Citations open the item
in the app and hold against the checksum chain; three [skills](skills/README.md)
teach research, case work and evidence, served or installed by hand; search, case
writes and verification ask for a token first (`get_guide`). It changes a case
only when *MCP clients may change cases* is on under *Settings › MCP clients*,
and then only adds, marked *via MCP*; the card prints the snippet.

> The server has **no authentication**. It binds to `127.0.0.1` only and
> checks the `Host` and `Origin` headers, so a web page you visit cannot
> reach it. Leave it that way.

## Optional: Ollama

Without [Ollama](https://ollama.com) the app exports, indexes and searches
by text. With it, *Similar search*, the *AI answer* and the proposed name
for a saved search become available, all on your machine. The app offers to
help you install it; *Settings › AI* turns it off for good.

## Where the data goes

The app folder is fixed — macOS `~/Library/Application Support/Munimentum`,
Windows `%LOCALAPPDATA%\Munimentum`, Linux `~/.local/share/Munimentum` — and
holds one **profile** per archive under `profiles/`: its settings, access token
and run history, and below it the **data folder** (all exports) and the **index
folder** (keep it on a fast disk), each able to point elsewhere in *Settings*.
Changing a path moves nothing: **Munimentum never moves your data** — copy the
folders yourself, then set the paths. More than one account means more than one
profile, created from *Settings › Profiles*; the app asks on start which to
open, each refuses another mailbox than its first until *Release binding*,
nothing crosses between them, and deleting the folders leaves nothing behind. Done with a mailbox? *Seal profile* under *Settings › Microsoft Access*: it asks Microsoft nothing more – what would stays greyed, its tooltip names the seal – the archive stays searchable, and *Lift seal* opens it again.

## From source

Python 3.12 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate          # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python3 app.py
python3 -m testdata.build --profile testdaten   # an invented archive…
python3 app.py --profile testdaten              # …to look at without an account
```

Bug reports are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md), or
[SECURITY.md](SECURITY.md) for a security issue.
