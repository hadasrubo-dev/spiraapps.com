#!/usr/bin/env python3
"""Builds every app's own privacy and terms pages from one set of sources.

  python3 _src/build.py           # write the pages
  python3 _src/build.py --check   # fail if a page on disk differs from what the sources give

Sources (this folder; Jekyll/GitHub Pages does not publish "_" folders):
  common.json            wording shared by every app, per language (notes, headings,
                         "changes", contact, the terms intro, the hosting sentences)
  apps.json              per-app values: names, paths, dates, which shared variant, the
                         app's own terms clause, its server/database values
  privacy/<app>.<lang>.html   the app's own privacy text: page comments, "@@BODY@@", then
                         the sections between the language note and "Changes".
                         {{hosting:<key>}} inserts common.json hosting.<key> filled with
                         the app's values.
  terms.<lang>.html      the terms text with {{intro}}, {{children_extra}}, {{app_clause}},
                         {{privacy_sentence}}, {{email}} (the app's own address).

Each page links only to its own app's pages (no list of the other apps, no shared
terms page). The old shared /terms/ pages are NOT written here; the apps still link
them until their builds point at /<app>/terms/.
"""
import json
import os
import re
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(SRC)


def load(name):
    with open(os.path.join(SRC, name), encoding="utf-8") as f:
        return json.load(f)


def page(lang, title, preamble, h1, nav, updated_line, note, body):
    html = '<html lang="en">' if lang == "en" else '<html lang="he" dir="rtl">'
    return (f'<!doctype html>\n{html}\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{title}</title>\n<link rel="stylesheet" href="/style.css">\n</head>\n<body>\n'
            f'{preamble}<h1>{h1}</h1>\n<p class="muted">{nav}</p>\n<p>{updated_line}</p>\n'
            f'<p class="muted">{note}</p>\n{body}</body>\n</html>\n')


def nav(app, lang, c, own_link, other_path):
    items = []
    if app.get("home"):
        label, href = app["home"][lang]
        items.append((label, href))
    items += [tuple(x) for x in app["extras"][lang]]
    items.append(own_link)
    items.append((c[lang]["lang_label"], other_path))
    return " · ".join(f'<a href="{h}">{t}</a>' for t, h in items)


def fill_hosting(text, app, lang, c):
    def sub(m):
        tmpl = c[lang]["hosting"][m.group(1)]
        return tmpl.format(**app.get("server", {}).get(lang, {}))
    return re.sub(r"\{\{hosting:([a-z_]+)\}\}", sub, text)


def split(path):
    with open(path, encoding="utf-8") as f:
        pre, body = f.read().split("@@BODY@@\n", 1)
    return pre, body


def build():
    c, apps = load("common.json"), load("apps.json")
    out = {}
    for slug, app in apps.items():
        langs = ("en", "he")
        for lang in langs:
            other = "he" if lang == "en" else "en"
            L, pv, tm = c[lang], app["privacy"], app["terms"]
            name = app["name"][lang]

            pre, body = split(os.path.join(SRC, "privacy", f"{slug}.{lang}.html"))
            pre += (f"<!-- Built by _src/build.py from _src/privacy/{slug}.{lang}.html, _src/common.json "
                    f"and _src/apps.json; edit those, not this page. -->\n")
            body = fill_hosting(body, app, lang, c)
            if "{{" in body:
                raise SystemExit(f"unfilled placeholder in privacy/{slug}.{lang}.html")
            tail = (f'<h2>{L["changes_h"]}</h2>\n<p>{L["changes"][pv["changes"]]}</p>\n\n'
                    f'<h2>{L["contact_h"]}</h2>\n<p>{L["contact"][pv["contact"]]}: '
                    f'<a href="mailto:{app["email"]}">{app["email"]}</a></p>\n')
            out[pv["path"][lang]] = page(
                lang, pv["title"][lang], pre, pv["h1"][lang],
                nav(app, lang, c, (L["terms_label"], tm["path"][lang]), pv["path"][other]),
                f'{L["updated_label"]}: {pv["updated"][lang]}', L["lang_note"][pv["lang_note"]],
                body + tail)

            pre, body = split(os.path.join(SRC, f"terms.{lang}.html"))
            pre = pre.replace("{{pending_app}}", tm.get("pending_comment", ""))
            body = (body.replace("{{intro}}", L["terms_intro"].format(name=name))
                        .replace("{{children_extra}}", L["children_extra"] if tm["children_extra"] else "")
                        .replace("{{app_clause}}", tm["clause"][lang])
                        .replace("{{email}}", app["email"])
                        .replace("{{privacy_sentence}}",
                                 L["privacy_sentence"].format(name=name, privacy=pv["path"][lang])))
            if "{{" in body:
                raise SystemExit(f"unfilled placeholder in terms.{lang}.html for {slug}")
            title = L["terms_title"].format(name=name.strip("״"))
            out[tm["path"][lang]] = page(
                lang, title, pre, title,
                nav(app, lang, c, (L["privacy_label"], pv["path"][lang]), tm["path"][other]),
                f'{L["updated_label"]}: {L["terms_updated"]}', L["lang_note"]["generic"], body)
    return out


def main():
    pages = build()
    check = "--check" in sys.argv
    stale = []
    for url, html in sorted(pages.items()):
        path = os.path.join(SITE, url.strip("/"), "index.html")
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old == html:
            continue
        if check:
            stale.append(url)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(("updated " if old is not None else "created ") + url)
    if check and stale:
        sys.exit("out of date (run _src/build.py): " + ", ".join(stale))


if __name__ == "__main__":
    main()
