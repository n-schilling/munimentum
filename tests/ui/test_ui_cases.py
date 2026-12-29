"""Working with a case: filling it, ordering it, saying why, closing it.

A case is the one part of the app that writes: items point into the
archive, notes and remarks say why they are there, folders order them, and
closing freezes the lot. These tests walk that from the search side and
from the case side, and check the case afterwards.

Each test makes its own case with its own name – the app under test is
shared for the whole session, so nothing may depend on what ran before.
"""

from urllib.parse import quote

import pytest

from playwright.sync_api import expect

from testdata import people
from tests.ui.helpers import (fill_case, hit_title, make_case, make_folder,
                              open_app, texts)

pytestmark = pytest.mark.ui

EN = texts("en")
PROJECT = people.PROJECT


# --------------------------------------------------------------------------
# Driving the case door
# --------------------------------------------------------------------------
def open_case(page, archive, name):
    """The cases door with that case opened."""
    open_app(page, archive, tab="faelle")
    liste = page.locator("#faelle-liste")
    expect(liste).to_contain_text(name)
    liste.locator(".fall", has_text=name).first.click()
    expect(page.locator("#fall-kopf")).to_contain_text(name)
    return page.locator("#fall-detail")


def expand_all(page):
    """Every fold open – they start closed, so nothing inside is clickable."""
    page.locator("#fall-werkzeug-ordner").get_by_title(EN["cases.fold.open"]).click()
    expect(page.locator("#fall-inhalt .eintrag").first).to_be_visible()


def fold(page, label):
    """One fold of the folders view, opened – they all start closed."""
    stelle = page.locator("#fall-inhalt details.gruppe", has_text=label).first
    stelle.locator("summary").first.click()
    return stelle


def add_dialog(page):
    dialog = page.locator("#modal")
    expect(dialog).to_be_visible()
    return dialog


def search_and_open_first(page, archive, term):
    """A search, and its first hit chosen – the way into a case."""
    open_app(page, archive, tab="suche")
    page.fill("#q", term)
    with page.expect_response(lambda r: "/api/v1/search" in r.url):
        page.locator(".suchzeile").get_by_role("button", name=EN["search.go"],
                                               exact=True).click()
    page.wait_for_function(
        "t => !document.getElementById('results').textContent.includes(t)",
        arg=EN["search.running"])
    hits = page.locator("#results .hit")
    expect(hits.first).to_be_visible()
    return hits


# --------------------------------------------------------------------------
# Making one, filling it
# --------------------------------------------------------------------------
def test_a_case_is_made_in_the_cases_door(archive_page, archive):
    name, about = f"{PROJECT} handover", "Everything the handover needs."
    open_app(archive_page, archive, tab="faelle")
    archive_page.locator("#tab-faelle .abschnitt-kopf button.act").click()
    dialog = add_dialog(archive_page)
    dialog.locator("#fall-name").fill(name)
    dialog.locator("#fall-beschreibung").fill(about)
    dialog.get_by_role("button", name=EN["cases.new.do"], exact=True).click()
    expect(dialog).to_be_hidden()
    # The case opens straight away, and stands in the list beside it.
    kopf = archive_page.locator("#fall-kopf")
    expect(kopf).to_contain_text(name)
    expect(kopf).to_contain_text(about)
    expect(kopf.locator(".tag.offen")).to_have_text(EN["cases.status.offen"])
    expect(archive_page.locator("#faelle-liste")).to_contain_text(name)
    # A fresh case says what it is missing instead of showing nothing.
    expect(archive_page.locator("#fall-inhalt")).to_contain_text(EN["cases.items.none"])


def test_a_hit_goes_into_the_folder_it_is_meant_for(archive_page, archive):
    name = f"{PROJECT} rollout files"
    case_id = make_case(archive, name)
    make_folder(archive, case_id, "Plans")
    hits = search_and_open_first(archive_page, archive, f"{PROJECT} rollout plan")
    titel = hit_title(hits.first)
    hits.first.click()
    archive_page.locator("#detail").get_by_role(
        "button", name=EN["cases.add.one"]).click()
    dialog = add_dialog(archive_page)
    dialog.locator(f'input[name=fall-wahl][value="{case_id}"]').check()
    dialog.locator("#fall-wahl-ordner").select_option(label="Plans")
    dialog.get_by_role("button", name=EN["cases.add.do"], exact=True).click()
    expect(dialog).to_be_hidden()
    # The hit says where it went, without leaving the result.
    expect(archive_page.locator("#results .hit").first.locator(".im-fall")).to_be_visible()
    # And the case has it, in that folder.
    open_case(archive_page, archive, name)
    ordner = fold(archive_page, "Plans")
    expect(ordner).to_contain_text(titel)


def test_ticked_hits_go_into_a_case_through_the_bar(archive_page, archive):
    name = f"{PROJECT} two of them"
    hits = search_and_open_first(archive_page, archive, PROJECT)
    for i in range(2):
        hits.nth(i).locator("input.wahl").check()
    leiste = archive_page.locator("#auswahl-leiste")
    expect(leiste).to_be_visible()
    expect(leiste.locator("#auswahl-zahl")).to_have_text(EN["cases.selected"].format(n=2))
    leiste.get_by_role("button", name=EN["cases.add.selected"]).click()
    dialog = add_dialog(archive_page)
    dialog.locator("#fall-wahl-neu").fill(name)
    dialog.get_by_role("button", name=EN["cases.add.do"], exact=True).click()
    expect(dialog).to_be_hidden()
    open_case(archive_page, archive, name)
    expect(archive_page.locator("#fall-kopf .meta")).to_contain_text("2")


def test_the_whole_result_goes_into_a_case(archive_page, archive):
    name = f"{PROJECT} printer trouble"
    hits = search_and_open_first(archive_page, archive, '"printer mapping"')
    anzahl = hits.count()
    assert anzahl > 1
    archive_page.locator("#alle-in-fall").click()
    dialog = add_dialog(archive_page)
    dialog.locator("#fall-wahl-neu").fill(name)
    dialog.get_by_role("button", name=EN["cases.add.do"], exact=True).click()
    expect(dialog).to_be_hidden()
    expect(archive_page.locator("#treffer-meldung")).to_contain_text(name)
    open_case(archive_page, archive, name)
    expect(archive_page.locator("#fall-kopf .meta")).to_contain_text(str(anzahl))


# --------------------------------------------------------------------------
# Saying why, ordering, taking back
# --------------------------------------------------------------------------
def test_a_note_goes_into_the_casebook(archive_page, archive):
    name = f"{PROJECT} with a casebook"
    case_id = make_case(archive, name)
    fill_case(archive, case_id, PROJECT, 2)
    text = "Handover agreed for the first of July."
    open_case(archive_page, archive, name)
    buch = fold(archive_page, EN["cases.book"])
    buch.locator("#notiz-neu").fill(text)
    buch.get_by_role("button", name=EN["cases.note.add"], exact=True).click()
    expect(buch.locator(".notiz .text")).to_have_text(text)
    expect(archive_page.locator("#fall-kopf .meta")).to_contain_text(
        EN["cases.facts.notes"].format(n=1))


def test_a_note_being_written_survives_a_redraw(archive_page, archive):
    """The case is drawn again when the item notes have arrived – by then
    somebody may be writing."""
    name = f"{PROJECT} with a slow start"
    case_id = make_case(archive, name)
    fill_case(archive, case_id, PROJECT, 2)
    held = []
    archive_page.route("**/api/v1/notes/keys", lambda route: held.append(route))
    open_case(archive_page, archive, name)
    feld = fold(archive_page, EN["cases.book"]).locator("#notiz-neu")
    feld.press_sequentially("Handover agred")
    for _ in range(2):
        feld.press("ArrowLeft")
    archive_page.evaluate("document.querySelector('#fall-kopf .meta').id = 'before'")
    assert held
    for route in held:
        route.fulfill(json={"ok": True, "items": ["mail:nobody"]})
    expect(archive_page.locator("#before")).to_have_count(0)      # drawn again
    archive_page.keyboard.type("e")
    expect(feld).to_have_value("Handover agreed")
    feld.press("Enter")
    buch = archive_page.locator("#fall-inhalt details.gruppe", has_text=EN["cases.book"]).first
    expect(buch.locator(".notiz .text")).to_have_text("Handover agreed")
    expect(feld).to_have_value("")


def test_a_note_that_was_not_saved_stays_in_the_field(archive_page, archive):
    name = f"{PROJECT} with a refused note"
    make_case(archive, name)
    other = f"{PROJECT} with nothing written"
    make_case(archive, other)
    open_case(archive_page, archive, name)
    feld = fold(archive_page, EN["cases.book"]).locator("#notiz-neu")
    archive_page.route("**/api/v1/cases/*/notes", lambda route: route.fulfill(
        status=409, json={"ok": False, "error": "srv.case.closed"}))
    feld.fill("Not lost")
    with archive_page.expect_response("**/api/v1/cases/*/notes"):
        feld.press("Enter")
    # A filter takes the field away, and gives it back with what it held.
    archive_page.locator("#fall-filter").fill("nothing like it")
    expect(feld).to_have_count(0)
    archive_page.locator("#fall-filter").fill("")
    expect(feld).to_have_value("Not lost")
    # Another case is another casebook.
    archive_page.locator("#faelle-liste .fall", has_text=other).first.click()
    expect(archive_page.locator("#fall-kopf")).to_contain_text(other)
    expect(feld).to_have_value("")


def test_a_note_on_the_item_and_a_remark_in_the_case_share_one_window(archive_page, archive):
    """One button on the row: the note belongs to the item and shows in
    Explore too, the remark belongs to this case and shows in its row."""
    name = f"{PROJECT} with a remark"
    case_id = make_case(archive, name)
    eintraege = fill_case(archive, case_id, f"{PROJECT} rollout plan", 1)
    grund, herkunft = "The draft everything else refers to.", "Handed over on paper, scanned the same day."
    open_case(archive_page, archive, name)
    expand_all(archive_page)
    zeile = archive_page.locator("#fall-inhalt .eintrag").first
    expect(zeile.locator("button.nur-ikon")).to_have_count(1)
    zeile.locator(f'button[title="{EN["note.row"]}"]').click()
    dialog = add_dialog(archive_page)
    expect(dialog).to_contain_text(EN["note.field.item"])
    expect(dialog).to_contain_text(EN["note.field.case"])
    dialog.locator("#bemerkung-text").fill(grund)
    dialog.locator("#item-note-text").fill(herkunft)
    dialog.get_by_role("button", name=EN["note.save"], exact=True).click()
    expect(dialog).to_be_hidden()
    zeile = archive_page.locator("#fall-inhalt .eintrag").first
    # The remark stands in the row; the note is the item's and only marks the button here.
    expect(zeile.locator(".bem")).to_have_text(grund)
    expect(zeile).not_to_contain_text(herkunft)
    expect(zeile.locator(f'button.has-note[title="{EN["note.row.has"]}"]')).to_be_visible()
    expect(zeile.locator(".t")).to_contain_text(eintraege[0]["title"][:20])
    # Opened again both are in their fields; the note changed here keeps what it said.
    zeile.locator("button.has-note").click()
    dialog = add_dialog(archive_page)
    expect(dialog.locator("#bemerkung-text")).to_have_value(grund)
    expect(dialog.locator("#item-note-text")).to_have_value(herkunft)
    dialog.locator("#item-note-text").fill(herkunft + " Page 3 is missing.")
    dialog.get_by_role("button", name=EN["note.save"], exact=True).click()
    expect(dialog).to_be_hidden()
    zeile.locator("button.has-note").click()
    dialog = add_dialog(archive_page)
    dialog.locator("#item-note-fold summary").click()
    expect(dialog.locator("#item-note-earlier blockquote")).to_have_text(herkunft)
    # In Explore the item shows its note below the facts – and nothing of the case's remark.
    archive_page.goto("about:blank")
    archive_page.goto(f"{archive.base}/#item={quote(eintraege[0]['key'], safe='')}")
    expect(archive_page.locator("#detail-note .note-text")).to_have_text(herkunft + " Page 3 is missing.")
    expect(archive_page.locator("#detail")).not_to_contain_text(grund)
    archive_page.locator("#detail-note-button").click()
    dialog = add_dialog(archive_page)
    expect(dialog.locator("#bemerkung-text")).to_have_count(0)
    dialog.get_by_text(EN["note.remove"], exact=True).click()
    expect(dialog).to_be_hidden()
    expect(archive_page.locator("#detail-note")).to_be_empty()


def test_an_item_leaves_the_case_and_stays_in_the_archive(archive_page, archive):
    name = f"{PROJECT} one too many"
    case_id = make_case(archive, name)
    eintraege = fill_case(archive, case_id, PROJECT, 2)
    titel = eintraege[0]["title"]
    open_case(archive_page, archive, name)
    expand_all(archive_page)
    zeilen = archive_page.locator("#fall-inhalt .eintrag")
    expect(zeilen).to_have_count(2)
    zeilen.locator(f'button[title="{EN["cases.item.remove"]}"]').first.click()
    expect(archive_page.locator("#fall-inhalt .eintrag")).to_have_count(1)
    # The archive never lost it – the search still finds it.
    hits = search_and_open_first(archive_page, archive, titel)
    expect(hits.first).to_contain_text(titel[:20])


def test_the_case_shows_the_same_items_as_a_timeline_and_by_people(archive_page, archive):
    name = f"{PROJECT} three views"
    case_id = make_case(archive, name)
    fill_case(archive, case_id, f"{PROJECT} offer proposal", 3)
    open_case(archive_page, archive, name)
    # Timeline: the items in the order they happened.
    archive_page.locator('#fall-sichten [data-fallsicht="zeit"]').click()
    zeit = archive_page.locator("#fall-zeit")
    expect(zeit).to_be_visible()
    expect(zeit.locator(".zeit")).not_to_have_count(0)
    expect(zeit).to_contain_text("2026")
    # People: everyone the items name, the outside ones marked.
    archive_page.locator('#fall-sichten [data-fallsicht="personen"]').click()
    personen = archive_page.locator("#fall-personen")
    expect(personen).to_be_visible()
    expect(personen).to_contain_text(people.EXTERNALS[0][0])
    expect(personen.locator(".tag.extern").first).to_have_text(
        EN["people.external"])


def test_the_filter_narrows_what_the_case_shows(archive_page, archive):
    name = f"{PROJECT} filtered"
    case_id = make_case(archive, name)
    fill_case(archive, case_id, PROJECT, 6)
    open_case(archive_page, archive, name)
    archive_page.fill("#fall-filter", "budget")
    stand = archive_page.locator("#fall-filter-stand")
    expect(stand).not_to_have_text("")
    zeilen = archive_page.locator("#fall-inhalt .eintrag")
    assert 0 < zeilen.count() < 6
    for text in zeilen.all_inner_texts():
        assert "budget" in text.lower(), text


# --------------------------------------------------------------------------
# Closing and deleting
# --------------------------------------------------------------------------
def test_a_closed_case_is_read_only_and_can_be_deleted(archive_page, archive):
    name = f"{PROJECT} finished"
    case_id = make_case(archive, name)
    fill_case(archive, case_id, PROJECT, 1)
    open_case(archive_page, archive, name)
    archive_page.locator("#fall-fuss").get_by_text(EN["cases.close"], exact=True).click()
    dialog = add_dialog(archive_page)
    dialog.get_by_role("button", name=EN["cases.close"], exact=True).click()
    expect(dialog).to_be_hidden()
    kopf = archive_page.locator("#fall-kopf")
    expect(kopf.locator(".tag.zu")).to_have_text(EN["cases.status.zu"])
    # Nothing can be changed any more: no remove, no new folder, no note.
    expect(archive_page.locator("#fall-ordner-neu")).to_be_hidden()
    expect(archive_page.locator(
        f'#fall-inhalt button[title="{EN["cases.item.remove"]}"]')).to_have_count(0)
    expect(archive_page.locator("#fall-fuss").get_by_text(EN["cases.reopen"])).to_be_visible()
    # And it can be dropped – the question is asked first.
    archive_page.on("dialog", lambda d: d.accept())
    archive_page.locator("#fall-fuss").get_by_text(EN["cases.delete"], exact=True).click()
    expect(archive_page.locator("#faelle-liste")).not_to_contain_text(name)


def test_a_note_changed_twice_in_explore_keeps_showing_itself_and_its_history(archive_page, archive):
    """Written, changed, changed again from the detail: after every save
    the note stands below the facts, and the window lists every earlier
    wording."""
    search_and_open_first(archive_page, archive, f"{PROJECT} rollout plan").first.click()
    wordings = ["First wording.", "Second wording.", "Third wording."]
    for n, text in enumerate(wordings):
        archive_page.locator("#detail-note-button").click()
        dialog = add_dialog(archive_page)
        expect(dialog.locator("#item-note-text")).to_have_value(wordings[n - 1] if n else "")
        # What it said before: the wordings this test replaced, newest first – from
        # the second change on. (The item may carry older ones of another test.)
        earlier = list(reversed(wordings[:n - 1])) if n else []
        if earlier:
            expect(dialog.locator("#item-note-fold summary")).to_be_visible()
            dialog.locator("#item-note-fold summary").click()
            for at, said in enumerate(earlier):
                expect(dialog.locator("#item-note-earlier blockquote").nth(at)).to_have_text(said)
        dialog.locator("#item-note-text").fill(text)
        dialog.get_by_role("button", name=EN["note.save"], exact=True).click()
        expect(dialog).to_be_hidden()
        expect(archive_page.locator("#detail-note .note-text")).to_have_text(text)
    # Opened once more: the third wording in the field, the two before it below.
    archive_page.locator("#detail-note-button").click()
    dialog = add_dialog(archive_page)
    expect(dialog.locator("#item-note-text")).to_have_value(wordings[2])
    dialog.locator("#item-note-fold summary").click()
    expect(dialog.locator("#item-note-earlier blockquote").nth(0)).to_have_text(wordings[1])
    expect(dialog.locator("#item-note-earlier blockquote").nth(1)).to_have_text(wordings[0])
    dialog.get_by_text(EN["note.remove"], exact=True).click()
    expect(archive_page.locator("#detail-note")).to_be_empty()
