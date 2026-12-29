"""html_clean.py – what could execute goes, everything else stays as it was."""

import random
import time

import pytest

import html_clean
import onenote_export
import planner_export
import sharepoint_export
import teams_export
import todo_export

HARMLESS = [
    "",
    "plain & simple, a < b, 1<2 &nbsp;&amp",
    '<p class="x">Hi <b>there</b><br/>you</p>',
    "<P STYLE='color:red' Data-X=1 hidden>x</P >",
    '<a href="https://example.com/?a=1&amp;b=2" title="javascript: explained">x</a>',
    '<img src="data:image/png;base64,AAAA" alt="on = off">',
    '<img\n  width="1"\theight=2 src=a.png>',
    "<!doctype html><html><head><title>T</title><style>p > b {color:red}</style></head><body>x</body></html>",
    "<!--[if gte mso 9]><xml><o:x/></xml><![endif]--><p>x</p>",
    "<![if !vml]><p>x</p><![endif]>",
    '<attachment id="1"></attachment><at id="0">Jane</at><emoji alt="😀"></emoji>',
    '<iframe src="https://example.com/v"></iframe>',
    "<p>onclick = x and javascript:x in the text</p>",
]

HOSTILE = [
    "<script>EVIL</script>",
    "<script>EVIL</script >",
    "<script>EVIL</script\n x>",
    "<SCRIPT src=x>EVIL</ScRiPt>",
    "<script/x>EVIL</script>",
    "<script>EVIL",
    "<script><!--<script></script>EVIL</script>",
    '<img src=x onerror="EVIL">',
    "<img src=x ONERROR='EVIL'>",
    "<img src=x onerror=EVIL>",
    '<img src="x"onerror="EVIL">',
    "<img src=x onerror\n=\nEVIL>",
    '<svg/onload="EVIL">',
    '<a href="javascript:EVIL">x</a>',
    "<a href=' &#106;ava\tscript&colon;EVIL'>x</a>",
    '<a href="JaVa&NewLine;Script:EVIL">x</a>',
    '<svg><a xlink:href="javascript:EVIL">x</a></svg>',
    '<svg><a><animate attributeName=href values="javascript:EVIL"/></a></svg>',
    '<form action="javascript:EVIL"><button formaction="javascript:EVIL">x</button></form>',
    '<iframe srcdoc="EVIL"></iframe>',
    '<iframe src="data:text/html,EVIL"></iframe>',
    '<object data="data:text/html,EVIL"></object>',
    '<meta http-equiv="refresh" content="0;url=https://EVIL">',
    '<base href="https://EVIL/">',
]


@pytest.mark.parametrize("html", HARMLESS)
def test_harmless_markup_comes_back_byte_for_byte(html):
    # A changed byte is a changed file, and that is an earlier version kept.
    assert html_clean.clean(html) == html


@pytest.mark.parametrize("html", HOSTILE)
def test_what_could_execute_is_gone(html):
    out = html_clean.clean(f"<p>before</p>{html}")
    assert out.startswith("<p>before</p>")
    # The doubly opened script leaves its rest as text, not as a script.
    assert "EVIL" not in out or "<script" not in out and "=" not in out


@pytest.mark.parametrize("html", HOSTILE)
def test_cleaning_twice_changes_nothing(html):
    once = html_clean.clean(html)
    assert html_clean.clean(once) == once


@pytest.mark.parametrize("gone", ["<![CDATA[", "<script></script>", "<base>", "<!-->-->", "<title>"])
def test_a_bracket_does_not_open_what_follows_a_removed_tag(gone):
    assert (html_clean.clean(f"<{gone}img src=x onerror=EVIL>")
            == "&lt;img src=x onerror=EVIL>")


@pytest.mark.parametrize("html, cleaned", [
    ('<img o onclick=""nerror=EVIL>', "<img o nerror=EVIL>"),
    ('<img o onclick=""/nerror=EVIL>', "<img o /nerror=EVIL>"),
    ('<img onclick=""o onclick="" onclick=""nerror=EVIL>', "<img o nerror=EVIL>"),
    ('<a href onclick="" =javascript:EVIL>x</a>', "<a href>x</a>"),
    ('<a href onclick=""=javascript:EVIL>x</a>', "<a href>x</a>"),
])
def test_removing_an_attribute_does_not_join_its_neighbours(html, cleaned):
    assert html_clean.clean(html) == cleaned


def test_cleaning_twice_changes_nothing_whatever_comes_in():
    parts = ["<", "<", ">", "/", "=", '"', "'", " ", "x", "o", "nerror=E", "onclick=", "onclick=''", 'onclick=""',
             "img ", "<img ", "<a href", "javascript:E", "script", "<script>", "</script>", "<base>", "<title>",
             "</title>", "<style>", "</style>", "<!--", "-->", "--!>", "!", "<![CDATA[", "]]>", "<iframe>",
             "</iframe>", "<svg>", "</"]
    rnd = random.Random(7)
    for _ in range(20_000):
        html = "".join(rnd.choice(parts) for _ in range(rnd.randint(1, 12)))
        once = html_clean.clean(html)
        assert html_clean.clean(once) == once, html


def test_none_is_empty():
    assert html_clean.clean(None) == ""


def test_the_rest_of_the_tag_stays():
    assert (html_clean.clean('<img src="a.png" onclick="x" alt="A">')
            == '<img src="a.png" alt="A">')


@pytest.mark.parametrize("html", ['<a title="', "<img src=x onerror=x ", "<!-- open", "<p", "</p"])
def test_what_never_ends_cannot_swallow_the_page_around_it(html):
    assert html_clean.clean("x" + html) == "x&lt;" + html[1:]


def test_markup_hidden_from_one_reading_stays_hidden_from_the_other():
    # An <svg> reads the content of these as markup, HTML reads text.
    for tag in ("title", "textarea"):
        out = html_clean.clean(f"<svg><{tag}><img src=x onerror=x></{tag}></svg>")
        assert "<img" not in out
    assert "<img" not in html_clean.clean("<svg><style><img src=x onerror=x></style></svg>")
    assert "onerror" not in html_clean.clean(
        '<svg><![CDATA[ > <a title="]]><img src=x onerror=x>">')\
        .replace("&lt;img src=x onerror=x&gt;", "")


@pytest.mark.parametrize("html", [
    "<title></t\u0131tle><!--</title><img src=x onerror=EVIL>-->",
    "<title></t\u0130tle><!--</title><img src=x onerror=EVIL>-->",
    "<style></\u017ftyle><!--</style><img src=x onerror=EVIL>-->",
    "<iframe></\u0131frame><!--</iframe><img src=x onerror=EVIL>-->",
])
def test_an_end_tag_is_spelled_in_ascii(html):
    # To a browser the first one is text; read as the end, it would hide
    # the real one in a comment.
    assert "EVIL" not in html_clean.clean(html)


def test_a_tag_ends_at_its_first_bracket():
    # onenote_export puts the page's header behind "<body[^>]*>".
    out = onenote_export.seite_html(
        '<html><head></head><body title="><img src=x onerror=x>">x</body></html>', "<b>K</b>")
    assert '<body title="&gt;&lt;img src=x onerror=x&gt;"><b>K</b>x' in out


def test_style_goes_only_on_request():
    html = "<style>p{}</style><p>x</p>"
    assert html_clean.clean(html) == html
    assert html_clean.clean(html, drop_style=True) == "<p>x</p>"


@pytest.mark.parametrize("part", ["<", "<a ", "<!--", "<title>", "<iframe>", "<a x=", '<a "', "</script ",
                                  "<svg><style>", "<a x='", " / "])
def test_long_foreign_text_takes_no_long_time(part):
    start = time.monotonic()
    html_clean.clean(part * 50_000)
    html_clean.clean("<p " + part * 50_000)
    assert time.monotonic() - start < 5


def test_an_embedded_image_is_cleaned_with_the_page(monkeypatch):
    # Embedding puts new values into the markup: cleaning comes after it.
    class Client:
        def get_bytes(self, url, **kw):
            return b"<script>x</script>", "text/html"

    url = "https://graph.microsoft.com/v1.0/chats/1/messages/2/hostedContents/3/$value"
    monkeypatch.setattr(teams_export, "_client", Client())
    monkeypatch.setattr(teams_export, "EMBED_IMAGES", True)
    monkeypatch.setattr(teams_export, "IMGCACHE_DIR", None)
    page = teams_export.render_message({"id": "1", "body": {
        "contentType": "html", "content": f'<iframe src="{url}"></iframe><img src="{url}">'}})
    assert "<iframe></iframe>" in page and '<img src="data:' in page


def test_replacing_an_address_does_not_free_a_handler(monkeypatch):
    # The src the pattern finds ends one attribute and starts in the next:
    # replaced, the opening quote before the handler is gone.
    monkeypatch.setattr(sharepoint_export, "_lade_bild", lambda *a: (b"x", "image/png"))
    part = """<img alt=" src="a='https://h/" onerror=EVIL '>"""
    assert html_clean.clean(part) == part       # harmless: the value of a
    out = sharepoint_export.bilder_einbetten(None, part, "h", {"bilder": 0, "fehl": 0})
    assert "data:image/png" in out and "EVIL" not in out


def test_every_export_cleans():
    evil = "<p>ok</p><script>EVIL</script ><svg/onload=EVIL>"
    body = {"contentType": "html", "content": evil}
    pages = [
        onenote_export.seite_html(evil, ""),
        teams_export.render_message({"id": "1", "body": body}),
        teams_export._body_html(body),
        sharepoint_export.render_page({"title": "t"}, {"horizontalSections": [{"columns": [
            {"webparts": [{"@odata.type": "#microsoft.graph.textWebPart", "innerHtml": evil}]}]}]}),
        todo_export._task_html({"task": {"id": "1", "title": "t", "body": body}}),
    ]

    planner = planner_export._alle
    try:
        planner_export._alle = lambda graph, url: [{"body": body}]
        pages.append(planner_export._legacy_posts(None, "g", "t")[0]["html"])
    finally:
        planner_export._alle = planner
    for page in pages:
        assert "<p>ok</p>" in page and "EVIL" not in page
