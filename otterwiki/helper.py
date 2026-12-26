#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

"""
otterwiki.helper

functions used multiple times in the otterwiki that are not as
lightweight as utils.

"""

import os
import re
import json
from collections import namedtuple
from otterwiki.server import app, mail, storage, Preferences, db, app_renderer
from otterwiki.gitstorage import StorageError
from urllib.parse import urlencode
from flask import flash, session
from flask import url_for as flask_url_for
from threading import Thread
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from otterwiki.util import (
    split_path,
    join_path,
    clean_slashes,
    titleSs,
    ttl_lru_cache,
    sha256sum,
    get_header,
    sanitize_dotted_pagepath,
    sanitize_pagename,
)
from otterwiki.models import Cache


def url_for(endpoint, **values):
    """Drop-in replacement for :func:`flask.url_for`.

    The editor is served through the ``view`` route using an ``?edit`` query
    flag instead of a dedicated ``/edit`` path, so the editor keeps the same
    base url as the rendered page. A call to ``url_for("edit", path=...)`` is
    therefore rewritten to the matching ``view`` url with ``?edit`` appended.
    Any remaining values (e.g. ``revision``) are appended as query arguments.
    All other endpoints are passed through to :func:`flask.url_for` unchanged.
    """
    if endpoint != "edit":
        return flask_url_for(endpoint, **values)
    # rewrite the editor endpoint to the view route with an ?edit query flag
    _external = values.pop("_external", False)
    _anchor = values.pop("_anchor", None)
    path = values.pop("path", None)
    url = flask_url_for("view", path=path, _external=_external)
    # 'edit' as a bare query flag, plus any remaining values (e.g. revision)
    query = "edit"
    if values:
        query += "&" + urlencode(values)
    url = "{}?{}".format(url, query)
    if _anchor is not None:
        url = "{}#{}".format(url, _anchor)
    return url


class SerializeError(ValueError):
    pass


# initialize serializer
_serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])


def serialize(str, salt=None):
    return _serializer.dumps(str, salt=salt)


def deserialize(str, salt=None, max_age=86400):
    try:
        return _serializer.loads(str, salt=salt, max_age=max_age)
    except (BadSignature, SignatureExpired) as e:
        raise SerializeError


def toast(message, category=""):
    alert_map = {
        "": "alert-primary",
        "success": "alert-success",
        "warning": "alert-secondary",
        "error": "alert-danger",
        "danger": "alert-danger",
    }
    try:
        halfmoon_category = alert_map[category]
    except KeyError:
        halfmoon_category = alert_map[""]
    return flash(message, halfmoon_category)


def send_async_email(app, msg, raise_on_error=False):
    app.logger.debug("send_async_email()")
    with app.app_context():
        try:
            mail.send(msg)
        except Exception as e:
            app.logger.error("send_async_email(): Exception {}".format(e))
            if raise_on_error:
                raise e


def send_mail(
    subject,
    recipients,
    text_body,
    sender=None,
    html_body=None,
    _async=True,
    raise_on_error=False,
):
    """send_mail

    :param subject:
    :param sender:
    :param recipients:
    :param text_body:
    :param html_body:
    """
    if not type(recipients) is list:
        recipients = list(recipients)
    msg = Message(subject, sender=sender, recipients=recipients)
    msg.body = text_body
    msg.html = html_body
    if not app.config['TESTING'] and _async:
        # send mail asynchronous
        thr = Thread(target=send_async_email, args=[app, msg])
        thr.start()
    else:
        send_async_email(app, msg, raise_on_error)


def health_check():
    # check if storage is readable, the database works and auth is healthy
    msg = []
    # storage check
    if not os.access(storage.path, os.W_OK):
        msg += [f"{storage.path} is not writeable."]
    try:
        storage.log(fail_on_git_error=True, max_count=1)
    except StorageError as e:
        msg += [f"StorageError in {storage.path}: {e}"]
    # db check
    try:
        Preferences.query.all()
    except:
        msg += [f"DB Error: Unable to query Preferences from DB."]
    if len(msg) == 0:
        return True, ["ok"]
    return False, msg


def auto_url(filename, revision=None, _external=False):
    # handle attachments and pages
    arr = split_path(filename)
    if filename.endswith(".md"):
        # page
        return (
            get_pagename(filename, full=True),
            url_for(
                "view",
                path=get_pagepath_for_url(filename),
                revision=revision,
                _external=_external,
            ),
        )
    else:
        # attachment
        pagename, attached_filename = (
            get_pagename(join_path(arr[:-1]), full=True),
            arr[-1],
        )
        return (
            filename,
            url_for(
                'get_attachment',
                pagepath=pagename,
                filename=attached_filename,
                revision=revision,
                _external=_external,
            ),
        )


def get_filename(pagepath):
    '''This is the actual filepath on disk (not via URL) relative to the repository root
    This function will attempt to determine if this is a 'folder' or a 'page'.
    '''

    p = pagepath if app.config["RETAIN_PAGE_NAME_CASE"] else pagepath.lower()
    p = clean_slashes(p)

    if not p.endswith(".md"):
        return "{}.md".format(p)

    return p


def resolve_dotted_pagepath(pagepath):
    '''Return the pagepath, including the .md suffix, if pagepath ends with
    .md and names an existing file with dots in its name. Else None.

    This allows to reach e.g. docs/version1.2.md via /docs/version1.2.md,
    while /docs/version1.2 still resolves to docs/version12.md.
    '''
    dotted = sanitize_dotted_pagepath(pagepath)
    if dotted is None or not storage.exists(get_filename(dotted)):
        return None
    return dotted


def get_filename_for_link(pagepath):
    '''Return the filename of the page that opens for a link to pagepath.

    Some characters can't be part of a page name and are ignored in links,
    so [[Version 1.2]] opens "version 12.md".
    '''
    return get_filename(
        resolve_dotted_pagepath(pagepath)
        or sanitize_pagename(pagepath, handle_md=True)
    )


def get_pagepath_for_url(filename, header=None):
    '''Return the path used in the URL of the page stored in filename.

    Files with dots in the name can only be reached with the .md suffix,
    see resolve_dotted_pagepath().
    '''
    pagepath = get_pagename(filename, full=True, header=header)
    if sanitize_dotted_pagepath(filename) == filename:
        return pagepath + ".md"
    return pagepath


def get_attachment_directoryname(filename):
    filename = (
        filename if app.config["RETAIN_PAGE_NAME_CASE"] else filename.lower()
    )
    if filename[-3:] != ".md":
        raise ValueError
    return filename[:-3]


def get_pagename(filepath, full=False, header=None):
    '''This will derive the page name (displayed on the web page) from the url requested'''
    # remove trailing slashes from filepath
    filepath = filepath.rstrip("/")

    if filepath.endswith(".md"):
        filepath = filepath[:-3]

    arr = split_path(filepath)
    if app.config["RETAIN_PAGE_NAME_CASE"]:
        # When RETAIN_PAGE_NAME_CASE is set the pagename is deduced by just the filename. No magic.
        pass
    else:
        # When RETAIN_PAGE_NAME_CASE is not set, all files are lowercase, so headers can be used to
        # configure a pagename. else default to titleSs
        for i, part in enumerate(arr):
            hint = part
            # if basename use header as hint
            if i == len(arr) - 1 and header is not None:
                hint = header
            if (hint != part and hint.lower() == part.lower()) or (
                hint == part and hint != part.lower()
            ):
                arr[i] = hint
            else:
                arr[i] = titleSs(part)

    if not full:
        # an empty filepath has no pagename
        return arr[-1] if arr else ""
    return "/".join(arr)


def get_pagename_for_title(
    filepath: str, full: bool = False, header: str | None = None
):
    '''this will derive the page name for display purposes (titles, breadcrumbs, etc.) with underscore replacement'''
    pagename = get_pagename(filepath, full=full, header=header)
    parts = pagename.split("/")

    # The first header wins: if it names the page, it is used as the title
    # exactly as written, e.g. "# No clue watson" for no_clue-watson.md.
    basename = split_path(filepath.rstrip("/"))[-1]
    if basename.endswith(".md"):
        basename = basename[:-3]
    header_wins = header is not None and title_key(header) == title_key(
        basename
    )

    replace = ""
    if app.config.get("TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES", False):
        replace += "_"
    if app.config.get("TREAT_HYPHEN_AS_SPACE_FOR_TITLES", False):
        replace += "-"
    for i, part in enumerate(parts):
        if header_wins and header is not None and i == len(parts) - 1:
            parts[i] = header.strip()
            continue
        for c in replace:
            part = part.replace(c, " ")
        parts[i] = part
    return "/".join(parts)


def title_key(name: str) -> str:
    '''Return a key to compare a page header with a filename: lowercase,
    with every run of hyphens, underscores and whitespace as one space.'''
    return re.sub(r"[-_\s]+", " ", name).strip().lower()


def get_pagename_prefixes(filter=[]):
    pagename_prefixes = []

    def _on_disk(path):
        return path if app.config["RETAIN_PAGE_NAME_CASE"] else path.lower()

    if "pagecrumbs" in session:
        for crumb in session["pagecrumbs"][::-1]:
            if len(crumb) == 0 or crumb.lower() == "home":
                continue
            crumb_parent = join_path(split_path(crumb)[:-1])
            if (
                len(crumb_parent) > 0
                and crumb_parent not in pagename_prefixes
                and storage.isdir(_on_disk(crumb_parent))
            ):
                pagename_prefixes.append(crumb_parent)
            if (
                crumb not in pagename_prefixes
                and crumb not in filter
                and (
                    storage.isdir(_on_disk(crumb))
                    or storage.exists(get_filename(crumb))
                )
            ):
                pagename_prefixes.append(crumb)
            if len(pagename_prefixes) > 3:
                break
    return pagename_prefixes


def get_breadcrumbs(pagepath):
    if not pagepath or len(pagepath) < 1:
        return []
    # strip trailing slashes
    pagepath = pagepath.rstrip("/")
    parents = []
    crumbs = []
    # When RETAIN_PAGE_NAME_CASE is set the on-disk name is used as-is and
    # the page header is irrelevant, so skip the extra storage reads.
    resolve_header = not app.config["RETAIN_PAGE_NAME_CASE"]
    for e in split_path(pagepath):
        parents.append(e)
        crumbpath = join_path(parents)
        # Resolve the component's own first header so the breadcrumb uses
        # the same capitalization as the page title/sidebar/index (#516).
        header = None
        if resolve_header:
            try:
                header = get_header(
                    storage.load(get_filename(crumbpath), size=512)
                )
            except StorageError:
                pass
        crumbs.append(
            (
                get_pagename_for_title(e, header=header),
                crumbpath,
            )
        )
    return crumbs


def upsert_pagecrumbs(pagepath):
    """
    adds the given pagepath to the page specific crumbs "pagecrumbs" stored in the session
    """
    if pagepath is None or pagepath == "/":
        return
    if "pagecrumbs" not in session:
        session["pagecrumbs"] = []
    else:
        session["pagecrumbs"] = list(
            filter(
                lambda x: x.lower() != pagepath.lower(), session["pagecrumbs"]
            )
        )

    # add the pagepath to the tail of the list of pagecrumbs
    session["pagecrumbs"] = session["pagecrumbs"][-7:] + [pagepath]
    # flask.session: modifications on mutable structures are not picked up automatically
    session.modified = True


def patchset2urlmap(patchset, rev_b, rev_a=None):
    url_map = {}
    for file in patchset:
        source_file = re.sub('^(a|b)/', '', file.source_file)
        target_file = re.sub('^(a|b)/', '', file.target_file)
        if rev_a is None:
            # import ipdb; ipdb.set_trace()
            try:
                rev_a = storage.get_parent_revision(
                    filename=source_file, revision=rev_b
                )
            except StorageError:
                rev_a = rev_b
        d = {
            'source_file': source_file,
            'target_file': target_file,
            'source_url': (
                auto_url(source_file, revision=rev_a)[1]
                if source_file != "/dev/null"
                else None
            ),
            'target_url': (
                auto_url(target_file, revision=rev_b)[1]
                if target_file != "/dev/null"
                else None
            ),
        }
        url_map[file.path] = namedtuple('UrlData', d.keys())(*d.values())
    return url_map


def update_ftoc_cache(filename, ftoc, mtime=None):
    if mtime is None:
        try:
            mtime = storage.mtime(filename)
        except FileNotFoundError as e:
            app.logger.warning(
                f"{e} while running update_ftoc_cache({filename})"
            )
            return
    hash = sha256sum(f"ftoc://{filename}")
    value = json.dumps({"filename": filename, "ftoc": ftoc})
    # check if key exists in Cache
    c = Cache.query.filter(Cache.key == hash).first()
    if c is None:
        c = Cache()
        c.key = hash
    c.value = value
    c.datetime = mtime
    # and update in the database
    db.session.add(c)
    db.session.commit()


def get_ftoc(filename, mtime=None):
    if mtime is None:
        mtime = storage.mtime(filename)
    hash = sha256sum(f"ftoc://{filename}")
    # check if hash is in the Cache
    result = Cache.query.filter(
        db.and_(Cache.key == hash, Cache.datetime >= mtime)
    ).first()
    if result is not None:
        try:
            value = json.loads(result.value)
            try:
                # check
                if filename == value["filename"]:
                    return value["ftoc"]
            except KeyError:
                pass
        except:
            pass
    try:
        content = storage.load(filename)
    except StorageError:
        return []
    # parse file contents
    _, ftoc, _ = app_renderer.markdown(content)
    update_ftoc_cache(filename, ftoc, mtime)

    return ftoc


@ttl_lru_cache(ttl=300, maxsize=2)
def load_custom_html(filename: str):
    custom_files = os.path.join(
        # respect the environment variable USE_STATIC_PATH if set, e.g. in a docker environment
        os.getenv(
            "USE_STATIC_PATH",
            os.path.join(
                app.root_path,
                'static',
            ),
        ),
        'custom',
    )
    custom_file_path = os.path.join(custom_files, filename)
    try:
        if os.path.exists(custom_file_path):
            with open(custom_file_path, 'r', encoding='utf-8') as f:
                return f.read()

    except Exception as e:
        app.logger.warning(
            f"Failed to load custom HTML file {filename} from {custom_file_path}: {e}"
        )
    return ""


def get_admin_emails():
    """Get email addresses of all admin users."""
    from otterwiki.auth import get_all_user

    admin_emails = []
    try:
        all_users = get_all_user()
        admin_emails = [
            user.email for user in all_users if user.is_admin and user.email
        ]
    except Exception as e:
        app.logger.error(f"Failed to get admin emails: {e}")

    return admin_emails


def send_repository_error_notification(
    operation_type, error_message, remote_url
):
    """
    Send email notification to all admins about repository operation errors.

    :param operation_type: Type of operation (e.g., "Auto Push", "Auto Pull", "Webhook Pull")
    :param error_message: The error message to include
    :param remote_url: The remote URL that failed
    """
    try:
        admin_emails = get_admin_emails()
        if not admin_emails:
            app.logger.warning(
                "No admin emails found for repository error notification"
            )
            return

        subject = f"OtterWiki Repository Error - {operation_type} Failed"

        # Create email body
        body_lines = [
            f"A repository operation has failed in your OtterWiki instance.",
            f"",
            f"Operation: {operation_type}",
            f"Remote URL: {remote_url}",
            f"Error: {error_message}",
            f"",
            f"Please check your repository configuration and git output.",
        ]

        text_body = "\n".join(body_lines)

        send_mail(
            subject=subject,
            recipients=admin_emails,
            text_body=text_body,
            _async=True,
        )

        app.logger.info(
            f"Repository error notification sent to {len(admin_emails)} admin(s) for {operation_type}"
        )

    except Exception as e:
        app.logger.error(f"Failed to send repository error notification: {e}")
