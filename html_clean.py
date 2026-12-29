#!/usr/bin/env python3
"""
html_clean.py – foreign HTML without the parts that could execute.

OneNote pages, Planner comments, To Do notes and Teams messages arrive as HTML
somebody else wrote, and the exports put it into files that must open
harmlessly – in the app, which sandboxes them, and by a double click, where
nothing does.

This walks the markup the way a browser's tokenizer does (WHATWG HTML, 13.2.5)
instead of searching it for known-bad spellings: `</script >`, `<svg/onload=…>`
and `ONERROR=` are the same thing to a browser. What cannot be read as a tag to
its end is escaped, so it shows as text and cannot swallow what follows.

Harmless markup comes back byte for byte: a file whose content changes is kept
as an earlier version (versions.py), and a cleaner that merely re-spelled its
input would give every page in the archive one.
"""

import html as html_lib
import re

# HTML's white space – not \s, which knows more: to a browser a vertical tab
# or a no-break space is part of a name.
_WS = " \\t\\n\\r\\f"
# One attribute with what separates it from the one before. Possessive
# throughout: foreign text must not make the pattern go back.
_ATTR = re.compile(
    rf"[{_WS}/]*+(?P<name>[^{_WS}/>][^{_WS}/>=]*+)"
    rf"(?:[{_WS}]*+=[{_WS}]*+(?P<value>\"[^\"]*+\"|'[^']*+'|(?![\"'])[^{_WS}>]*+))?+")
_NAME = re.compile(rf"</?([a-zA-Z][^{_WS}/>]*+)")
_VALUE = re.compile(rf"[{_WS}]*+=")
_TAG_END = re.compile(rf"[{_WS}/]*+>")

# Gone with everything inside.
_DROP = {"script"}
# The tag goes, the content stays and is cleaned like the rest: elements whose
# content a browser reads as plain text (or not, depending on its settings),
# <base>, which would bend every relative link, and SVG's animations, which can
# set an attribute after the fact.
_UNWRAP = {"noscript", "noembed", "noframes", "xmp", "plaintext", "base",
           "animate", "animatemotion", "animatetransform", "set"}
# The content is text to a browser – inside an <svg> it is markup.
_TEXT = {"title", "textarea"}
# Where a data: address is a document of its own, not a picture.
_EMBEDS = {"iframe", "frame", "object", "embed", "use"}
# Attributes that are read, never followed.
_PROSE = {"title", "alt"}


def _bad_attr(tag, name, value):
    if name.startswith("on") or name == "srcdoc":
        return True
    if name in _PROSE:
        return False
    # A browser ignores tabs, line breaks and leading control characters here.
    url = re.sub(r"[\x00-\x20]+", "", html_lib.unescape(value)).lower()
    return (url.startswith(("javascript:", "vbscript:"))
            or (tag in _EMBEDS and url.startswith("data:")))


def _apart(text):
    """What follows a removed attribute, kept from growing onto the one
    before it: `o onclick=""nerror=…` must not become `onerror=…`."""
    return text if text[0] in " \t\n\r\f>" else " " + text


def _read_tag(html, pos):
    """(name, tag without its dangerous attributes, end) – None when the tag
    never ends."""
    m = _NAME.match(html, pos)
    name, out, pos = m.group(1).lower(), [m.group(0)], m.end()
    refresh = gap = False
    while not (end := _TAG_END.match(html, pos)):
        a = _ATTR.match(html, pos)
        if not a or (a.group("value") is None and _VALUE.match(html, a.end())):
            return None                 # the end, or a quote that never closes
        pos = a.end()
        attr, raw = a.group("name").lower(), a.group("value") or ""
        value = raw[1:-1] if raw[:1] in ('"', "'") else raw
        if name == "meta" and attr == "http-equiv":
            refresh = html_lib.unescape(value).strip().lower() == "refresh" or refresh
        # A name that starts with "=" would become the value of the one before.
        if attr.startswith("=") or _bad_attr(name, attr, value):
            gap = True
            continue
        text = a.group(0)
        if raw and ("<" in raw or ">" in raw):
            # Legal, but the exports look for the end of a tag with "[^>]*".
            text = (text[:len(text) - len(raw)]
                    + raw.replace("<", "&lt;").replace(">", "&gt;"))
        out.append(_apart(text) if gap else text)
        gap = False
    out.append(_apart(end.group(0)) if gap else end.group(0))
    return ("" if refresh else name), "".join(out), end.end()


def _closing(html, name, pos):
    """(start, end) of the end tag that closes a text-only element."""
    # ASCII: to re.I alone a dotless i is an i as well, to a browser it is not.
    m = re.compile(rf"</{name}(?=[{_WS}/>])", re.I | re.A).search(html, pos)
    tag = m and _read_tag(html, m.start())
    return (m.start(), tag[2]) if tag else None


def clean(html, drop_style=False):
    """`html` without scripts, event handlers and script addresses.
    `drop_style` takes the style sheets out as well – for a fragment that
    lands in a page with a style of its own."""
    html = html or ""
    drop = _DROP | {"style"} if drop_style else _DROP
    endless = set()     # looked for once: foreign text may open a thousand
    out, pos = [], 0
    while (lt := html.find("<", pos)) >= 0:
        out.append(html[pos:lt])
        pos = lt
        if html.startswith("<!--", pos):
            end = html.find("-->", pos + 4)
            if end < 0:
                break
            inner = html[pos + 4:end]
            # A comment a browser would end earlier than this is left out.
            if not inner.startswith((">", "->")) and "--!>" not in inner:
                out.append(html[pos:end + 3])
            pos = end + 3
        elif html.startswith("<![CDATA[", pos):
            pos += 9                    # text in an <svg>, a comment elsewhere
        elif _NAME.match(html, pos):
            tag = _read_tag(html, pos)
            if not tag:
                break
            name, text, pos = tag
            closing = html[lt + 1] == "/"
            if not name or name in _UNWRAP or (closing and name in drop):
                continue
            if closing or name not in drop | _TEXT | {"style", "iframe"}:
                out.append(text)
                continue
            # From here on the element's content is not markup to a browser.
            close = None if name in endless else _closing(html, name, pos)
            if not close:
                endless.add(name)
            if name in drop or name == "style":
                if not close:
                    return "".join(out)     # a browser shows nothing after it either
                if name not in drop and "<" not in html[pos:close[0]]:
                    out.append(text + html[pos:close[1]])
                pos = close[1]
            elif close:
                inner = "" if name == "iframe" else html[pos:close[0]]
                out.append(text + inner.replace("<", "&lt;") + f"</{name}>"
                           if "<" in inner or name == "iframe"
                           else text + html[pos:close[1]])
                pos = close[1]
            # without its end the tag goes: it would swallow the page around it
        elif html[pos + 1:pos + 2] in ("!", "?", "/"):
            end = html.find(">", pos)       # a doctype, or what counts as a comment
            if end < 0:
                break
            out.append(html[pos:end + 1])
            pos = end + 1
        else:
            # "a < b" – but not right before a tag: were that one taken out,
            # the bracket would open whatever comes after it.
            out.append("&lt;" if html.startswith("<", pos + 1) else "<")
            pos += 1
    # The rest holds no tag, or one that never ends – shown, not opened.
    rest = html[pos:]
    out.append(rest.replace("<", "&lt;") if rest.startswith("<") else rest)
    return "".join(out)
