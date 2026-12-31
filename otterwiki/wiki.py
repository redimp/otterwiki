#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import regex
from datetime import UTC, datetime, timedelta

from io import BytesIO
from time import strftime
from timeit import default_timer as timer
from typing import List, cast
from urllib.parse import quote_from_bytes, unquote, urljoin
import textwrap

import PIL.Image
import PIL.ImageOps
from flask import (
    abort,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_file,
    session,
)
from markupsafe import Markup, escape as html_escape
from werkzeug.http import http_date
from werkzeug.utils import secure_filename

from feedgen.feed import FeedGenerator
from bs4 import BeautifulSoup

from otterwiki.auth import current_user, has_permission
from otterwiki.gitstorage import (
    StorageError,
    StorageNotFound,
    StorageUnsafePath,
)
from otterwiki.helper import (
    url_for,
    auto_url,
    get_attachment_directoryname,
    get_breadcrumbs,
    get_filename,
    get_filename_for_link,
    get_ftoc,
    get_pagename,
    get_pagename_for_title,
    get_pagename_prefixes,
    get_pagepath_for_url,
    patchset2urlmap,
    resolve_dotted_pagepath,
    toast,
    update_ftoc_cache,
    upsert_pagecrumbs,
)
from otterwiki.models import Drafts
from otterwiki.plugins import (
    chain_hooks,
    collect_hook,
    call_hook,
    plugin_manager,
)
from otterwiki.pluginmgmt import collect_plugin_info
from otterwiki.renderer import pygments_render, pygments_render_lines
from otterwiki.server import app, app_renderer, db, storage
from otterwiki.sidebar import SidebarMenu, SidebarPageIndex
from otterwiki.pageindex import PageIndex
from otterwiki.util import (
    diff_side_by_side_html,
    empty,
    get_header,
    get_page_directoryname,
    get_pagepath,
    guess_mimetype,
    join_path,
    pagepath_too_deep,
    patchset2filedict,
    sanitize_filename,
    sanitize_pagename,
    sizeof_fmt,
    split_lines,
    split_path,
    get_PatchSet,
    int_or_None,
    diff_content,
    normalize_content,
)

from .backlinks import rename_backlinks

# global timeout used in regexps
_REGEX_TIMEOUT = 5

if not hasattr(PIL.Image, 'Resampling'):  # Pillow<9.0
    PIL.Image.Resampling = PIL.Image


class Changelog:
    def __init__(self, commit_start=None):
        self.commit_start = commit_start
        self.commit_count = 100
        pass

    def get(self, _external=False):
        log = []
        # filter log
        for orig_entry in storage.log():
            entry = dict(orig_entry)
            entry["files"] = {}
            for filename in cast(List[str], orig_entry["files"]):
                entry["files"][filename] = {}
                (
                    entry["files"][filename]["name"],
                    entry["files"][filename]["url"],
                ) = auto_url(
                    filename,
                    entry["revision"],
                    _external=_external,
                )
                entry["files"][filename]["mimetype"] = guess_mimetype(filename)
            log.append(entry)
        return log

    def render(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        log = self.get()
        pages = []
        next_page = None
        previous_page = None
        active_page = -1
        # pagination
        if self.commit_start is None:
            self.commit_start = log[0]["revision"]

        log_page = []
        started = False
        start_n = 0
        for n, entry in enumerate(log):
            if entry["revision"] == self.commit_start:
                started = True
                start_n = n
            elif not started:
                continue
            log_page.append(entry)
            if len(log_page) > self.commit_count:
                break
        # find paging revisions
        commit_i = 0
        page_i = 1
        while commit_i < len(log):
            if (commit_i >= start_n) and (
                commit_i < start_n + self.commit_count
            ):
                active_page = page_i
                try:
                    previous_page = pages[-1]["revision"]
                except IndexError:
                    pass
            pages.append(
                {
                    "i": page_i,
                    "revision": log[commit_i]["revision"],
                    "active": active_page == page_i,
                    "dummy": False,
                }
            )
            try:
                if pages[-2]["active"]:
                    next_page = pages[-1]["revision"]
            except IndexError:
                pass
            commit_i += self.commit_count
            page_i += 1
        log = log_page
        # store first and last page
        first_page = pages[0]["revision"]
        last_page = pages[-1]["revision"]
        # thin out pages
        page_span = 4
        max_pages = 8
        if len(pages) > max_pages:
            # calculate how many pages would be displayed left and right of the active page
            l_len = active_page - max(1, active_page - page_span)
            r_len = min(active_page + page_span, len(pages)) - active_page
            # to have a fixed length of displayed pages add the missing
            # lengths to the respectively other side
            if l_len < page_span:
                r_len += page_span - l_len
            if r_len < page_span:
                l_len += page_span - r_len
            # calculate array positions
            l_pos = active_page - l_len - 1
            r_pos = active_page + r_len
            # left of active page
            pages_short = pages[l_pos:active_page]
            if l_pos > 0:
                # insert dummy (and remove page to not break the layout)
                pages_short = [{"dummy": True}] + pages_short[1:]
            # right of active page
            pages_short += pages[active_page:r_pos]
            if r_pos < len(pages):
                # insert dummy (and remove page to not break the layout)
                pages_short = pages_short[:-1] + [{"dummy": True}]
            # use the shorter page list
            pages = pages_short

        menutree = SidebarPageIndex("/")
        return render_template(
            "changelog.html",
            log=log,
            title="Changelog",
            pages=pages,
            first_page=first_page,
            last_page=last_page,
            previous_page=previous_page,
            next_page=next_page,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
        )

    def revert_form(self, revision, message):
        if not has_permission("WRITE"):
            abort(403)
        return render_template(
            "revert.html",
            revision=revision,
            message=message,
            title="Revert commit [{}]".format(revision),
        )

    def revert(self, revision, message, author):
        if not has_permission("WRITE"):
            abort(403)
        toast_message = "Reverted commit {}.".format(revision)
        if empty(message):
            message = toast_message
        try:
            storage.revert(revision, message=message, author=author)
        except StorageError as e:
            toast("Error: Unable to revert {}.".format(revision), "error")
            app.logger.error(f"Unable to revert {revision}: {e}")
        else:
            toast(toast_message)
        return redirect(url_for("changelog"))

    def show_commit(self, revision):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        try:
            metadata, diff = storage.show_commit(revision)
        except StorageError as e:
            app.logger.error(e)
            abort(404)

        patchset = get_PatchSet(diff)
        pagepath = None

        url_map = patchset2urlmap(patchset, revision)
        if len(url_map) == 1:
            filename = list(url_map.keys())[0]
            pagepath = get_pagepath_for_url(filename)

        menutree = SidebarPageIndex(pagepath)

        file_diffs = patchset2filedict(patchset)
        return render_template(
            "diff.html",
            title="commit {}".format(revision),
            metadata=metadata,
            url_map=url_map,
            file_diffs=file_diffs,
            patchset=patchset,
            revision=revision,
            withlinenumbers=False,
            pagepath=pagepath,
            breadcrumbs=get_breadcrumbs(pagepath),
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
        )

    def get_feedgenerator(self):
        t_start = timer()
        log = self.get(_external=True)
        fg = FeedGenerator()
        # Wiki Core information
        fg.title(app.config["SITE_NAME"] or "An Otter Wiki" + " -  Changelog")
        fg.description(
            app.config["SITE_DESCRIPTION"] or "All recent changes to the wiki"
        )
        # Logo
        site_logo = app.config["SITE_LOGO"]
        if not empty(site_logo):
            fg.logo(
                urljoin(
                    url_for("index", _external=True),
                    site_logo.strip(),
                )
            )
        else:
            fg.logo(
                url_for("static", filename="img/otterhead.png", _external=True)
            )
        # add the changelog
        for entry in log:
            fe = fg.add_entry()
            if entry["author_name"]:
                fe.author(
                    {
                        "name": entry["author_name"],
                        "email": entry["author_email"] or "",
                    }
                )
            # link to commit
            fe.id(
                url_for(
                    "show_commit", revision=entry["revision"], _external=True
                ),
            )
            fe.guid(
                url_for(
                    "show_commit", revision=entry["revision"], _external=True
                ),
                permalink=True,
            )
            elements = []
            for _, details in entry["files"].items():
                elements.append(details["name"])
                if details["url"] and details["mimetype"]:
                    if details["mimetype"] == "text/markdown":
                        # since we render markdown as html, change the type
                        fe.enclosure(url=details["url"], type="text/html")
                    else:
                        fe.enclosure(
                            url=details["url"], type=details["mimetype"]
                        )
            title = ", ".join(elements)
            fe.title(f"Commit " + entry["revision"] + ": " + title)
            fe.description(entry["message"] or "-/-")
            fe.published(entry["datetime"])

        app.logger.debug(
            f"get_feedgenerator() took {timer() - t_start:.3f} seconds."
        )
        return fg

    def feed_rss(self):
        if not has_permission("READ"):
            abort(403)
        fg = self.get_feedgenerator()
        # update link
        fg.link(href=url_for("changelog_feed_rss", _external=True), rel='self')
        return fg.rss_str(pretty=True)

    def feed_atom(self):
        if not has_permission("READ"):
            abort(403)
        fg = self.get_feedgenerator()
        fg.id(url_for("changelog_feed_atom", _external=True))
        # update link
        fg.link(
            href=url_for("changelog_feed_atom", _external=True), rel='self'
        )
        return fg.atom_str(pretty=True)


# the views of the diff page, the first one is the default
DIFF_VIEWS = ("inline", "side-by-side")


class Page:
    def __init__(
        self,
        pagepath: str | None = None,
        pagename: str | None = None,
        revision: str | None = None,
    ):

        if pagepath is not None:
            # a pagepath ending with .md can reach an existing file with
            # dots in its name, see #612
            self.pagepath = resolve_dotted_pagepath(
                pagepath
            ) or sanitize_pagename(pagepath, handle_md=True)
            self.pagename = get_pagename(self.pagepath)
        elif pagename is not None:
            self.pagename = sanitize_pagename(pagename, handle_md=True)
            self.pagepath = get_pagepath(self.pagename)

        self.page_view_url = url_for("view", path=self.pagepath)

        self.pagename_full = get_pagename(self.pagepath, full=True)
        self.revision = revision

        self.filename = get_filename(self.pagepath)
        self.attachment_directoryname = get_attachment_directoryname(
            self.filename
        )

        # load page content and metadata
        self.storage_error = None
        try:
            self.content, self.metadata = self.load(revision=self.revision)
            self.exists = True
        except StorageNotFound:
            self.metadata = None
            self.content = None
            self.exists = False
        except StorageError as e:
            self.metadata = None
            self.content = None
            self.exists = True
            self.storage_error = str(e)

        if self.content is not None:
            header = get_header(self.content)
            self.pagename = get_pagename_for_title(
                self.pagepath, full=False, header=header
            )
            self.pagename_full = get_pagename_for_title(
                self.pagepath, full=True, header=header
            )

    def breadcrumbs(self):
        return get_breadcrumbs(self.pagepath)

    def load(self, revision: str | None):
        metadata = None
        content = None

        # if a revision is specified, we need to handle potential previous file renames
        if revision is not None:
            try:
                # first try with the current filename
                content = storage.load(self.filename, revision=revision)
                metadata = storage.metadata(self.filename, revision=revision)
            except StorageNotFound as original_error:
                # if that fails, try to get the filename that was used at this revision
                try:
                    filename_at_revision = storage.get_filename_at_revision(
                        self.filename, revision
                    )
                    if filename_at_revision != self.filename:
                        content = storage.load(
                            filename_at_revision, revision=revision
                        )
                        metadata = storage.metadata(
                            filename_at_revision, revision=revision
                        )
                    else:
                        raise original_error
                except StorageNotFound:
                    raise original_error
        else:
            try:
                content = storage.load(self.filename, revision=revision)
                metadata = storage.metadata(self.filename, revision=revision)
            except StorageNotFound as e:
                if all([not metadata, not content]):
                    # If both are None, raise the exception. Otherwise, a warning will show on the page that
                    # the file is not under version control.
                    raise e

        return content, metadata

    def _render_custom_404(self):
        not_found_page = (app.config.get("NOT_FOUND_PAGE") or "").strip("/")
        if not not_found_page or not_found_page.startswith("-/"):
            return None, None
        page = Page(not_found_page)
        if not page.exists or page.storage_error is not None:
            app.logger.warning(
                "NOT_FOUND_PAGE {} does not exist".format(not_found_page)
            )
            return None, None
        # send context of the page rendered to plugins
        call_hook("page_render_context", page=page, preview=False)
        htmlcontent, _, library_requirements = app_renderer.markdown(
            page.content, page_url=page.page_view_url
        )
        htmlcontent = chain_hooks(
            "page_view_htmlcontent_postprocess", htmlcontent, page
        )
        return htmlcontent, library_requirements

    def exists_or_404(self, in_git: bool = False):
        if not self.exists or (in_git and self.metadata is None):
            app.logger.warning("Not found {}".format(self.pagename))
            custom_404_html, library_requirements = self._render_custom_404()
            extra_js = ""
            if custom_404_html:
                extra_js = "".join(collect_hook("renderer_javascript"))
                if len(extra_js):
                    extra_js = (
                        f"<script type=\"text/javascript\">{extra_js}</script>"
                    )
            response404 = make_response(
                render_template(
                    "page404.html",
                    title="{} - not found".format(self.pagename_full),
                    pagename=self.pagename_full,
                    pagepath=self.pagepath,
                    custom_404_html=custom_404_html,
                    library_requirements=library_requirements,
                    extra_js=extra_js,
                ),
                404,
            )
            abort(response404)
        return True

    def _redirect_if_renamed(self):
        """
        Return a redirect to the page this missing page was renamed to, or
        None if there is no such page or REDIRECT_RENAMED_PAGES is disabled.
        """
        if (
            not app.config["REDIRECT_RENAMED_PAGES"]
            or self.exists
            or self.revision is not None
            or request.method not in ["GET", "HEAD"]
            # the link back to the former name, see below
            or request.args.get("redirect") == "no"
        ):
            return None
        filename = storage.get_renamed_filename(self.filename)
        if filename is None or not storage.exists(filename):
            return None
        pagepath = get_pagepath_for_url(filename)
        # not every file has a URL, e.g. files with uppercase names can not be
        # opened without RETAIN_PAGE_NAME_CASE
        if get_filename_for_link(pagepath) != filename:
            return None
        # the path of a page named e.g. "a/view" opens the page "a"
        target_path = unquote(url_for("view", path=pagepath))
        if target_path == request.script_root + request.path:
            return None

        if request.method == "GET":
            toast(
                Markup(
                    'This page was renamed. You have been redirected from '
                    '<a href="{}" class="alert-link">{}</a>.'
                ).format(
                    url_for("view", path=self.pagepath, redirect="no"),
                    self.pagename_full,
                ),
                "warning",
            )
        response = _redirect_to_page(pagepath, code=301)
        # Browsers remember a 301 forever. Make them ask again, a new page
        # might be created with the former name.
        response.headers["Cache-Control"] = "no-cache"
        return response

    def source(self, raw=False):
        # handle permissions
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        # handle case that the page doesn't exists
        if self.storage_error is not None:
            abort(500, description=self.storage_error)
        self.exists_or_404()

        # set title
        title = self.pagename
        if self.revision is not None:
            title = "{} ({})".format(self.pagename, self.revision)

        if raw:
            if self.content is None:
                self.content = ""
            # build a reference link that is appended to the content as markdown comment
            reference = f"\n[]: # ({url_for('source', pagepath=self.pagepath, _external=True)})"
            return (
                self.content + reference,
                200,
                {'Content-Type': 'text/plain; charset=utf-8'},
            )

        source = pygments_render(self.content, lang='markdown')
        menutree = SidebarPageIndex(self.pagepath)

        return render_template(
            "source.html",
            title=title,
            revision=self.revision,
            pagename=self.pagename,
            pagepath=self.pagepath,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            source=source,
            breadcrumbs=self.breadcrumbs(),
        )

    def view(self):
        # handle permissions
        if not has_permission("READ"):
            if current_user.is_authenticated and not current_user.is_approved:
                toast(
                    "You lack the permissions to access this wiki. Please wait for approval."
                )
            elif current_user.is_authenticated and current_user.is_approved:
                toast(
                    "You are logged in but lack READ permissions. Please wait for an administrator to grant access."
                )
            else:
                toast(
                    "You lack the permissions to access this wiki. Please login."
                )
            return redirect(url_for("login", next=request.full_path))
        # handle case that page doesn't exists
        renamed_redirect = self._redirect_if_renamed()
        if renamed_redirect is not None:
            return renamed_redirect
        self.exists_or_404()

        upsert_pagecrumbs(get_pagename(self.pagepath, full=True))

        if self.storage_error is not None:
            menutree = SidebarPageIndex(self.pagepath)
            return render_template(
                "page.html",
                title=self.pagename,
                revision=self.revision,
                pagename=self.pagename,
                pagepath=self.pagepath,
                htmlcontent="",
                toc=[],
                breadcrumbs=self.breadcrumbs(),
                danger_alert=[
                    "Storage error",
                    # danger_alert[1] is rendered with |safe, the error may
                    # contain the filename, so escape it
                    str(html_escape(self.storage_error)),
                ],
                menutree=menutree.query(),
                custom_menu=SidebarMenu().query(),
                description="",
                library_requirements=[],
                canonical_url=url_for(
                    "view", path=self.pagepath, _external=True
                ),
                extra_js="",
            )

        danger_alert = False
        if not self.metadata:
            danger_alert = [
                "Not under version control",
                f"""This page was loaded from the repository but is not added under git version control. Make a commit on the <a href="{url_for('edit', path=self.pagepath)}" class="alert-link">Edit page</a> to add it.""",
            ]

        # send context of the page rendered to plugins
        call_hook("page_render_context", page=self, preview=False)

        # render markdown
        htmlcontent, toc, library_requirements = app_renderer.markdown(
            self.content, page_url=self.page_view_url
        )
        update_ftoc_cache(self.filename, ftoc=toc)

        if len(toc) > 0:
            # use first headline to overwrite pagename
            self.pagename = get_pagename_for_title(
                self.pagepath,
                full=False,
                header=toc[0][3],
            )

        try:
            # set title to the first headline
            title = toc[0][3]
        except IndexError:
            # use pagename as fallback
            title = self.pagename
        if self.revision is not None:
            title = "{} ({})".format(self.pagename, self.revision)

        menutree = SidebarPageIndex(self.pagepath)

        htmlcontent = chain_hooks(
            "page_view_htmlcontent_postprocess", htmlcontent, self
        )

        # generate a description for the meta tag og:description
        soup = BeautifulSoup(htmlcontent[0:1024], "html.parser")
        # turn html into text
        description = soup.text
        # strip the title if the description starts with it
        description = description.removeprefix(title)
        # replace new lines with middle dots
        description = regex.sub(r'[\n]+', '\n', description.strip())
        # add a seperator for better readability
        description = description.replace("\n", "·")
        # make sure the sperator does directly follow a punctuation mark
        description = regex.sub(r"([!.:,])\s*·", r"\1 ", description)
        # finally shorten the description and use it as SITE_DESCRIPTION
        description = textwrap.shorten(
            description,
            width=254,
            placeholder="…",
        )

        # generate canonical URL (without trailing slash)
        # special case: if this is the configured home page, canonical should point to root "/"
        home_page = app.config.get("HOME_PAGE", "")

        is_home_page = False
        if not home_page and self.pagepath.lower() == "home":
            is_home_page = True
        elif home_page and not home_page.startswith("/-/"):
            # custom page - normalize both paths for comparison
            custom_page_normalized = get_filename(
                home_page.strip("/")
            ).replace(".md", "")
            current_page_normalized = self.filename.replace(".md", "")
            if app.config.get("RETAIN_PAGE_NAME_CASE"):
                is_home_page = (
                    custom_page_normalized == current_page_normalized
                )
            else:
                is_home_page = (
                    custom_page_normalized.lower()
                    == current_page_normalized.lower()
                )

        if is_home_page:
            canonical_url = url_for("index", _external=True)
        else:
            canonical_url = url_for("view", path=self.pagepath, _external=True)

        extra_js = "".join(collect_hook("renderer_javascript"))

        if len(extra_js):
            extra_js = f"<script type=\"text/javascript\">{extra_js}</script>"

        # render template
        return render_template(
            "page.html",
            title=title,
            revision=self.revision,
            pagename=self.pagename,
            pagepath=self.pagepath,
            htmlcontent=htmlcontent,
            toc=toc,
            breadcrumbs=self.breadcrumbs(),
            danger_alert=danger_alert,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            description=description,
            library_requirements=library_requirements,
            canonical_url=canonical_url,
            extra_js=extra_js,
        )

    def preview(self, content=None, cursor_line=None):
        if not has_permission("WRITE"):
            abort(403)
        if content is None:
            # handle case that the page doesn't exists
            self.exists_or_404()
            # no content in form use loaded page
            content = self.content

        # send context of the page rendered to plugins
        call_hook("page_render_context", page=self, preview=True)

        # render preview html from markdown
        content_html, toc, library_requirements = app_renderer.markdown(
            content, cursor=cursor_line, page_url=self.page_view_url
        )
        # update pagename from toc
        if len(toc) > 0:
            # use first headline to overwrite pagename
            self.pagename = get_pagename_for_title(
                self.pagepath,
                full=False,
                header=toc[0][3],
            )

        # render toc into the html template
        toc_html = render_template(
            "snippets/toc.html",
            toc=toc,
        )
        # render preview into the html template
        preview_html = render_template(
            "preview.html",
            pagename=self.pagename,
            pagepath=self.pagepath,
            content_html=content_html,
            breadcrumbs=self.breadcrumbs(),
        )

        preview_js = "".join(collect_hook("renderer_javascript"))

        return {
            "preview_content": preview_html,
            "preview_toc": toc_html,
            "library_requirements": library_requirements,
            "preview_js": preview_js,
        }

    def editor(self, author, handle_draft=None):
        if not has_permission("WRITE"):
            abort(403)
        if self.storage_error is not None:
            abort(500, description=self.storage_error)
        if self.exists:
            content = self.content
            # FIXME: This could be improved by storing the last position a user
            #        edited on a page.
            cursor_line = 0
            cursor_ch = 0
        else:
            content = self._new_page_content()
            # Place the cursor in the beginning of the first (empty) line of the\
            # new document
            cursor_line = 2
            cursor_ch = 0

        # check Drafts
        app.logger.debug("Page.editor() Checking for draft")
        t_start = timer()
        draft = self.load_draft(author=author)

        app.logger.debug(
            "Page.editor() load_draft(): {}, took {:.3f} seconds.".format(
                "None" if draft is None else "found", timer() - t_start
            )
        )
        revision = self.metadata.get("revision", "") if self.metadata else ""
        # saving checks that the page has not been changed since this revision
        save_revision = revision
        if draft is not None:
            # the revision the draft is based on, empty for a new page
            draft_revision = draft.revision or ""
            if handle_draft is None:
                return self._draft_overview(
                    draft, draft_revision, self._changes_since(draft_revision)
                )
            if handle_draft == "discard":
                self.discard_draft(author=author)
            if handle_draft == "edit":
                changes = self._changes_since(draft_revision)
                content = draft.content
                cursor_line = draft.cursor_line
                cursor_ch = draft.cursor_ch
                # keep the revision the draft is based on, so the draft
                # stays marked as outdated until the page is saved
                revision = draft_revision
                if changes is None or len(changes) > 0:
                    toast(
                        "{} has been changed since the draft was started. "
                        "Saving the draft overwrites these changes.".format(
                            self.pagename_full
                        ),
                        "warning",
                    )

        # get file listing
        t_start = timer()
        files = [
            f.data
            for f in self._attachments(maximum=100, exclude_extensions=".md")
            if f.metadata is not None
        ]
        app.logger.debug(
            "Page.editor() collecting {} attachments (files) took {:.3f} seconds.".format(
                len(files), timer() - t_start
            )
        )
        # get page listing
        page_idx = PageIndex()
        # collect embedding_info to display in the markdown syntax help
        embedding_info = collect_plugin_info(category="Syntax/Embeddings")

        return render_template(
            "editor.html",
            title="{} - edit".format(self.pagename),
            pagename=self.pagename,
            pagepath=self.pagepath,
            content_editor=content,
            default_commit_message=strftime(
                app.config["DEFAULT_COMMIT_MESSAGE"].replace(
                    "%P", self.pagename
                )
            ),
            files=files,
            pages=list(page_idx.pages()),
            cursor_line=cursor_line,
            cursor_ch=cursor_ch,
            revision=revision,
            save_revision=save_revision,
            force_load_libraries=True,
            embedding_info=embedding_info,
        )

    def _changes_since(self, revision):
        """
        Returns the commits of the page newer than revision, newest first.
        Returns None if revision can not be found in the history of the page.
        """
        try:
            log = storage.log(self.filename)
        except StorageNotFound:
            log = []
        changes = []
        for entry in log:
            if entry["revision"] == revision:
                return changes
            changes.append(entry)
        # an empty revision marks a draft of a page that didn't exist yet
        return changes if not revision else None

    def _draft_overview(self, draft, draft_revision, changes):
        # diff the draft against the version it is based on, so the diff shows
        # only the changes made in the draft
        base_content = None
        if not draft_revision:
            base_content = self._new_page_content()
        elif changes is not None:
            try:
                base_content, _ = self.load(revision=draft_revision)
            except StorageError:
                pass
        # fall back to the stored version, if the base can not be loaded
        diff_against_stored = base_content is None
        if diff_against_stored:
            base_content = (
                self.content if self.exists else self._new_page_content()
            )
        base_content = base_content or ""
        draft_content = draft.content or ""
        # highlight the markdown of both versions as a whole, so e.g. code
        # blocks are highlighted correctly, and pick the lines of the diff
        base_html = pygments_render_lines(
            normalize_content(base_content), "markdown"
        )
        draft_html = pygments_render_lines(
            normalize_content(draft_content), "markdown"
        )

        draft_diff = diff_side_by_side_html(
            diff_content(base_content, draft_content),
            html_a=base_html,
            html_b=draft_html,
        )
        return render_template(
            "draft.html",
            title="{} - draft".format(self.pagename),
            pagename=self.pagename,
            pagepath=self.pagepath,
            draft_datetime=draft.datetime.astimezone(UTC),
            draft_revision=draft_revision,
            draft_diff=draft_diff,
            diff_against_stored=diff_against_stored,
            changes=changes,
            page_exists=self.exists,
            current_revision=(
                self.metadata.get("revision") if self.metadata else None
            ),
        )

    def save(
        self,
        content,
        commit,
        author,
        revision=None,
        cursor_line=0,
        cursor_ch=0,
    ):
        if not has_permission("WRITE"):
            abort(403)

        if pagepath_too_deep(self.pagepath):
            abort(400, description="The page path is too deep.")

        # the page has been changed since the editor was opened (an empty
        # revision means the page did not exist), keep the content as draft
        # and let the user decide
        current_revision = (
            self.metadata.get("revision", "") if self.metadata else ""
        )
        if revision is not None and revision != current_revision:
            result = self.save_draft(
                author=author,
                content=content,
                revision=revision,
                cursor_line=cursor_line,
                cursor_ch=cursor_ch,
            )
            if result["status"] == "draft saved":
                toast(
                    "{} has been changed while you were editing. "
                    "Your changes have not been saved, they are kept "
                    "as a draft.".format(self.pagename_full),
                    "warning",
                )
                return redirect(url_for("edit", path=self.pagepath))
            # otherwise the content is the same as the current page, the
            # draft was discarded and storage.store() below reports that
            # nothing changed

        if app.config["COMMIT_MESSAGE"].upper() == "DISABLED":
            commit = strftime(
                app.config["DEFAULT_COMMIT_MESSAGE"].replace(
                    "%P", self.pagename
                )
            )

        # store page
        try:
            changed = storage.store(
                filename=self.filename,
                content=content,
                message=commit,
                author=author,
            )
        except StorageUnsafePath as e:
            abort(403, description=str(e))
        if not changed:
            toast("Nothing changed.", "warning")
        else:
            toast("{} saved.".format(self.pagename_full))
            # notify plugins
            plugin_manager.hook.page_saved(
                pagepath=self.pagepath,
                content=content,
                author=author,
                message=commit,
            )
        # take care of drafts
        self.discard_draft(author)
        # redirect to view
        return redirect(url_for("view", path=self.pagepath))

    def create(self):
        if not has_permission("WRITE"):
            abort(403)

        if self.exists:
            toast("{} exists already.".format(self.pagename), "warning")

        return redirect(url_for("edit", path=self.pagepath))

    def blame(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        # handle case that the page doesn't exists
        if self.storage_error is not None:
            abort(500, description=self.storage_error)
        self.exists_or_404(in_git=True)

        try:
            data = storage.blame(self.filename, self.revision)
        except StorageError:
            abort(404)

        markup_lines = pygments_render(self.content, lang="markdown")
        # fix markup_lines
        markup_lines = markup_lines.replace(
            '<div class="highlight"><pre><span></span>', ""
        )
        markup_lines = markup_lines.replace("</pre></div>", "")
        markup_lines = split_lines(markup_lines)
        # filter data
        fdata = []
        # helper
        last = None
        last_index = 0
        oddeven = "odd"
        # use highlighted lines
        for row in data:
            try:
                line = markup_lines[int(row[3]) - 1]
            except IndexError:
                # this happens when the file has trailing empty lines that were removed by the pygments_render
                line = ""
            if row[0] != last:
                oddeven = "odd" if oddeven == "even" else "even"
                fdata.append(
                    [
                        row[0],  # revision
                        row[1],  # author
                        row[2],  # datetime
                        int(row[3]),  # linenumber
                        line,  # the actual line
                        f"chunk-start chunk-start-{oddeven}",  # alternating css class
                        row[0],  # revision used as border-color
                        row[5],  # commit message
                        1,  # lines covered by the meta
                    ]
                )
                last = row[0]
                last_index = len(fdata) - 1
            else:
                fdata.append(
                    ("", "", "", int(row[3]), line, oddeven, row[0], "", 0)
                )
                fdata[last_index][8] += 1
        menutree = SidebarPageIndex(self.pagepath)
        title = "{} - blame".format(self.pagename)
        if self.revision is not None:
            title = "{} ({})".format(title, self.revision)
        return render_template(
            "blame.html",
            title=title,
            pagepath=self.pagepath,
            pagename=self.pagename,
            blame=fdata,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            breadcrumbs=self.breadcrumbs(),
            revision=self.revision,
        )

    def diff(self, rev_a=None, rev_b=None):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        # handle case that the page doesn't exists
        self.exists_or_404()

        try:
            diff = storage.diff(rev_a, rev_b)
        except StorageError:
            abort(404)
        patchset = get_PatchSet(diff)
        url_map = patchset2urlmap(patchset, rev_b, rev_a)
        file_diffs = patchset2filedict(patchset)

        # find the metadata of both revisions in the log of the page
        try:
            log = storage.log(self.filename)
        except StorageNotFound:
            log = []

        def find_index(revision):
            for i, entry in enumerate(log):
                if entry["revision-full"].startswith(revision):
                    return i
            return None

        index_a, index_b = find_index(rev_a), find_index(rev_b)

        # the filenames of the page at both revisions, to follow renames
        page_filenames = {self.filename}
        for index in (index_a, index_b):
            if index is not None:
                page_filenames.update(log[index]["files"])

        # previous and next edit, the log is ordered newest first
        prev_url, next_url = None, None
        if index_a is not None and index_b is not None:
            older, newer = max(index_a, index_b), min(index_a, index_b)
            if older + 1 < len(log):
                prev_url = url_for(
                    "diff",
                    path=self.pagepath,
                    rev_a=log[older + 1]["revision"],
                    rev_b=log[older]["revision"],
                )
            if newer > 0:
                next_url = url_for(
                    "diff",
                    path=self.pagepath,
                    rev_a=log[newer]["revision"],
                    rev_b=log[newer - 1]["revision"],
                )

        # inline or side by side, the choice is remembered in the session
        view = request.args.get("view")
        if view in DIFF_VIEWS:
            session["diff_view"] = view
        else:
            view = session.get("diff_view")
            if view not in DIFF_VIEWS:
                view = DIFF_VIEWS[0]
        side_by_side = {}
        if view == "side-by-side":
            for file in patchset:
                if file.path not in page_filenames:
                    continue
                urlobj = url_map[file.path]
                side_by_side[file.path] = diff_side_by_side_html(
                    file_diffs[file.path],
                    html_a=self._diff_highlight(urlobj.source_file, rev_a),
                    html_b=self._diff_highlight(urlobj.target_file, rev_b),
                )

        menutree = SidebarPageIndex(self.pagepath)
        return render_template(
            "diff.html",
            view=view,
            side_by_side=side_by_side,
            metadata_a=log[index_a] if index_a is not None else None,
            metadata_b=log[index_b] if index_b is not None else None,
            prev_url=prev_url,
            next_url=next_url,
            title="{} - diff {} {}".format(self.pagename, rev_a, rev_b),
            pagepath=self.pagepath,
            pagename=self.pagename,
            page_filenames=page_filenames,
            file_diffs=file_diffs,
            patchset=patchset,
            url_map=url_map,
            rev_a=rev_a,
            rev_b=rev_b,
            withlinenumbers=False,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            breadcrumbs=self.breadcrumbs(),
        )

    def _diff_highlight(self, filename, revision):
        """
        Returns the highlighted lines of a markdown file at revision, or
        None if the file can not be highlighted line by line.
        """
        if filename == "/dev/null" or not filename.endswith(".md"):
            return None
        try:
            content = storage.load(filename, revision=revision)
        except StorageError:
            return None
        html_lines = pygments_render_lines(content, "markdown")
        # pygments drops leading and trailing empty lines, the lines would
        # not match the line numbers of the diff anymore
        if len(html_lines) != len(split_lines(content)):
            return None
        return html_lines

    def history(self, rev_a: str | None = None, rev_b: str | None = None):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)

        self.exists_or_404(in_git=True)

        orig_log = storage.log(self.filename)

        if request.method == "POST":
            if rev_a is None or rev_b is None:
                toast("Please select two revisions to compare.", "warning")
            elif rev_a == rev_b:
                toast("Please select two different revisions.", "warning")
            else:
                # the log is ordered newest first, make sure rev_a is the
                # older revision, so that the diff shows old -> new
                revisions = [str(entry['revision']) for entry in orig_log]
                if (
                    rev_a in revisions
                    and rev_b in revisions
                    and revisions.index(rev_a) < revisions.index(rev_b)
                ):
                    rev_a, rev_b = rev_b, rev_a
                return redirect(
                    url_for(
                        "diff", path=self.pagepath, rev_a=rev_a, rev_b=rev_b
                    )
                )

        log = []
        for i, orig_entry in enumerate(orig_log):
            if len(orig_log) > 1 and i == 0 and rev_b is None:
                rev_b = str(orig_entry['revision'])
            elif len(orig_log) > 1 and i == 1 and rev_a is None:
                rev_a = str(orig_entry['revision'])
            entry = dict(orig_entry)

            entry["url"] = url_for(
                "view", path=self.pagepath, revision=entry["revision"]
            )

            log.append(entry)
        menutree = SidebarPageIndex(self.pagepath)
        return render_template(
            "history.html",
            title="{} - History".format(self.pagename),
            pagename=self.pagename,
            pagepath=self.pagepath,
            log=log,
            rev_a=rev_a,
            rev_b=rev_b,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            breadcrumbs=self.breadcrumbs(),
        )

    def rename(self, new_pagename, message, author, update_backlinks):
        if not has_permission("WRITE"):
            abort(403)
        # filename
        new_filename = get_filename(new_pagename)
        # check for attachments
        files, directories = storage.list(self.attachment_directoryname)

        # handle case that the page and no attachments exist
        if not self.exists and (len(files) + len(directories)) == 0:
            self.exists_or_404()

        # Perform the rename(s) first, deferring the commit. These may fail
        # (e.g. the target already exists), and we must not rewrite backlinks
        # in other pages before the rename itself has succeeded - otherwise a
        # failure would leave those rewrites staged but uncommitted.
        #
        # Everything up to and including the commit is staged in the working
        # tree; if any step raises we roll the paths below back to HEAD so a
        # partially applied rename never leaves dangling changes behind.
        # `touched` collects both sides of every rename, since rolling one
        # back means restoring the old path and dropping the new one.
        touched = [self.filename, new_filename]
        try:
            changed_files = []
            if (len(files) + len(directories)) > 0:
                # rename attachment directory
                new_attachment_directoryname = get_attachment_directoryname(
                    new_filename
                )
                touched += [
                    self.attachment_directoryname,
                    new_attachment_directoryname,
                ]
                storage.rename(
                    self.attachment_directoryname,
                    new_attachment_directoryname,
                    author=author,
                    message=message,
                    no_commit=True,
                )
                changed_files.append(new_attachment_directoryname)
            # rename page
            if self.exists:
                storage.rename(
                    self.filename,
                    new_filename,
                    message=message,
                    author=author,
                    no_commit=True,
                    preserve_symlink_target=True,
                )
                changed_files.append(new_filename)

            # Now that the rename has succeeded, rewrite backlinks in other
            # pages.
            pages_updated = (
                rename_backlinks(self.filename, new_pagename)
                if update_backlinks
                else {}
            )
            changed_files += list(pages_updated.keys())
            touched += list(pages_updated.keys())

            # Commit the rename together with the rewritten backlinks, so the
            # repository is never left with uncommitted changes.
            storage.commit(changed_files, message, author, no_add=True)
        except Exception:
            try:
                storage.restore(touched)
            except Exception as rollback_error:
                # never let a failed rollback mask what actually went wrong
                app.logger.error(
                    "Rolling back the rename of %s failed: %s",
                    self.filename,
                    rollback_error,
                )
            raise

        # notify plugins of backlink pages updated. rename_backlinks() keys
        # its result by filename, since that is what the commit above needs,
        # but page_saved is documented to carry a pagepath - the same kind of
        # value Page.save() passes.
        for filename, content in pages_updated.items():
            plugin_manager.hook.page_saved(
                pagepath=get_pagepath_for_url(filename),
                content=content,
                author=author,
                message=message,
            )

    def handle_rename(self, new_pagename, message, author, update_backlinks):
        if not has_permission("WRITE"):
            abort(403)
        if empty(new_pagename):
            toast("Please provide a name.", "error")
        elif sanitize_pagename(new_pagename) != new_pagename:
            toast("Please check the pagename ...", "warning")
            new_pagename = sanitize_pagename(new_pagename)
        elif pagepath_too_deep(new_pagename):
            toast("The page path is too deep.", "error")
        elif get_pagename(new_pagename, full=True) == self.pagepath:
            toast("New and old name are the same.", "error")
        elif Page(new_pagename).exists:
            toast(
                f"Unable to rename: {new_pagename} already exists.", "warning"
            )
        else:
            # rename
            if empty(message):
                message = "Renamed {} to {}.".format(
                    self.pagename, new_pagename
                )
            try:
                old_pagepath = self.pagepath
                self.rename(new_pagename, message, author, update_backlinks)
            except Exception as e:
                # I tried to plumb an error message in here, but it did not show up in the UI - turns out these messages
                # get stored in the cookie, and some browsers don't like big cookies:
                # https://flask.palletsprojects.com/en/2.2.x/patterns/flashing/
                #   "Note that browsers and sometimes web servers enforce a limit on cookie sizes. This means that
                #    flashing messages that are too large for session cookies causes message flashing to fail silently."
                toast("Renaming failed.", "error")
                app.logger.error(f"Renaming failed: {e}")
            else:
                # notify plugins
                plugin_manager.hook.page_renamed(
                    old_pagepath=old_pagepath,
                    new_pagepath=new_pagename,
                    author=author,
                    message=message,
                )
                return redirect(url_for("view", path=new_pagename))
        return self.rename_form(new_pagename, message)

    def rename_form(self, new_pagename=None, message=None):
        if not has_permission("WRITE"):
            abort(403)
        menutree = SidebarPageIndex(self.pagepath)
        olddrafts = Drafts.query.filter_by(pagepath=self.pagepath).all()
        if new_pagename != self.pagepath:
            newdrafts = Drafts.query.filter_by(
                pagepath=get_pagepath(new_pagename)
            ).all()
        else:
            newdrafts = []

        return render_template(
            "rename.html",
            title="Rename {}".format(self.pagename),
            pagepath=self.pagepath,
            pagename=get_pagename(self.pagepath, full=True),
            new_pagename=new_pagename,
            message=message,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
            olddrafts=olddrafts,
            newdrafts=newdrafts,
            pagename_prefixes=get_pagename_prefixes(
                filter=[self.pagename, self.pagename_full]
            ),
        )

    def delete(self, message, author, recursive=True):
        if not has_permission("WRITE"):
            abort(403)
        if empty(message):
            message = "{} deleted.".format(self.pagename)
        files = []
        if self.exists:
            files.append(self.filename)
        if recursive:
            files.append(self.attachment_directoryname)
        if len(files) < 1:
            toast("Nothing to delete.")
            return redirect(url_for("view", path=self.pagepath))
        storage.delete(
            files,
            message=message,
            author=author,
        )
        # notify plugins
        plugin_manager.hook.page_deleted(
            pagepath=self.pagepath,
            author=author,
            message=message,
        )
        toast("{} deleted.".format(self.pagename))
        return redirect(url_for("changelog"))

    def delete_form(self):
        if not has_permission("WRITE"):
            abort(403)
        # count attachments and subpages
        files, _ = storage.list(self.attachment_directoryname)
        if len(files) > 0:
            title = "Delete {} and the {} file(s) attached?".format(
                self.pagename, len(files)
            )
        else:
            title = "Delete {} ?".format(self.pagename)
        menutree = SidebarPageIndex(self.pagepath)
        return render_template(
            "delete.html",
            title=title,
            pagepath=self.pagepath,
            pagename=self.pagename,
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
        )

    def _attachments(self, maximum=None, exclude_extensions=None):
        files, _ = storage.list(self.attachment_directoryname, depth=0)
        if exclude_extensions:
            files = [f for f in files if not f.endswith(exclude_extensions)]
        if maximum:
            files = files[:maximum]
        # currently only attached files are handled
        attachments = []
        for f in files:
            try:
                attachments.append(Attachment(self.pagepath, f))
            except StorageError as e:
                # e.g. a symlink pointing outside the repository
                app.logger.warning(f"Skipping attachment: {e}")
        return attachments

    def _attachments_list(self):
        files = [
            f.data
            for f in self._attachments(exclude_extensions=".md")
            if f.metadata is not None
        ]
        return files

    def render_attachments(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        # handle case that the page doesn't exists
        self.exists_or_404()
        # get all attachments with metadata
        files = self._attachments_list()
        menutree = SidebarPageIndex(self.pagepath)
        return render_template(
            "attachments.html",
            title="{} - Attachments".format(self.pagename),
            pagepath=self.pagepath,
            pagename=self.pagename,
            files=files,
            breadcrumbs=self.breadcrumbs(),
            menutree=menutree.query(),
            custom_menu=SidebarMenu().query(),
        )

    def upload_attachments(
        self, files, message, filename, author, inline=False
    ):
        last_uploaded_filename = None
        if not has_permission("UPLOAD"):
            abort(403)
        # attachments to commit in the second step
        to_commit = []
        for upload in files:
            if upload.filename == "":
                # no file selected
                continue
            if not empty(filename):
                fn = sanitize_filename(filename) or secure_filename(filename)
            else:
                fn = sanitize_filename(upload.filename) or secure_filename(
                    upload.filename
                )
            # a markdown attachment is a page one level below this page
            if fn.endswith(".md") and pagepath_too_deep(
                join_path([self.pagepath, fn])
            ):
                toast("The page path is too deep.", "error")
                continue
            attachment = Attachment(self.pagepath, fn)
            # reject a path resolving into .git, e.g. via a symlinked
            # attachment directory pushed via git
            storage._abspath(attachment.filepath)
            # make sure the directory exists
            os.makedirs(attachment.absdirectory, mode=0o775, exist_ok=True)
            upload.save(attachment.abspath)
            to_commit.append(attachment)
            last_uploaded_filename = fn
        if len(to_commit) > 0:
            if filename is None:
                toastmsg = "Added attachment(s): {}.".format(
                    ", ".join([c.filename for c in to_commit])
                )
            else:
                toastmsg = "Updated attachment: {}.".format(
                    ", ".join([c.filename for c in to_commit])
                )
            # default message
            if empty(message):
                message = toastmsg
            storage.commit(
                [a.filepath for a in to_commit], message=message, author=author
            )
            if not inline:
                toast(toastmsg)
        if inline:
            if last_uploaded_filename is None:
                abort(500)
            # return both the filename and the current attachment list
            files = self._attachments_list()
            return jsonify(
                filename=f"./{last_uploaded_filename}", attachments=files
            )
        return redirect(url_for("attachments", pagepath=self.pagepath))

    def get_attachment(self, filename, revision=None):
        return Attachment(self.pagepath, filename, revision).get()

    def get_attachment_thumbnail(
        self, filename, size=None, revision=None, height=None, width=None
    ):
        try:
            size = int(
                size  # pyright: ignore -- the except takes care of None
            )
        except (TypeError, ValueError):
            size = 80
        return Attachment(self.pagepath, filename, revision).get_thumbnail(
            size=size, width=width, height=height
        )

    def edit_attachment(
        self, filename, author, new_filename=None, message=None, delete=None
    ):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        a = Attachment(self.pagepath, filename)
        if not a.exists():
            return abort(404)
        if not empty(delete):
            if not has_permission("WRITE"):
                return abort(403)
            return a.delete(message=message, author=author)
        # rename
        if not empty(new_filename):
            if not has_permission("WRITE"):
                return abort(403)
            new_filename = sanitize_filename(new_filename) or secure_filename(
                new_filename
            )
            if new_filename != filename:
                return a.rename(new_filename, message=message, author=author)
        # show edit form
        return a.edit()

    def expire_anonymous_drafts(self):
        drafts_to_expire = Drafts.query.filter(
            db.and_(
                Drafts.author_email.like("anonymous_uid:%"),
                Drafts.datetime < datetime.now() - timedelta(days=1),
            )
        ).all()
        for draft in drafts_to_expire:
            db.session.delete(draft)
        db.session.commit()

    def load_draft(self, author):
        self.expire_anonymous_drafts()

        if current_user.is_anonymous:
            author_email = current_user.anonymous_uid()
        else:
            author_email = author[1]

        draft = Drafts.query.filter_by(
            pagepath=self.pagepath, author_email=author_email
        ).first()
        return draft

    def discard_draft(self, author):
        if current_user.is_anonymous:
            author_email = current_user.anonymous_uid()
        else:
            author_email = author[1]

        Drafts.query.filter_by(
            pagepath=self.pagepath, author_email=author_email
        ).delete()
        db.session.commit()

    def _new_page_content(self):
        return f"# {self.pagename}\n\n"

    def save_draft(
        self, author, content, revision="", cursor_line=0, cursor_ch=0
    ):
        if not has_permission("WRITE"):
            abort(403)
        # a draft without changes is no draft, e.g. when the user reverted
        # all changes, compare normalized like in views.save()
        stored_content = (
            self.content if self.exists else self._new_page_content()
        )
        if stored_content is not None and normalize_content(
            content
        ) == normalize_content(stored_content):
            self.discard_draft(author)
            return {
                "status": "draft discarded",
            }
        # Handle anonymous users, save draft in session
        if current_user.is_anonymous:
            author_email = current_user.anonymous_uid()
        else:
            author_email = author[1]

        # find existing Draft
        draft = Drafts.query.filter_by(
            pagepath=self.pagepath, author_email=author_email
        ).first()
        if draft is None:
            draft = Drafts()
            draft.pagepath = self.pagepath
            draft.author_email = author_email
        # update content, timestamp, revision, line
        draft.content = content
        draft.datetime = datetime.now(UTC)
        draft.revision = revision
        draft.cursor_line = cursor_line
        draft.cursor_ch = cursor_ch

        db.session.add(draft)
        db.session.commit()

        return {
            "status": "draft saved",
        }


# Attachments are user supplied and served from the wiki origin. The sandbox
# keeps any script inside them (e.g. an HTML or SVG file opened directly)
# from running in that origin. Images embedded via <img> are not affected.
ATTACHMENT_CSP = (
    "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:"
)
# Browsers refuse to render PDFs or play media in a sandboxed document. These
# types can not execute script in the wiki origin, so they skip the CSP.
ATTACHMENT_CSP_EXEMPT_PREFIXES = ("application/pdf", "video/", "audio/")
# Document types that browsers render as active content. They are never
# rendered inline, but downloaded instead.
ATTACHMENT_FORCE_DOWNLOAD = {
    "text/html",
    "application/xhtml+xml",
    "application/xml",
    "text/xml",
    "text/xsl",
    "application/xslt+xml",
    "application/mathml+xml",
    "application/rdf+xml",
    "application/vnd.mozilla.xul+xml",
}


class Attachment:
    def __init__(self, pagepath, filename, revision=None):
        self.pagepath = pagepath
        self.filename = filename
        self.revision = revision
        self.absdirectory = os.path.join(
            storage.path,
            get_attachment_directoryname(
                get_filename(pagepath),
            ),
        )
        self.fullpath = os.path.join(pagepath, filename)
        self.directory = get_attachment_directoryname(
            get_filename(pagepath),
        )
        self.filepath = os.path.join(self.directory, filename)
        self.abspath = os.path.join(storage.path, self.filepath)
        # Guard against path traversal: the resolved attachment path must
        # stay within the storage repository. Without this a crafted filename
        # (or pagepath) such as "../../settings.cfg" would allow reading files
        # outside the wiki repository, e.g. via the DataTable embedding's
        # `src` option.
        storage_root = os.path.realpath(storage.path)
        resolved_abspath = os.path.realpath(self.abspath)
        if (
            os.path.commonpath([storage_root, resolved_abspath])
            != storage_root
        ):
            raise StorageError(
                "Invalid attachment path "
                f"'{os.path.join(pagepath, filename)}': path traversal "
                "outside the repository is not allowed."
            )
        # a pagepath like "", "." or ".md" maps to the repository root,
        # which holds no attachments
        resolved_directory = os.path.realpath(self.absdirectory)
        if resolved_directory == storage_root or (
            resolved_abspath != resolved_directory
            and os.path.dirname(resolved_abspath) == storage_root
        ):
            raise StorageNotFound(
                f"Invalid attachment path '{filename}': attachments at "
                "the repository root are not allowed."
            )
        self.mimetype = guess_mimetype(self.filepath)
        try:
            self.metadata = storage.metadata(
                self.filepath, revision=self.revision
            )
            self.message = self.metadata["message"]
            self._revision = self.metadata["revision"]
            self.author_name = self.metadata["author_name"]
            self.author_email = self.metadata["author_email"]
            self.datetime = self.metadata["datetime"]
        except StorageNotFound:
            self.metadata = None
            self.message = None
            self.author_name = None
            self.author_email = None
            self.datetime = datetime.now(UTC)
            self._revision = None

    def exists(self):
        # storage.exists rejects unsafe paths, e.g. anything in .git
        return storage.exists(self.filepath)

    def get_thumbnail_url(self):
        if self.mimetype is not None and self.mimetype.startswith("image"):
            return (
                url_for(
                    "view",
                    path=self.fullpath,
                )
                + "?thumbnail"
            )
        return None

    def get_url(self):
        if self.revision is None:
            return url_for(
                "view",
                path=self.fullpath,
            )
        else:
            url_for(
                "get_attachment",
                pagepath=self.pagepath,
                filename=self.filename,
                revision=self.revision,
            )

    def get_thumbnail_icon(self):
        if self.mimetype and self.mimetype.startswith("video/"):
            return '<i class="far fa-file-video" style="font-size:48px;"></i>'
        if self.mimetype and self.mimetype in [
            "application/x-bzip",
            "application/x-bzip2",
            "application/zip",
            "application/x-tar",
        ]:
            return (
                '<i class="far fa-file-archive" style="font-size:48px;"></i>'
            )
        if self.mimetype == "application/pdf":
            return '<i class="far fa-file-pdf" style="font-size:48px;"></i>'
        if self.mimetype and self.mimetype.startswith("text"):
            return '<i class="far fa-file-alt" style="font-size:48px;"></i>'
        return '<i class="far fa-file" style="font-size:48px;"></i>'

    @property
    def data(self):
        return {
            "filename": self.filename,
            "filepath": self.filepath,
            "url": self.get_url(),
            "thumbnail_url": self.get_thumbnail_url(),
            "thumbnail_icon": self.get_thumbnail_icon(),
            "filesize": sizeof_fmt(os.stat(self.abspath).st_size),
            "datetime": self.datetime,
            "mimetype": self.mimetype,
            "revision": self._revision,
            "author_name": self.author_name,
            "author_email": self.author_email,
            "message": self.message,
        }

    def __repr__(self):
        return "<Attachment '{}' of '{}'>".format(self.filename, self.pagepath)

    def rename(self, new_filename, message, author):
        if not has_permission("UPLOAD"):
            abort(403)
        toast_message = "Renamed {} to {}".format(self.filename, new_filename)
        new_filepath = os.path.join(self.directory, new_filename)
        if empty(message):
            message = toast_message
        try:
            storage.rename(
                self.filepath, new_filepath, message=message, author=author
            )
        except StorageError:
            toast("Renaming failed", "error")
            return redirect(url_for("attachments", pagepath=self.pagepath))
        toast(toast_message)
        return redirect(
            url_for(
                "edit_attachment",
                pagepath=self.pagepath,
                filename=new_filename,
            )
        )

    def delete(self, message, author):
        if not has_permission("WRITE"):
            abort(403)
        toast_message = "Deleted {}".format(self.filename)
        if empty(message):
            message = toast_message
        try:
            storage.delete(self.filepath, message=message, author=author)
            toast(toast_message)
        except StorageError:
            toast("Deleting failed", "error")
        return redirect(url_for("attachments", pagepath=self.pagepath))

    def edit(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        if not self.exists():
            return abort(404)
        # fetch attachment histoy
        try:
            orig_log = storage.log(self.filepath)
        except StorageNotFound:
            return abort(404)
        # enrich log
        log = []
        for entry in orig_log:
            log.append(entry)
        return render_template(
            "edit_attachment.html",
            title="Edit {}".format(self.filename),
            pagepath=self.pagepath,
            filename=self.filename,
            log=log,
            breadcrumbs=get_breadcrumbs(self.pagepath),
        )

    def get(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        # active document types are downloaded instead of rendered inline
        as_attachment = self.mimetype in ATTACHMENT_FORCE_DOWNLOAD
        if self.revision is None:
            if not storage.exists(self.filepath):
                return abort(404)
            # headers are already set correctly by send_file
            response = make_response(
                send_file(
                    self.abspath,
                    as_attachment=as_attachment,
                    download_name=self.filename,
                )
            )
        else:
            # revision is given
            try:
                content = storage.load(
                    self.filepath, revision=self.revision, mode="rb"
                )
                metadata = storage.metadata(
                    self.filepath, revision=self.revision
                )
            except StorageNotFound:
                abort(404)
            # create buffer
            buffer = BytesIO()
            try:
                buffer.write(content)
            except Exception as e:
                app.error.log(f"Unable to write attachment to buffer: {e}")
                abort(500)
            buffer.seek(0)
            # create response
            response = make_response(
                send_file(
                    buffer,
                    mimetype=self.mimetype,
                    as_attachment=as_attachment,
                    download_name=self.filename,
                )
            )
            # set header, caching, etc
            response.headers["Last-Modified"] = http_date(metadata['datetime'])
            response.headers["Cache-Control"] = "max-age=604800, immutable"
            response.headers["Date"] = http_date(datetime.now(UTC))

        return self._harden_response(response)

    def _harden_response(self, response):
        mimetype = self.mimetype or "application/octet-stream"
        if not mimetype.startswith(ATTACHMENT_CSP_EXEMPT_PREFIXES):
            response.headers["Content-Security-Policy"] = ATTACHMENT_CSP
        return response

    def get_thumbnail(self, size=80, width=None, height=None):
        """
        Generates a thumbnail image.

        Args:
            size (int, optional): The size of the thumbnail (square).  If only size is provided, the thumbnail will be a square of this size. Defaults to 80.
            width (int, optional): The desired width of the thumbnail. If provided, the height will be calculated to preserve aspect ratio. Defaults to None.
            height (int, optional): The desired height of the thumbnail. If provided, the width will be calculated to preserve aspect ratio. Defaults to None.

        Returns:
            A Flask Response object containing the thumbnail image.
        """

        if not has_permission("READ"):
            abort(403)

        if (
            not self.exists()
            or not self.mimetype
            or not self.mimetype.startswith("image")
            or self.metadata is None
        ):
            abort(404)

        # PIL handles raster formats only; SVG is vector and the browser
        # scales it natively, so serve the original file.
        if self.mimetype == "image/svg+xml":
            return self.get()

        # reject non-positive dimensions
        if any(v is not None and v < 1 for v in (size, width, height)):
            abort(400)

        t_start = timer()
        image = PIL.Image.open(BytesIO(storage.load(self.filepath, mode="rb")))
        if width is None and height is None:
            # exif_transpose() loads the image. Large JPEGs can be decoded at a
            # reduced size, thumbnail() keeps the same factor of two for quality
            image.draft(None, (2 * size, 2 * size))
        # browsers rotate photos by their EXIF orientation, which is not part of
        # the thumbnail, so apply it to the image
        PIL.ImageOps.exif_transpose(image, in_place=True)
        # store image information
        aspect_ratio = image.width / image.height
        orig_format = image.format
        # never enlarge the image beyond its original dimensions
        if width is not None:
            width = min(width, image.width)
        if height is not None:
            height = min(height, image.height)
        if width is None and height is None:
            # Only size is set, keep the original behavior
            image.thumbnail(
                (size, size), resample=PIL.Image.Resampling.LANCZOS
            )
        elif width is not None and height is None:
            # Width is set, calculate height to preserve aspect ratio
            new_height = max(1, int(width / aspect_ratio))
            image = image.resize(
                (width, new_height), resample=PIL.Image.Resampling.LANCZOS
            )
            image.format = orig_format
        elif width is None and height is not None:
            # Height is set, calculate width to preserve aspect ratio
            new_width = max(1, int(height * aspect_ratio))
            image = image.resize(
                (new_width, height), resample=PIL.Image.Resampling.LANCZOS
            )
            image.format = orig_format
        else:
            # Both width and height are set, scale to the given values and ignore aspect ratio
            image = image.resize(
                (width, height), resample=PIL.Image.Resampling.LANCZOS
            )
            image.format = orig_format

        # create byteobject
        buffer = BytesIO()
        # store image in byteobject
        image.save(buffer, format=image.format, quality=80)
        buffer.seek(0)
        app.logger.info(
            "Thumbnail generation took {:.3f} seconds.".format(
                timer() - t_start
            )
        )
        # build response
        now_utc = datetime.now(UTC)
        response = make_response(send_file(buffer, mimetype=self.mimetype))
        response.headers["Date"] = http_date(now_utc)
        response.headers["Expires"] = http_date(
            (now_utc + timedelta(hours=1)).astimezone(UTC)
        )
        response.headers["Last-Modified"] = http_date(
            self.datetime.astimezone(UTC)
        )
        return self._harden_response(response)


def _highlight_matches(pattern, text, css_class):
    """Escape text and wrap every match of pattern in a span.

    The matching runs on the unescaped text, so that a search for "&" or "'"
    does not match inside entities like &amp; and &#39;.
    """
    parts = []
    pos = 0
    for m in pattern.finditer(text, timeout=_REGEX_TIMEOUT):
        parts.append(str(html_escape(text[pos : m.start()])))
        parts.append(
            f'<span class="{css_class}">{html_escape(m.group())}</span>'
        )
        pos = m.end()
    parts.append(str(html_escape(text[pos:])))
    return "".join(parts)


class Search:
    def __init__(
        self, query, is_casesensitive=False, is_regexp=False, in_history=False
    ):
        self.query = query
        self.in_history = in_history
        self.is_regexp = is_regexp
        self.is_casesensitive = is_casesensitive
        self.re = None

    def compile(self):
        if empty(self.query):
            return
        if not self.is_regexp:
            self.needle = "(" + regex.escape(self.query) + ")"
        else:
            self.needle = "(" + self.query + ")"
        try:
            # compile regexp
            if self.is_casesensitive:
                self.re = regex.compile(self.needle)
            else:
                self.re = regex.compile(self.needle, regex.IGNORECASE)
            self.rei = regex.compile(self.needle, regex.IGNORECASE)
        except Exception as e:
            toast("Error in search term: {}".format(e), "error")
            return

    def search(self):
        if self.re is None:
            return {}
        # find all markdown files
        t_start = timer()
        files, _ = storage.list()
        md_files = [filename for filename in files if filename.endswith(".md")]
        app.logger.debug(
            f"Search storage.list() and filter took {timer() - t_start:.3f} seconds."
        )
        fn_result = {}
        _regex_timed_out = False

        t_start = timer()
        for fn in md_files:
            # stop after a timeout, so that the timeouts do not add up
            if _regex_timed_out:
                break
            # check if pagename matches
            try:
                mi = self.rei.search(get_pagename(fn), timeout=_REGEX_TIMEOUT)
            except TimeoutError:
                app.logger.warning(f"Search regex timed out on pagename: {fn}")
                _regex_timed_out = True
                mi = None
            if mi is not None:
                fn_result[fn] = [
                    True,
                    get_pagename(
                        fn,
                        full=True,
                    ),
                ]
            # open file, read file
            try:
                haystack = storage.load(fn)
            except StorageError:
                continue
            lastlinematched = False
            for i, line in enumerate(haystack.splitlines()):
                try:
                    m = self.re.search(line, timeout=_REGEX_TIMEOUT)
                except TimeoutError:
                    app.logger.warning(f"Search regex timed out on file: {fn}")
                    _regex_timed_out = True
                    break
                if m:
                    if fn not in fn_result:
                        fn_result[fn] = [False]
                    if lastlinematched or i == 0:
                        fn_result[fn] += [line]
                    else:
                        fn_result[fn] += ["[..]", line]
                    lastlinematched = True
                else:
                    lastlinematched = False
        app.logger.debug(
            f"Search storage.load() and re.search('{self.needle}') took {timer() - t_start:.3f} seconds."
        )
        if self.in_history:
            # TODO
            # use git log -S
            # see https://git-scm.com/docs/git-log#Documentation/git-log.txt--Sltstringgt
            # search through commits to find the one that added the string
            pass

        t_start = timer()
        result = {}
        # simplify result
        for fn, matches in fn_result.items():
            fnmatch = 1 if matches.pop(0) else 0
            # count matches
            n = 0
            for i, line in enumerate(matches):
                # filenames are not casesensitive ...
                if i == 0 and fnmatch == 1:
                    try:
                        n += len(
                            self.rei.findall(line, timeout=_REGEX_TIMEOUT)
                        )
                    except TimeoutError:
                        app.logger.warning(
                            "Search regex timed out on findall (rei)"
                        )
                        _regex_timed_out = True
                else:
                    try:
                        n += len(self.re.findall(line, timeout=_REGEX_TIMEOUT))
                    except TimeoutError:
                        app.logger.warning(
                            "Search regex timed out on findall (re)"
                        )
                        _regex_timed_out = True
            key = [
                fnmatch,
                n,
                fn,
                get_pagepath_for_url(fn),
                # key[4] is rendered with |safe, so escape the pagename
                str(html_escape(get_pagename(fn, full=True))),
            ]
            summary = []
            if fnmatch == 1:
                summary = [matches.pop(0)]
                # overwrite key[4]
                try:
                    key[4] = _highlight_matches(
                        self.rei,
                        get_pagename(fn, full=True),
                        "page-match",
                    )
                except TimeoutError:
                    app.logger.warning("Search regex timed out on rei.sub")
                    _regex_timed_out = True
            front, end = [], []
            while len("".join(front) + "".join(end)) < 200:
                try:
                    front.append(matches.pop(0))
                    end.insert(0, matches.pop(-1))
                except IndexError:
                    break
            parts = []
            for part in front + (["[..]"] if matches else []) + end:
                # collapse consecutive separators
                if part == "[..]" and parts[-1:] == ["[..]"]:
                    continue
                parts.append(part)
            # TODO: check if the number of words have to be limited, too
            match_summary = " ".join(parts)
            summary.append(match_summary)
            # colorize summary
            for i, l in enumerate(summary):
                # filenames are not casesensitive ...
                if i == 0 and fnmatch == 1:
                    summary[i] = None
                else:
                    try:
                        summary[i] = _highlight_matches(
                            self.re, l, "text-match"
                        )
                    except TimeoutError:
                        app.logger.warning("Search regex timed out on re.sub")
                        _regex_timed_out = True
                        summary[i] = str(html_escape(l))
            # store summary with key
            result[tuple(key)] = summary
        app.logger.debug(
            f"Search simplify result took {timer() - t_start:.3f} seconds."
        )
        if _regex_timed_out:
            toast(
                "Search regex timed out. Results may be incomplete.",
                "warning",
            )

        return result

    def render(self):
        if not has_permission("READ"):
            if not current_user.is_authenticated:
                return redirect(url_for("login", next=request.full_path))
            abort(403)
        self.compile()
        result = self.search()
        # sort keys
        keys = sorted(result.keys(), key=lambda x: (-x[0], -x[1], x[2]))
        return render_template(
            "search.html",
            title=(
                "Search '{}'".format(self.query)
                if not empty(self.query)
                else "Search"
            ),
            query=self.query,
            is_regexp=self.is_regexp,
            is_casesensitive=self.is_casesensitive,
            keys=keys,
            result=result,
        )


def _internal_symlink_redirect_allowed():
    # Do not disclose the symlink target to users who cannot read the wiki.
    if not has_permission("READ"):
        return False

    # Historical revisions belong to the alias, not its current target.
    if "revision" in request.values:
        return False

    return True


def get_internal_page_symlink_target(path):
    if not _internal_symlink_redirect_allowed():
        return None

    # Match the filename used by Page(path) before resolving a symlink.
    filename = get_filename(sanitize_pagename(path, handle_md=True))

    if not storage.exists(filename):
        return None

    canonical_filename = storage.canonical_filename(filename)

    if canonical_filename == filename:
        return None

    # Only page symlinks are redirected. Attachments and directories keep
    # their existing behaviour.
    if not canonical_filename.endswith(".md") or storage.isdir(
        canonical_filename
    ):
        return None

    target_pagepath = get_pagename(canonical_filename, full=True)

    # When page names are normalized for storage, only redirect if the URL
    # maps back to the exact canonical filename. Otherwise the redirect could
    # turn a working symlink into a broken page on case-sensitive filesystems.
    if get_filename(target_pagepath) != canonical_filename:
        return None

    return target_pagepath


def _redirect_to_page(target_pagepath, code=302):
    target_url = url_for("view", path=target_pagepath)

    if request.query_string:
        # Preserve the original bytes without decoding possibly invalid UTF-8.
        target_url += "?" + quote_from_bytes(
            request.query_string, safe="%!$&'()*+,/:;=?@"
        )

    return redirect(target_url, code=code)


def _redirect_internal_symlink_target(target_pagepath):
    if target_pagepath is None:
        return None

    return _redirect_to_page(target_pagepath)


def redirect_internal_page_symlink(path):
    return _redirect_internal_symlink_target(
        get_internal_page_symlink_target(path)
    )


def get_internal_directory_symlink_target(path):
    if not _internal_symlink_redirect_allowed():
        return None

    normalized_path = sanitize_pagename(path, handle_md=True)
    if not normalized_path:
        return None

    filename = get_filename(normalized_path)

    # A page at this path takes precedence over a directory, matching
    # AutoRoute's existing page/directory behaviour.
    if storage.exists(filename):
        return None

    directoryname = get_attachment_directoryname(filename)
    if not storage.exists(directoryname) or not storage.isdir(directoryname):
        return None

    canonical_directory = storage.canonical_filename(directoryname)

    # Ordinary directories and allowed external symlinks keep their existing
    # behaviour. Only internal directory symlinks need a canonical redirect.
    if canonical_directory == directoryname or not storage.isdir(
        canonical_directory
    ):
        return None

    target_pagepath = get_pagename(canonical_directory, full=True)

    # Only redirect if Otter's normal URL -> storage mapping reaches the
    # exact canonical directory. Otherwise the redirect could break a working
    # symlink on case-sensitive filesystems.
    normalized_directory = get_attachment_directoryname(
        get_filename(target_pagepath)
    )
    if normalized_directory != canonical_directory:
        return None

    return target_pagepath


def redirect_internal_directory_symlink(path):
    return _redirect_internal_symlink_target(
        get_internal_directory_symlink_target(path)
    )


class AutoRoute:
    def __init__(self, path, values={}):
        self.path = path
        self.values = values
        # split path in path and filename
        *prefix, self.filename = split_path(self.path)
        if len(prefix):
            self.pagepath = join_path(prefix)
        else:
            self.pagepath = ""

        # glue together storage path, the attachment directory of a page
        # reached via the .md suffix has no .md suffix, see #612
        directory = self.pagepath
        if directory.endswith(".md"):
            directory = directory[:-3]
        if app.config["RETAIN_PAGE_NAME_CASE"]:
            self.storage_path = join_path([directory, self.filename])
        else:
            self.storage_path = join_path([directory.lower(), self.filename])

    def __repr__(self):
        return f"<AutoRoute path: {self.path} pagepath: {self.pagepath}, storagepath: {self.storage_path} {storage.exists(self.storage_path)}, filename: {self.filename}>"

    def view(self):
        # check if the path leads to an attachment
        if (
            not empty(self.pagepath)
            and not self.filename.lower().endswith(".md")
            and not storage.isdir(
                self.path
                if app.config["RETAIN_PAGE_NAME_CASE"]
                else self.path.lower()
            )
            and storage.exists(self.storage_path)
        ):
            # create page object to fetch the attachment / thumbnail from there
            p = Page(self.pagepath)
            # is there a thumbnail parameter?
            if 'thumbnail' in self.values:
                thumbnail = int_or_None(self.values.get("thumbnail", 80))
                # handle size parameter
                return p.get_attachment_thumbnail(
                    filename=self.filename, size=thumbnail, revision=None
                )
            # is there a resize parameter?
            size = int_or_None(self.values.get("size", None))
            width = int_or_None(self.values.get("width", None))
            height = int_or_None(self.values.get("height", None))

            if size is not None or width is not None or height is not None:
                return p.get_attachment_thumbnail(
                    filename=self.filename,
                    size=size,
                    revision=None,
                    width=width,
                    height=height,
                )

            # if any of these are set the image should be scaled via the get_attachment_thumbnail function
            # this is an attachment
            return p.get_attachment(self.filename)

        if request.method == "GET":
            symlink_redirect = redirect_internal_page_symlink(self.path)
            if symlink_redirect is not None:
                return symlink_redirect

            symlink_redirect = redirect_internal_directory_symlink(self.path)
            if symlink_redirect is not None:
                return symlink_redirect

        try:
            revision = self.values['revision']
        except KeyError:
            revision = None
        # create page object
        p = Page(self.path, revision=revision)
        # if the pagename is empty because it has been sanitized, redirect to /
        if not empty(self.path) and empty(p.pagepath):
            toast("Invalid pagename.", "error")
            return redirect(url_for("index"))
        # if page md doesn't exist, but the folder exists, show index
        if not storage.exists(p.filename) and storage.exists(
            p.attachment_directoryname
        ):
            pi = PageIndex(p.pagepath)
            return pi.render()
        # default to Page view
        return p.view()
