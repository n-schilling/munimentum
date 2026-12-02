"""A profile sealed and lifted again in the browser: the access card says
it, everything that would ask Microsoft stays in its place greyed with the
seal as its tooltip – the Microsoft sources and the update button under
Build archive, the completeness check, the sync buttons and the schedule
in the settings – while Added by hand works on; lifting brings everything
back. Runs on the empty app and leaves it unsealed."""

import pytest

from playwright.sync_api import expect

from tests.ui.helpers import open_app, texts

pytestmark = pytest.mark.ui

MICROSOFT_CARDS = ["qk-outlook", "qk-teams", "qk-onedrive", "qk-sharepoint",
                   "qk-planner", "qk-todo", "qk-onenote"]


def test_a_sealed_profile_greys_what_asks_microsoft_until_the_seal_is_lifted(page, server):
    en = texts("en")
    tip = en["wizard.seal.off"]
    page.on("dialog", lambda d: d.accept())          # the confirm before both acts
    try:
        open_app(page, server, tab="einstellungen")
        card = page.locator("#zugang-inhalt")
        with page.expect_response(lambda r: "/api/v1/access/seal" in r.url and r.request.method == "PUT"):
            card.get_by_role("button", name=en["wizard.seal.do"]).click()
        expect(card.locator("#access-seal")).to_be_visible()
        expect(card.get_by_role("button", name=en["wizard.seal.lift"])).to_be_visible()
        expect(card.locator("#tok")).to_have_count(0)

        # Settings: the sync buttons and the schedule, greyed with the reason.
        page.locator('#einst-nav [data-ziel="quellen-karte"]').click()
        page.locator("#q-outlook > summary").click()
        sync = page.locator("#q-outlook").get_by_role("button", name=en["folders.sync"])
        expect(sync).to_be_disabled()
        expect(sync).to_have_attribute("title", tip)
        # Rules and cadences go with it; the export list only shows and works on.
        expect(page.locator("#c-folder_rules")).to_be_disabled()
        expect(page.locator("#c-cadence-outlook-mail")).to_be_disabled()
        shows = page.locator("#q-outlook").get_by_role("button", name=en["plan.open"]).first
        expect(shows).to_be_enabled()
        page.locator('#einst-nav [data-ziel="sched-karte"]').click()
        expect(page.locator("#sched-fields")).to_have_attribute("title", tip)
        expect(page.locator("#s-enabled")).to_be_disabled()

        # Build archive: the Microsoft sources and the update button stay
        # in their place, greyed; what is added by hand works on.
        page.click('nav [data-tab="export"]')
        for source in MICROSOFT_CARDS:
            expect(page.locator(f"#{source}")).to_be_visible()
            expect(page.locator(f"#{source}")).to_have_class("quelle sealed-off")
            expect(page.locator(f"#{source}")).to_have_attribute("title", tip)
        expect(page.locator("#qk-onedrive input")).to_be_disabled()
        expect(page.locator("#qk-onedrive .zahnrad")).to_be_disabled()
        expect(page.locator("#btn-run")).to_be_visible()
        expect(page.locator("#btn-run")).to_be_disabled()
        expect(page.locator("#btn-run")).to_have_attribute("title", tip)
        expect(page.locator("#erststart")).to_be_hidden()
        expect(page.locator("#stand-titel")).to_contain_text(en["stand.sealed"].split("{")[0].strip())
        expect(page.locator("#qk-upload")).not_to_have_class("quelle sealed-off")
        page.locator("#upload-open").click()
        expect(page.locator("#upload-list")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#upload-list")).to_be_hidden()

        # Insights: the completeness check, greyed – rows and button alike.
        page.click('nav [data-tab="analytics"]')
        page.locator('#ana-nav [data-ziel="ana-check-karte"]').click()
        expect(page.locator("#ana-check")).to_be_visible()
        expect(page.locator("#ana-check")).to_be_disabled()
        expect(page.locator("#ana-check")).to_have_attribute("title", tip)
        expect(page.locator("#ana-check-pick")).to_have_attribute("title", tip)
        expect(page.locator("#ana-check-pick").get_by_role("button", name=en["ana.check.pick.all"])).to_be_disabled()

        page.click('nav [data-tab="einstellungen"]')
        page.locator('#einst-nav [data-ziel="zugang-karte"]').click()
        with page.expect_response(lambda r: "/api/v1/access/seal" in r.url and r.request.method == "DELETE"):
            card.get_by_role("button", name=en["wizard.seal.lift"]).click()
        expect(card.get_by_role("button", name=en["wizard.seal.do"])).to_be_visible()
        expect(page.locator("#s-enabled")).to_be_enabled()
        expect(sync).to_be_enabled()
        expect(page.locator("#c-folder_rules")).to_be_enabled()
        expect(sync).not_to_have_attribute("title", tip)
        page.click('nav [data-tab="export"]')
        expect(page.locator("#qk-outlook")).to_have_class("quelle")
        expect(page.locator("#qk-onedrive input")).to_be_enabled()
        expect(page.locator("#erststart")).to_be_visible()
        page.click('nav [data-tab="analytics"]')
        expect(page.locator("#ana-check-pick").get_by_role("button", name=en["ana.check.pick.all"])).to_be_enabled()
    finally:
        if server.get("/api/v1/access/seal")["sealed"]:
            server.send("DELETE", "/api/v1/access/seal", {})
