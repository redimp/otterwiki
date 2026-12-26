#!/usr/bin/env python3

"""
When a page is renamed this module rewrites all links
in the wiki that point to the old page so that they point
to the new page name instead.
"""

import re

from otterwiki.server import app, storage
from otterwiki.util import (
    clean_slashes,
    sanitize_dotted_pagepath,
    sanitize_pagename,
)
from urllib.parse import quote, unquote

"""Rewrite WikiLinks and images pointing to a renamed page."""

# Matches a single WikiLink and captures its inner content.
# WikiLink inner content never contains a closing bracket.
WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")

# The possessive quantifiers (++, *+, ?+) keep the matching linear.

# A url without whitespace, parentheses have to be balanced.
# Example: /Notes%20(2024)
_URL = r"(?:[^()\s]|\([^()\s]*\))++"

# The optional title after the url: "title", 'title' or (title)
_TITLE = (
    r"(?:\s++(?:"
    r'"(?:\\.|[^"\\\n])*+"'
    r"|'(?:\\.|[^'\\\n])*+'"
    r"|\((?:\\.|[^()\\\n])*+\)"
    r"))?+\s*+"
)

# Captures the url and the title of a link to a page or an attachment.
# Anything else is captured up to the first closing parenthesis.
_TARGET = rf"\((/{_URL}(?=[\s)])|/[^)]++)({_TITLE})\)"

# Matches nested images inside links
IMAGE_LINK_WRAPPER_RE = re.compile(
    rf"\[(!\[[^\]]*\]\((?:{_URL}{_TITLE}|[^)]++)\))\]{_TARGET}"
)

# Matches a Markdown image link
IMAGE_LINK_RE = re.compile(rf"!\[([^\]]*)\]{_TARGET}")

# Matches Markdown links
# Example: [text](/Parent/ChildPage "title")
MARKDOWN_LINK_RE = re.compile(rf"\[([^\]]+)\]{_TARGET}")


def _strip_md(pagepath):
    """Strip a trailing ``.md`` extension to get the page/attachment path.

    Only a literal ``.md`` suffix is removed; dots elsewhere in the page
    name (e.g. ``Report.Final``) are preserved.
    """
    if pagepath.endswith(".md"):
        return pagepath[:-3]
    return pagepath


def _is_linktitle_style():
    """True if the link is the *left* side of ``[[left|right]]``."""
    style = (
        app.config.get("WIKILINK_STYLE", "").upper().replace("_", "").strip()
    )
    return style in ("LINKTITLE", "PAGENAMETITLE")


def _split_link_title(inner, linktitle_style):
    """Split a WikiLink's inner content into (link_part, title_part).

    ``title_part`` is None when the link carries no explicit title, in
    which case the link doubles as the displayed text.
    """
    if "|" in inner:
        left, right = inner.split("|", 1)
        if linktitle_style:
            return left, right
        return right, left
    # no pipe: the whole content is both link and displayed text
    return inner, None


def _get_target(page, old_key):
    """Return the filename of the page that opens for a link to ``page``.

    The renamed file has been moved already, so a link to a file with dots
    in its name is compared first.
    """
    from otterwiki.helper import get_filename, get_filename_for_link

    dotted = sanitize_dotted_pagepath(page)
    if dotted is not None and get_filename(dotted) == old_key:
        return old_key
    return get_filename_for_link(page)


def _rewrite_inner(inner, old_key, new_pagepath, linktitle_style):
    """Return the rewritten inner content, or None if it doesn't match."""
    link_part, title_part = _split_link_title(inner, linktitle_style)

    # preserve a leading slash (absolute links) and any #anchor
    leading_slash = link_part.startswith("/")
    page, hsep, anchor = link_part.strip().lstrip("/").partition("#")
    page = unquote(page.strip())
    if not page:
        # pure anchor link like [[#section]] - nothing to do
        return None

    # resolve the link target to its on-disk filename and compare.
    old_dir = old_key[:-3] + "/"
    target = _get_target(page, old_key)
    if target == old_key:
        new_page = new_pagepath
    elif target.startswith(old_dir):
        # a subpage moved along with its parent
        subpage = clean_slashes(page).split("/")[old_dir.count("/") :]
        new_page = "/".join([new_pagepath.rstrip("/")] + subpage)
    else:
        return None

    new_link = ("/" if leading_slash else "") + new_page
    if hsep:
        new_link += "#" + anchor

    if title_part is None:
        return new_link
    if linktitle_style:
        return new_link + "|" + title_part
    return title_part + "|" + new_link


def _rewrite_attachment(match, old_pagepath, new_pagepath):
    """Rewrite Markdown image links pointing to attachments on a renamed page."""

    alt, url, title = match.groups()

    new_url = _rewrite_url(
        url,
        old_pagepath,
        new_pagepath,
    )

    return f"![{alt}]({new_url}{title})"


def _rewrite_markdown_link(match, new_pagepath, old_pagepath):
    """Rewrite Markdown links pointing to a renamed page."""

    text, url, title = match.groups()

    new_url = _rewrite_url(
        url,
        old_pagepath,
        new_pagepath,
    )

    return f"[{text}]({new_url}{title})"


def _rewrite_url(url, old_pagepath, new_pagepath):
    """Rewrite a Markdown URL pointing to a renamed page or one of its
    attachments.

    Returns the rewritten URL, or the original URL if no rewrite is needed.
    """

    from otterwiki.helper import get_filename

    retain_case = app.config.get("RETAIN_PAGE_NAME_CASE", False)

    # Split query string.
    path, qsep, query = url.partition("?")

    # Split anchor.
    path, hsep, anchor = path.partition("#")

    #
    # First: attachment URLs
    #
    old_page = _strip_md(old_pagepath).strip("/")
    new_page_dir = quote(_strip_md(new_pagepath).strip("/"), safe="/")

    # Compare the decoded path. The same page name can be encoded in different
    # ways: url_for() and browsers keep characters like & and ' as they are.
    segments = path.split("/")
    depth = old_page.count("/") + 2
    page_dir = unquote("/".join(segments[1:depth]))

    if not retain_case:
        old_page = old_page.lower()
        page_dir = page_dir.lower()

    # a directory with the exact name belongs to another page
    if len(segments) > depth and (
        page_dir == old_page
        or (
            sanitize_pagename(page_dir) == old_page
            # exists() is False for paths outside of the repository
            and not (storage.exists(page_dir) and storage.isdir(page_dir))
        )
    ):
        new_path = "/" + "/".join([new_page_dir] + segments[depth:])

    else:
        #
        # Page URL
        #
        leading_slash = path.startswith("/")

        page = unquote(path.lstrip("/"))

        if not page:
            return url

        old_key = get_filename(old_pagepath)
        if _get_target(page, old_key) != old_key:
            return url

        encoded = quote(new_pagepath, safe="/")
        new_path = ("/" if leading_slash else "") + encoded

    # Restore anchor.
    if hsep:
        new_path += "#" + anchor

    # Restore query string.
    if qsep:
        new_path += "?" + query

    return new_path


def _rewrite_content(
    content, old_key, new_pagepath, linktitle_style, old_pagepath
):
    def repl(match):
        new_inner = _rewrite_inner(
            match.group(1), old_key, new_pagepath, linktitle_style
        )
        if new_inner is None:
            return match.group(0)
        return "[[" + new_inner + "]]"

    def wrapper_repl(match):
        image, url, title = match.groups()
        new_url = _rewrite_url(url, old_pagepath, new_pagepath)
        return f"[{image}]({new_url}{title})"

    def attachment_repl(match):
        return _rewrite_attachment(match, old_pagepath, new_pagepath)

    def markdown_link_repl(match):
        return _rewrite_markdown_link(
            match,
            new_pagepath,
            old_pagepath,
        )

    # Rewrite WikiLinks
    content = WIKILINK_RE.sub(repl, content)

    # Rewrite nested images inside links
    content = IMAGE_LINK_WRAPPER_RE.sub(wrapper_repl, content)

    # Rewrite image links
    content = IMAGE_LINK_RE.sub(attachment_repl, content)

    # Rewrite Markdown links
    content = MARKDOWN_LINK_RE.sub(markdown_link_repl, content)

    return content


def rename_backlinks(old_pagepath, new_pagepath):
    from otterwiki.helper import get_filename

    old_key = get_filename(old_pagepath)
    linktitle_style = _is_linktitle_style()

    all_files, _ = storage.list()
    md_files = [f for f in all_files if f.endswith(".md")]

    updated = {}
    for md_file in md_files:
        try:
            content = storage.load(md_file, mode="r")
            new_content = _rewrite_content(
                content, old_key, new_pagepath, linktitle_style, old_pagepath
            )
            if new_content == content:
                continue
            # storage.update() writes the updated content to file.
            storage.update(
                filename=md_file,
                content=new_content,
            )
            updated[md_file] = new_content
        except Exception as e:
            app.logger.warning(
                "Skipping page '%s': %s",
                md_file,
                e,
            )
            continue

    if updated:
        app.logger.info(
            "rename_backlinks: rewrote backlinks in %d page(s) "
            "after renaming '%s' to '%s'",
            len(updated),
            old_pagepath,
            new_pagepath,
        )

    return updated
