# Privacy

Munimentum has no backend. There is no account, no sign-up, no telemetry and no
analytics, and nothing you export ever reaches the author of this software.

## What leaves your machine

| To | Why | Optional |
|---|---|---|
| Microsoft Graph | fetching your own data — this *is* the export | no |
| Microsoft's sign-in (`login.microsoftonline.com`) | only with *Sign in*: when you sign in, and when a run renews its key — showing whether you are signed in reads the file on disk | yes, the pasted key needs none |
| `api.github.com` | one check at startup for a newer release | yes, *Settings* |
| your local Ollama | similar search, the AI answer, a name for a search you save | it never leaves the machine |
| the time-stamp service you name | after a run, the 32-byte checksum of the evidence chain (and of a closed case's list), to have it signed – no names, no contents | yes, off until you name one under *Settings › Evidence* |

That is the complete list. No crash reports, no usage statistics, no error
tracking, no fonts or scripts loaded from a CDN.

## What stays here

Settings, access token and run history live in a fixed folder in your user
profile; exports and the search index live below it by default and can each
point elsewhere — all paths are shown in *Settings*. While the app runs, an
`instance.json` in the profile's folder names the port it answers on, so a
citation an MCP client quotes can link into it; quitting removes it. Every archive is
a profile folder of its own below that one, with its own token, exports and
index, and a small `account.json` naming the mailbox it belongs to – its
address and Microsoft's ids for it – so that a key or sign-in of another
mailbox is refused there – and, once you seal it, a `sealed.json` with
nothing but the date; nothing crosses between profiles, and the only things outside them are
a small file naming the one opened last, the start-up log, and what the update
check remembers of GitHub's last answer so it need not ask again. Each
export's bookkeeping — change tokens, inventories, for Teams the message texts
the pages are rendered from — sits in a `state.db` inside its export folder,
nowhere else. With *Organization* ticked the archive also holds what the
directory says of your colleagues — names, titles, departments, offices, mail
addresses and who reports to whom — as one file below the Teams folder, every
earlier state of it kept; its `state.db` holds every account the directory
named, guests and disabled ones included, so a changed rule needs no second
reading. What you add by hand lies in a
folder of its own beside the export folders (`uploads_export/`), with what
you typed about each file; while a file waits to be added it lies in the
profile's folder, and is dropped once it is a day old – at the app's next
start or the next upload – when you do not add it.
Beside the export folders lie two more of the archive's own:
`versions/` with the earlier version of every file a run replaced, and
`evidence/` with the chain of checksums the archive keeps of itself, the time
stamps a service signed and the list a closed case wrote down. The search
history, saved searches and cases sit in a `faelle.db` next to the profile's
settings: the history keeps a search's criteria — words, kind of search,
filters — never its hits, for as long as *Settings › App* says (or not at
all), and a case keeps pointers into the archive plus what a hit said when it
was added, the remarks you write on its items, and the keys of items you
removed by hand, so that a search set to collect automatically does not put
them back. The contacts you add to the address book in the app are rows in
the same file – name, mail address, what you typed, the mail signature as last
read, and what a card said before each change or its removal – and are never
sent to Microsoft; the addresses and names you set to be ignored there lie beside them, and so do the mail signatures an index run reads for the people the address book lists, each with the time it was read. A note you write on an item is a row there too, by the item's key, with what it said before each change. Three things leave the app's folders, each only when you ask: a
**case export**, a ZIP of copied originals under the path you chose (your
Documents folder by default), and the **organization as CSV**, the names and
titles of colleagues – mail addresses only when you tick them – and a single
mail, appointment or contact **as a PDF**, both where your
browser saves downloads. From there on they are yours to move, share or
delete. The app serves its interface on `127.0.0.1` and is
not reachable from your network. System notifications are posted locally
through the operating system. Delete those folders and nothing of it remains.

## Two places worth knowing about

**Report a problem** builds a GitHub issue from the log and some system
details — optionally including the kind of your last interface actions (tab,
search, run; never content, kept only in the memory of the open page). The app
sends nothing: e-mail addresses and user names in paths are replaced,
settings that name people, domains or places appear only by their size, the
full text is shown for you to edit, and you submit the form yourself.
Folder names and subject lines are beyond what a pattern can catch, so read it
before posting.

**The MCP server** hands your archive — and what the app knows about it:
coverage, the run history with the logs those runs wrote, the completeness
balance against Microsoft, the analytics figures, your cases and saved
searches, the earlier versions of items and their checksums, the organization
in every version the archive holds, whom you exchange mail with, the signatures
under their mails, the contacts you added and the note you wrote on an item it reads — to any MCP client, Claude for one,
on `127.0.0.1`. It reads; it changes a case only when *MCP clients may
change cases* is on under *Settings › MCP clients*, and then only adds.
What the client does with the passages it reads is governed by your
agreement with its provider — Anthropic for Claude — not by this app.
