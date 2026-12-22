#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import re
import json
from collections import OrderedDict
from timeit import default_timer as timer
from otterwiki.plugins import call_hook
from otterwiki.gitstorage import StorageError
from otterwiki.server import storage, app
from otterwiki.renderer import clean_html, parse_custom_allowlist
from otterwiki.util import (
    get_page_directoryname,
    split_path,
    join_path,
    empty,
    natural_sort_key,
    NaturalSortKey,
)
from otterwiki.helper import (
    url_for,
    get_pagename,
    get_pagename_for_title,
    get_pagepath_for_url,
)


class SidebarMenu:
    URI_SIMPLE = re.compile(r"^(((https?)\:\/\/)|(mailto:))\S+")

    def __init__(self):
        self.menu = []
        self.config = []
        if not app.config.get("SIDEBAR_CUSTOM_MENU", None):
            return
        try:
            raw_config = json.loads(
                app.config.get("SIDEBAR_CUSTOM_MENU", "[]")
            )
        except (ValueError, IndexError) as e:
            app.logger.error(
                f"Error decoding SIDEBAR_CUSTOM_MENU={app.config.get('SIDEBAR_CUSTOM_MENU','')}: {e}"
            )
            raw_config = []
        # the icons are rendered as raw html in snippets/menu.html, so they
        # are sanitized with the allowlist used for the markdown renderer
        custom_tags, custom_attributes = parse_custom_allowlist(
            app.config.get("RENDERER_HTML_ALLOWLIST", "")
        )
        # generate both config and menu from raw_config
        for entry in raw_config:
            if (
                not entry.get("title", None)
                and not entry.get("link", None)
                and not entry.get("icon", None)
            ):
                continue
            link, title, icon = (
                entry.get("link", ""),
                entry.get("title", ""),
                entry.get("icon", ""),
            )
            self.config.append({"link": link, "title": title, "icon": icon})

            icon = clean_html(
                icon,
                custom_tags=custom_tags,
                custom_attributes=custom_attributes,
            )

            # handle separator
            if link == "---" and empty(title) and empty(icon):
                self.menu.append({"separator": True})
                continue

            if empty(link):
                if empty(title):
                    continue
                self.menu.append(
                    {
                        "link": url_for("view", path=title),
                        "title": title,
                        "icon": icon,
                    }
                )
            elif self.URI_SIMPLE.match(link):
                if empty(title):
                    title = link
                self.menu.append({"link": link, "title": title, "icon": icon})
            else:
                if empty(title):
                    title = link
                self.menu.append(
                    {
                        "link": url_for("view", path=link),
                        "title": title,
                        "icon": icon,
                    }
                )

    def query(self):
        return self.menu


class SidebarPageIndexEntry:
    def __init__(self, path: str, header: str):
        self.children: OrderedDict[str, SidebarPageIndexEntry] = OrderedDict()
        self.path: str = path
        self.header: str = header
        self.is_directory_symlink: bool = False


class SidebarPageIndex:

    AXT_HEADING = re.compile(
        r' {0,3}(#{1,6})(?!#+)(?: *\n+|' r'\s+([^\n]*?)(?:\n+|\s+?#+\s*\n+))'
    )
    SETEX_HEADING = re.compile(r'([^\n]+)\n *(=|-){2,}[ \t]*\n+')

    def __init__(
        self,
        path: str | None = None,
        mode: str = "",
        filter_order: bool = True,
    ):
        """
        Initialize SidebarPageIndex

        Args:
            path: path to current file
            mode: filter/sort mode to use (constants from config)
            filter_order: if to use filters and sorting on page index
        """
        self.path = get_page_directoryname(path or "/")
        if not app.config["RETAIN_PAGE_NAME_CASE"]:
            self.path = self.path.lower()
        self.path_depth = len(split_path(self.path))
        try:
            self.max_depth = int(app.config["SIDEBAR_MENUTREE_MAXDEPTH"])
        except ValueError:
            self.max_depth = None
        self.mode = app.config["SIDEBAR_MENUTREE_MODE"]
        self.focus = app.config["SIDEBAR_MENUTREE_FOCUS"]
        # overwrite mode if argument is given
        if mode:
            self.mode = mode

        self.filenames_and_header = []

        # load pages
        self.tree: OrderedDict[str, SidebarPageIndexEntry] = OrderedDict()
        if self.mode:
            # check if focus has been disabled, via SIDEBAR_MENUTREE_FOCUS
            if self.focus in ("OFF", "TOP"):
                # without focus load all pages
                self.load(path="")
            else:
                # load all siblings and parents of the current page
                self.load(self.path)

            if filter_order:
                self.tree = self.filter_order_tree(self.tree)

    def read_header(self, filename: str) -> str | None:
        """
        Read header of the file

        Args:
            filename: File from which to read header

        Returns:
            header string or none if not found
        """
        try:
            filehead = storage.load(filename, size=512)
        except StorageError:
            return None
        # find first markdown header in filehead
        header = [line for (_, line) in self.AXT_HEADING.findall(filehead)]
        if len(header):
            return header[0]

        header = [line for (line, _) in self.SETEX_HEADING.findall(filehead)]
        if len(header):
            return header[0]

        return None

    def filter_order_tree(
        self,
        tree: OrderedDict[str, SidebarPageIndexEntry],
    ) -> OrderedDict[str, SidebarPageIndexEntry]:
        """
        Filter and order passed tree

        Args:
            tree: Tree to filter and order

        Returns:
            new filtered and ordered tree
        """
        entries = list(tree.items())

        def sort_by_lower(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> str:
            return str.lower(key[0])

        def sort_by_lower_directories(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> tuple[bool, str]:
            return (len(key[1].children) == 0, str.lower(key[0]))

        def sort_by_ignore_case(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> str:
            return key[0]

        def sort_by_ignore_case_directories(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> tuple[bool, str]:
            return (len(key[1].children) == 0, key[0])

        def sort_by_natural(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> NaturalSortKey:
            return natural_sort_key(key[0])

        def sort_by_natural_directories(
            key: tuple[str, SidebarPageIndexEntry],
        ) -> tuple[bool, NaturalSortKey]:
            return (len(key[1].children) == 0, natural_sort_key(key[0]))

        # filter entries
        if self.mode in ["DIRECTORIES_ONLY"]:
            entries = [
                x
                for x in entries
                if x[1].children or x[1].is_directory_symlink
            ]

        call_hook(
            "sidebar_page_index_filter_entries",
            sidebarPageIndexEntries=entries,
            mode=self.mode,
        )

        # sort entries
        if app.config["SIDEBAR_MENUTREE_IGNORE_CASE"]:
            sort_key = sort_by_lower
        else:
            sort_key = sort_by_ignore_case
        if self.mode in ["DIRECTORIES_GROUPED"]:
            if app.config["SIDEBAR_MENUTREE_IGNORE_CASE"]:
                sort_key = sort_by_lower_directories
            else:
                sort_key = sort_by_ignore_case_directories
        if app.config["PAGE_INDEX_NATURAL_SORT"]:
            if self.mode in ["DIRECTORIES_GROUPED"]:
                sort_key = sort_by_natural_directories
            else:
                sort_key = sort_by_natural

        entries.sort(key=sort_key)

        call_hook(
            "sidebar_page_index_sort_entries",
            sidebarPageIndexEntries=entries,
            mode=self.mode,
        )

        # after filtering and ordering: back to OrderedDict
        sorted_tree = OrderedDict(entries)

        # recursively take care of the child nodes
        for key, values in sorted_tree.items():
            if values.children:
                sorted_tree[key].children = self.filter_order_tree(
                    values.children,
                )
        return sorted_tree

    def add_node(
        self,
        tree: OrderedDict[str, SidebarPageIndexEntry],
        prefix: list[str],
        parts: list[str],
        header: str | None = None,
        is_directory_symlink: bool = False,
        url_path: str | None = None,
    ):
        """
        Add new nodes based of 'prefix' and 'parts' into the given position in the 'tree'

        Args:
            tree: Tree where to insert new node
        """
        # handle max_depth
        if (
            self.max_depth
            and len(prefix) + len(parts) > self.path_depth + self.max_depth
        ):
            return
        if parts[0] not in tree:
            new_entry = SidebarPageIndexEntry(
                path=get_pagename(
                    join_path(prefix + parts),
                    full=True,
                    header=header if len(parts) == 1 else None,
                ),
                header=get_pagename_for_title(
                    join_path(prefix + parts),
                    full=False,
                    header=header if len(parts) == 1 else None,
                ),
            )
            tree[parts[0]] = new_entry
        if len(parts) == 1 and is_directory_symlink:
            tree[parts[0]].is_directory_symlink = True
        if len(parts) == 1 and url_path is not None:
            # the page might need the .md suffix in the url, see #612
            tree[parts[0]].path = url_path
        if len(parts) > 1:
            self.add_node(
                tree[parts[0]].children,
                prefix + [parts[0]],
                parts[1:],
                header,
                is_directory_symlink,
                url_path,
            )

    def load(self, path: str):
        """
        Add sidebar page index entries into self.tree

        Args:
            path: Path within storage from which to get entries
        """
        t_start = timer()
        files, directories = storage.list(p=path)
        app.logger.debug(
            f"SidebarPageIndex.load({path}) storage.list() files took {timer() - t_start:.3f} seconds."
        )

        t_start = timer()
        entries: list[str] = []
        directory_symlinks: set[str] = set()
        for filename in [
            f for f in files if f.endswith(".md")
        ]:  # filter .md files
            filename = os.path.join(path, filename)
            parents = split_path(filename)[:-1]
            # ensure all parents are in the entries
            for i in range(len(parents)):
                pp = join_path(parents[0 : i + 1])
                entries.append(pp)
            entries.append(filename)

        # Directory entries are normally derived from the paths of pages.
        # Add only internal directory symlinks explicitly so they can act as
        # navigation shortcuts without traversing or duplicating their target.
        for directory in directories:
            directory = os.path.join(path, directory)
            if not storage.islink(directory):
                continue

            try:
                canonical_directory = storage.canonical_filename(directory)
            except StorageError:
                continue

            if canonical_directory == directory or not storage.isdir(
                canonical_directory
            ):
                continue

            # A page at the alias path takes precedence over the directory.
            if storage.exists(directory + ".md"):
                continue

            entries.append(directory)
            directory_symlinks.add(directory)

        entries = list(set(entries))
        entries.sort()

        for entry in entries:
            header = None
            url_path = None
            if entry.endswith(".md"):
                header = self.read_header(entry)
                url_path = get_pagepath_for_url(entry, header=header)
                # only pages with dots in the name need a special url_path
                if not url_path.endswith(".md"):
                    url_path = None
                entry = entry[:-3]
            parts = split_path(entry)
            # a root-level ".md" has no pagename, skip it
            if not parts:
                continue
            self.filenames_and_header.append((entry, header))
            self.add_node(
                self.tree,
                [],
                parts,
                header,
                is_directory_symlink=entry in directory_symlinks,
                url_path=url_path,
            )
        app.logger.debug(
            f"SidebarPageIndex.load({path}) reading entries, adding nodes took {timer() - t_start:.3f} seconds."
        )

    def query(self) -> OrderedDict[str, SidebarPageIndexEntry]:
        return self.tree
