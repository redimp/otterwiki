#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
from timeit import default_timer as timer
from urllib.parse import unquote

from flask import (
    abort,
    redirect,
    render_template,
    request,
)

import textwrap
from typing import List, Tuple, Iterable

from otterwiki.auth import has_permission, current_user

from otterwiki.helper import (
    url_for,
    get_breadcrumbs,
    get_filename,
    get_ftoc,
    get_pagename,
    get_pagename_for_title,
    get_pagepath_for_url,
    upsert_pagecrumbs,
)
from otterwiki.server import app, storage
from otterwiki.sidebar import SidebarMenu, SidebarPageIndex
from otterwiki.util import (
    get_page_directoryname,
    join_path,
    natural_path_key,
    natural_sort_key,
    split_path,
)


from dataclasses import dataclass


@dataclass
class PageIndexEntry:
    depth: int
    title: str
    url: str
    toc: List[Tuple[int, str, str]] | None = None
    has_children: bool = False


class PageIndex:
    toc: dict[str, List[PageIndexEntry]] = {}

    def __init__(
        self, path: str | None = None, display_page_path: bool = False
    ):
        '''
        This will generate an index of pages/toc of pages from a given path.
        '''
        self.toc = {}
        page_indices = []

        if path is not None:
            self.path = (
                path if app.config["RETAIN_PAGE_NAME_CASE"] else path.lower()
            )
            self.path = self.path.rstrip("/")
            self.breadcrumbs = get_breadcrumbs(
                get_pagename(
                    path,
                    full=True,
                )
            )
            self.index_depth = len(split_path(self.path))
        else:
            self.path, self.breadcrumbs = None, None
            self.index_depth = 0
        self.pagename = (
            get_pagename_for_title(filepath=self.path, full=False)
            if self.path
            else None
        )

        t_start = timer()
        # get all files in the storage
        files, _ = storage.list(p=self.path)
        app.logger.debug(
            f"PageIndex({self.path}) storage.list() files took {timer() - t_start:.3f} seconds."
        )
        # restart timer
        t_start = timer()
        # filter .md files, skip files named ".md" which have no pagename
        md_files = [
            f
            for f in files
            if f.endswith(".md") and os.path.basename(f) != ".md"
        ]
        if app.config["PAGE_INDEX_NATURAL_SORT"]:
            md_files.sort(key=natural_path_key)
        for fn in md_files:
            f = os.path.join(self.path or "", fn)
            page_depth = len(split_path(f)) - 1
            firstletter = get_pagename_for_title(fn, full=True)[0].upper()
            if firstletter not in self.toc.keys():
                self.toc[firstletter] = []
            # add the subdirectories the page is in to the page index
            subdirectories = split_path(fn)[:-1]
            for subdir_depth in range(len(subdirectories)):
                subdir_path = join_path(subdirectories[0 : subdir_depth + 1])
                subdir_path_full = join_path([self.path or "", subdir_path])
                if storage.exists(
                    get_filename(
                        subdir_path_full,
                    )
                ):
                    # if page exists don't add the directory
                    continue
                if subdir_path_full not in page_indices:
                    self.toc[firstletter].append(
                        PageIndexEntry(
                            depth=subdir_depth,
                            title=get_pagename_for_title(
                                subdir_path, full=False
                            ),
                            url=url_for(
                                "view",
                                path=get_pagename(subdir_path_full, full=True),
                            ),
                            toc=[],
                            has_children=True,
                        )
                    )
                    page_indices.append(subdir_path_full)
            pagetoc = []
            # default pagename is the pagename derived from the filename
            pagename = get_pagename(
                f,
                full=False,
            )
            first_header = None
            ftoc = get_ftoc(f)

            # add headers to page toc
            # (4, '2 L <strong>bold</strong>', 1, '2 L bold', '2-l-bold')
            for i, header in enumerate(ftoc):
                if i == 0 and len(pagetoc) == 0:
                    # overwrite pagename with the first header found on the page as hint for upper/lower casing
                    first_header = header[3]
                    pagename = get_pagename(
                        f,
                        full=False,
                        header=header[3],
                    )
                else:
                    pagetoc.append(
                        (
                            header[2],  # depth
                            header[3],  # title without formatting
                            url_for(
                                "view",
                                path=get_pagepath_for_url(
                                    f,
                                    header=pagename,
                                ),
                                _anchor=header[4],
                            ),
                        )
                    )

            displayname = get_pagename_for_title(
                f,
                full=display_page_path,
                header=first_header,
            )
            if self.path is not None and display_page_path:
                if displayname.lower().startswith(self.path.lower()):
                    displayname = displayname[len(self.path) + 1 :]

            has_children = False
            for other in md_files:
                if other.startswith(f[:-3] + "/"):
                    has_children = True
                    break
            self.toc[firstletter].append(
                PageIndexEntry(
                    depth=page_depth - self.index_depth,
                    title=displayname,
                    url=url_for(
                        "view",
                        path=get_pagepath_for_url(f, header=pagename),
                    ),
                    toc=pagetoc,
                    has_children=has_children,
                )
            )

        if app.config["PAGE_INDEX_SORT_BY_PAGE_NAME"] and self.path is None:
            self._sort_by_page_name(md_files)

        app.logger.debug(
            f"PageIndex({self.path}) parsing files took {timer() - t_start:.3f} seconds."
        )

    def _sort_by_page_name(self, md_files: List[str]):
        """List pages by their own name, not by the folder they sit in.

        A page that shares its name with one in another folder keeps the
        folder in the label, so "Tools/git" reads "git (Tools)". The sidebar
        is built separately and keeps its own order.
        """
        pages = [
            entry
            for entries in self.toc.values()
            for entry in entries
            if not entry.has_children
        ]
        remaining = list(md_files)
        folders = []
        for entry in pages:
            folder = ""
            for fn in remaining:
                if (
                    get_pagename_for_title(fn, full=False).casefold()
                    == entry.title.casefold()
                ):
                    folder = os.path.dirname(fn)
                    remaining.remove(fn)
                    break
            folders.append(folder)
        shared = {
            entry.title.casefold()
            for entry, folder in zip(pages, folders)
            if folder
            and any(
                other.title.casefold() == entry.title.casefold()
                and other is not entry
                for other in pages
            )
        }
        labelled = []
        for entry, folder in zip(pages, folders):
            title = entry.title
            if folder and entry.title.casefold() in shared:
                title = f"{entry.title} ({folder})"
            labelled.append((title, entry))
        sort_key = (
            natural_sort_key
            if app.config["PAGE_INDEX_NATURAL_SORT"]
            else str.casefold
        )
        labelled.sort(key=lambda item: sort_key(item[0]))
        self.toc = {}
        for title, entry in labelled:
            entry.title = title
            entry.depth = 0
            letter = title[0].upper()
            self.toc.setdefault(letter, []).append(entry)

    def meta_description(self) -> str:
        """
        Generate a description used as <meta og:description> containing the Pages
        listed in the index.
        """
        pages = [p[0] for p in self.pages()]

        if len(self.toc) == 1:
            description = f"{len(pages)} entry: "
        else:
            description = f"{len(pages)} entries: "

        description += ", ".join([x.strip("/") for x in pages])

        description = textwrap.shorten(
            description,
            width=254,
            placeholder="…",
        )

        return description

    def render(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        menutree = SidebarPageIndex(self.path)

        # build the title and description used in the meta og tags ...
        if self.path is None or self.path.rstrip("/") == "":
            title = "Page Index"
        else:
            title = f"Page Index - {self.pagename}"

        upsert_pagecrumbs(get_pagename(self.path or "/", full=True))
        return render_template(
            "pageindex.html",
            title=title,
            pages=self.toc,
            pagepath=self.path or "/",
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            breadcrumbs=self.breadcrumbs,
            description=self.meta_description(),
        )

    def pages(self) -> Iterable[Tuple[str, str, str]]:
        for letter in self.toc:
            for entry in self.toc[letter]:
                yield entry.title, unquote(entry.url)[1:], entry.url
