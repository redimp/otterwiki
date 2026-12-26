#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import logging
import os
import re
import subprocess
import sys
from urllib.parse import quote

import pytest
from flask import url_for

from otterwiki import gitstorage
from otterwiki.plugins import hookimpl


@pytest.fixture
def test_client(create_app):
    return create_app.test_client()


def _get_plugin_manager():
    """Get the current plugin_manager, even after module reloads by other
    tests."""
    return sys.modules["otterwiki.plugins"].plugin_manager


class RenameHookRecorder:
    """Test plugin recording the hooks fired while backlinks are rewritten."""

    def __init__(self):
        self.saved = []
        self.renamed = []
        self.repository_changed_calls = []

    @hookimpl
    def page_saved(self, pagepath, content, author, message):
        self.saved.append(
            {
                "pagepath": pagepath,
                "content": content,
                "author": author,
                "message": message,
            }
        )

    @hookimpl
    def page_renamed(self, old_pagepath, new_pagepath, author, message):
        self.renamed.append(
            {"old_pagepath": old_pagepath, "new_pagepath": new_pagepath}
        )

    @hookimpl
    def repository_changed(self, changed_files):
        self.repository_changed_calls.append(list(changed_files))


@pytest.fixture
def hook_recorder():
    recorder = RenameHookRecorder()
    _get_plugin_manager().register(recorder)
    yield recorder
    _get_plugin_manager().unregister(recorder)


def save_shortcut(test_client, pagename, content, commit_message):
    rv = test_client.post(
        "/{}/save".format(pagename),
        data={
            "content": content,
            "commit": commit_message,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200


def rename_shortcut(
    test_client, pagename, new_pagename, update_backlinks=True
):
    data = {
        "new_pagename": new_pagename,
        "message": "",
    }
    # an unchecked checkbox is not submitted by the browser at all
    if update_backlinks:
        data["update_backlinks"] = "1"
    rv = test_client.post(
        "/{}/rename".format(pagename),
        data=data,
        follow_redirects=True,
    )
    assert rv.status_code == 200


def find_link_href(html, text):
    """Return the href of the rendered anchor with the given link text,
    or None if the link was not rendered as an anchor at all."""
    m = re.search(
        r'<a[^>]*href="([^"]*)"[^>]*>{}</a>'.format(re.escape(text)),
        html,
    )
    return m.group(1) if m else None


def _git_show(storage, filename, revision="HEAD"):
    """Return the committed content of ``filename`` at ``revision``."""
    return subprocess.check_output(
        ["git", "-C", storage.path, "show", f"{revision}:{filename}"],
    ).decode()


def _git_status(storage):
    """Return the porcelain status of the storage repository."""
    return subprocess.check_output(
        ["git", "-C", storage.path, "status", "--porcelain"],
    ).decode()


def test_rename_commits_the_rewritten_backlinks(test_client):
    """The rewritten backlinks must be part of the rename commit, not just
    written to the working tree. rename_backlinks() writes the pages with
    storage.update() (working tree only, no ``git add``) and the rename is
    committed with ``no_add=True``, so the rewritten content never makes it
    into git history."""
    storage = test_client.application.storage
    save_shortcut(
        test_client, "CommitTarget", "# CommitTarget\n", "created target"
    )
    save_shortcut(
        test_client,
        "CommitLinker",
        "# CommitLinker\n\n[a link](/CommitTarget)\n",
        "created linker",
    )
    rename_shortcut(test_client, "CommitTarget", "CommitRenamed")

    # the working tree is rewritten ...
    assert "/CommitRenamed" in storage.load("commitlinker.md")
    # ... but the committed version must be rewritten too
    committed = _git_show(storage, "commitlinker.md")
    assert "/CommitRenamed" in committed, (
        "backlink rewrite was not committed: HEAD:commitlinker.md still reads "
        f"{committed!r}"
    )


def test_rename_without_update_backlinks_leaves_links_untouched(test_client):
    """With the 'Update backlinks' checkbox unchecked the field is not
    submitted at all. The rename must still happen, but no other page may be
    touched and no extra commit may show up in the history."""
    storage = test_client.application.storage
    save_shortcut(test_client, "OptOutTarget", "# OptOutTarget\n", "target")
    linker = (
        "# OptOutLinker\n\n"
        "[a link](/OptOutTarget)\n"
        "[[OptOutTarget]]\n"
        "![](/OptOutTarget/otter.png)\n"
    )
    save_shortcut(test_client, "OptOutLinker", linker, "linker")
    log_before = storage.log("optoutlinker.md")

    rename_shortcut(
        test_client, "OptOutTarget", "OptOutRenamed", update_backlinks=False
    )

    # the rename itself happened ...
    assert storage.exists("optoutrenamed.md")
    assert not storage.exists("optouttarget.md")
    # ... the linking page is untouched in the working tree ...
    assert storage.load("optoutlinker.md") == linker
    # ... and in git history, no new commit touched it ...
    assert _git_show(storage, "optoutlinker.md") == linker
    assert len(storage.log("optoutlinker.md")) == len(log_before)
    # ... and nothing is left dangling.
    assert _git_status(storage) == ""


def test_rename_leaves_no_uncommitted_changes(test_client):
    """After a rename with backlink updates the repository must be clean.
    Because the rewritten backlinks are only written to the working tree and
    never staged, they are left dangling as uncommitted modifications."""
    storage = test_client.application.storage
    save_shortcut(
        test_client, "StatusTarget", "# StatusTarget\n", "created target"
    )
    save_shortcut(
        test_client,
        "StatusLinker",
        "# StatusLinker\n\n[a link](/StatusTarget)\n",
        "created linker",
    )
    rename_shortcut(test_client, "StatusTarget", "StatusRenamed")

    status = _git_status(storage)
    assert status == "", (
        "repository left dirty after rename; uncommitted changes:\n" + status
    )


def test_rename_rolls_back_when_backlink_rewrite_fails(
    test_client, monkeypatch
):
    """If any step fails after the rename has been staged, the repository
    must be rolled back to its previous state - neither the staged rename nor
    the partially rewritten backlinks may be left in the working tree."""
    storage = test_client.application.storage
    save_shortcut(
        test_client, "RollbackTarget", "# RollbackTarget\n", "created target"
    )
    save_shortcut(
        test_client,
        "RollbackLinker",
        "# RollbackLinker\n\n[a link](/RollbackTarget)\n",
        "created linker",
    )
    head_before = _git_show(storage, "rollbacktarget.md")

    def boom(*args, **kwargs):
        raise RuntimeError("simulated backlink rewrite failure")

    monkeypatch.setattr("otterwiki.wiki.rename_backlinks", boom)

    # the rename must fail gracefully (handle_rename catches and toasts)
    rv = test_client.post(
        "/RollbackTarget/rename",
        data={
            "new_pagename": "RollbackRenamed",
            "message": "",
            "update_backlinks": "1",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # the repository must be clean ...
    status = _git_status(storage)
    assert status == "", (
        "repository left dirty after failed rename; uncommitted changes:\n"
        + status
    )
    # ... the original page must still exist under its old name ...
    assert storage.exists("rollbacktarget.md")
    assert not storage.exists("rollbackrenamed.md")
    # ... and the backlink must be untouched.
    assert _git_show(storage, "rollbacktarget.md") == head_before


def test_rename_rollback_keeps_unrelated_uncommitted_changes(
    test_client, monkeypatch
):
    """Rolling a failed rename back must only touch the paths that rename
    involved. Uncommitted work elsewhere in the repository - the webhook pull
    thread merging into the working tree, say - must survive."""
    storage = test_client.application.storage
    save_shortcut(
        test_client, "ScopeTarget", "# ScopeTarget\n", "created target"
    )
    save_shortcut(
        test_client,
        "ScopeLinker",
        "# ScopeLinker\n\n[a link](/ScopeTarget)\n",
        "created linker",
    )
    save_shortcut(
        test_client, "Bystander", "# Bystander\n", "created bystander"
    )

    # simulate a concurrent, uncommitted change to an unrelated page: staged
    # in the index and present in the working tree, but not committed
    bystander = "# Bystander\n\nwritten by another thread\n"
    storage.update(filename="bystander.md", content=bystander)
    # and an unrelated untracked file
    untracked = os.path.join(storage.path, "unrelated.md")
    with open(untracked, "w") as f:
        f.write("# Unrelated\n")

    def boom(*args, **kwargs):
        raise RuntimeError("simulated backlink rewrite failure")

    monkeypatch.setattr("otterwiki.wiki.rename_backlinks", boom)

    rename_shortcut(test_client, "ScopeTarget", "ScopeRenamed")

    # the rename was rolled back ...
    assert storage.exists("scopetarget.md")
    assert not storage.exists("scoperenamed.md")
    # ... but the concurrent change survived, in the working tree ...
    assert storage.load("bystander.md") == bystander
    # ... and still staged ...
    assert "M  bystander.md" in _git_status(storage)
    # ... and the untracked file was not swept away either.
    assert os.path.exists(untracked)


def test_rename_logs_but_does_not_mask_a_failed_rollback(
    test_client, monkeypatch, caplog
):
    """If the rollback itself fails it must be logged, but the error that
    caused the rename to fail is what has to reach the caller - otherwise the
    root cause is lost."""
    storage = test_client.application.storage
    save_shortcut(test_client, "MaskTarget", "# MaskTarget\n", "created")

    def boom(*args, **kwargs):
        raise RuntimeError("simulated backlink rewrite failure")

    def rollback_boom(*args, **kwargs):
        raise gitstorage.StorageError("simulated rollback failure")

    monkeypatch.setattr("otterwiki.wiki.rename_backlinks", boom)
    monkeypatch.setattr(storage, "restore", rollback_boom)

    with caplog.at_level(logging.ERROR):
        rename_shortcut(test_client, "MaskTarget", "MaskRenamed")

    messages = caplog.text
    # the rollback failure is reported ...
    assert "simulated rollback failure" in messages
    # ... and the original error still surfaced through handle_rename
    assert "simulated backlink rewrite failure" in messages


def test_rename_updates_percent_encoded_markdown_link(test_client):
    """Markdown links to a page with a space in its name are commonly
    written percent-encoded, e.g. [a link](/Target%20Page). Renaming
    'Target Page' must update these links, too."""
    save_shortcut(
        test_client,
        "Target Page",
        "# Target Page\n",
        "created target",
    )
    save_shortcut(
        test_client,
        "Linker",
        "# Linker\n\n[a link](/Target%20Page)\n",
        "created linker",
    )
    rename_shortcut(test_client, "Target Page", "RenamedTarget")
    # the encoded link to the old name must be gone from the linking page
    content = test_client.application.storage.load("linker.md")
    assert "target%20page" not in content.lower()
    # and the rendered link must resolve to the renamed page
    html = test_client.get("/Linker/view").data.decode()
    href = find_link_href(html, "a link")
    assert href is not None, "link is no longer rendered as an anchor"
    rv = test_client.get(href)
    assert rv.status_code == 200
    assert "Target Page" in rv.data.decode()


def test_rename_to_name_with_space_keeps_link_parseable(test_client):
    """When a page is renamed to a name containing a space, the
    rewritten link destination must not contain a raw space:
    [a link](/New Name) is not parsed as a markdown link."""
    save_shortcut(
        test_client,
        "Source",
        "# Source\n",
        "created source",
    )
    save_shortcut(
        test_client,
        "Linker",
        "# Linker\n\n[a link](/Source)\n",
        "created linker",
    )
    rename_shortcut(test_client, "Source", "New Name")
    # a raw space in the link destination breaks the markdown link
    content = test_client.application.storage.load("linker.md")
    assert "](/New Name)" not in content
    # the rendered link must still be an anchor and resolve to the
    # renamed page
    html = test_client.get("/Linker/view").data.decode()
    href = find_link_href(html, "a link")
    assert href is not None, "link is no longer rendered as an anchor"
    rv = test_client.get(href)
    assert rv.status_code == 200
    assert "Source" in rv.data.decode()


def test_page_saved_hook_fired_for_each_updated_backlink(
    test_client, hook_recorder
):
    """Every page whose backlinks were rewritten must be announced via the
    page_saved hook - and only those, pages left untouched must not fire."""
    save_shortcut(test_client, "HookTarget", "# HookTarget\n", "target")
    save_shortcut(
        test_client,
        "HookLinkerOne",
        "# HookLinkerOne\n\n[a link](/HookTarget)\n",
        "linker one",
    )
    save_shortcut(
        test_client,
        "HookLinkerTwo",
        "# HookLinkerTwo\n\n[[HookTarget]]\n",
        "linker two",
    )
    save_shortcut(
        test_client,
        "HookUnrelated",
        "# HookUnrelated\n\n[elsewhere](/SomewhereElse)\n",
        "unrelated",
    )
    # only the hooks fired by the rename itself are of interest
    hook_recorder.saved.clear()

    rename_shortcut(test_client, "HookTarget", "HookRenamed")

    # page_saved must carry a pagepath, like Page.save() does, not the
    # on-disk filename
    assert {call["pagepath"] for call in hook_recorder.saved} == {
        "Hooklinkerone",
        "Hooklinkertwo",
    }
    by_page = {call["pagepath"]: call for call in hook_recorder.saved}
    # the hook must carry the rewritten content, not the old one
    assert "[a link](/HookRenamed)" in by_page["Hooklinkerone"]["content"]
    assert "[[HookRenamed]]" in by_page["Hooklinkertwo"]["content"]
    # and the commit message of the rename
    assert by_page["Hooklinkerone"]["message"] == (
        "Renamed HookTarget to HookRenamed."
    )
    # the reported pagepath must be usable as one: it has to address the
    # page it belongs to
    for pagepath in by_page:
        rv = test_client.get("/{}/view".format(pagepath))
        assert rv.status_code == 200, f"{pagepath} does not address a page"
    # the rename itself is still announced separately
    assert hook_recorder.renamed == [
        {"old_pagepath": "HookTarget", "new_pagepath": "HookRenamed"}
    ]


def test_page_saved_hook_not_fired_without_update_backlinks(
    test_client, hook_recorder
):
    """With the 'Update backlinks' checkbox unchecked no page is rewritten,
    so no page_saved hook may fire - only page_renamed."""
    save_shortcut(test_client, "QuietTarget", "# QuietTarget\n", "target")
    save_shortcut(
        test_client,
        "QuietLinker",
        "# QuietLinker\n\n[a link](/QuietTarget)\n",
        "linker",
    )
    hook_recorder.saved.clear()

    rename_shortcut(
        test_client, "QuietTarget", "QuietRenamed", update_backlinks=False
    )

    assert hook_recorder.saved == []
    assert len(hook_recorder.renamed) == 1


def test_repository_changed_hook_includes_rewritten_backlinks(
    test_client, hook_recorder
):
    """The rename and the rewritten backlinks land in a single commit, so
    repository_changed must fire once and list all of them together."""
    save_shortcut(test_client, "RepoTarget", "# RepoTarget\n", "target")
    save_shortcut(
        test_client,
        "RepoLinker",
        "# RepoLinker\n\n[a link](/RepoTarget)\n",
        "linker",
    )
    save_shortcut(
        test_client,
        "RepoUnrelated",
        "# RepoUnrelated\n",
        "unrelated",
    )
    hook_recorder.repository_changed_calls.clear()

    rename_shortcut(test_client, "RepoTarget", "RepoRenamed")

    assert len(hook_recorder.repository_changed_calls) == 1, (
        "rename and backlink rewrites must be committed once, got "
        f"{hook_recorder.repository_changed_calls!r}"
    )
    changed_files = hook_recorder.repository_changed_calls[0]
    assert set(changed_files) == {"reporenamed.md", "repolinker.md"}


def test_repository_changed_hook_not_fired_when_rename_rolls_back(
    test_client, hook_recorder, monkeypatch
):
    """A rename that fails is rolled back, so no commit happens and neither
    repository_changed nor page_saved may be announced."""
    save_shortcut(test_client, "FailTarget", "# FailTarget\n", "target")
    save_shortcut(
        test_client,
        "FailLinker",
        "# FailLinker\n\n[a link](/FailTarget)\n",
        "linker",
    )

    def boom(*args, **kwargs):
        raise RuntimeError("simulated backlink rewrite failure")

    monkeypatch.setattr("otterwiki.wiki.rename_backlinks", boom)
    # the two saves above prove the recorder is wired up, so the emptiness
    # asserted below cannot pass vacuously
    assert len(hook_recorder.saved) == 2
    saved_before = len(hook_recorder.saved)
    changes_before = len(hook_recorder.repository_changed_calls)

    rename_shortcut(test_client, "FailTarget", "FailRenamed")

    assert len(hook_recorder.repository_changed_calls) == changes_before
    assert len(hook_recorder.saved) == saved_before
    assert hook_recorder.renamed == []


def test_rename_updates_wikilinks_to_subpages(test_client):
    """Subpages move with their parent, so WikiLinks to them must follow."""
    storage = test_client.application.storage
    save_shortcut(test_client, "Section", "# Section\n", "created parent")
    save_shortcut(test_client, "Section/Child", "# Child\n", "created child")
    save_shortcut(
        test_client,
        "SubLinker",
        "# SubLinker\n\n[[Section/Child]] and [[Child page|Section/Child]]\n",
        "created linker",
    )
    rename_shortcut(test_client, "Section", "Moved")

    content = storage.load("sublinker.md")
    assert "[[Moved/Child]]" in content
    assert "[[Child page|Moved/Child]]" in content


@pytest.mark.parametrize(
    "pagename",
    [
        "Q&A",
        "Don't Panic",
        "Red, Green",
        "C++",
        "Über uns",
        "Docs/Q&A",
        "Notes (2024)",
    ],
)
def test_rename_updates_links_below_page_with_special_characters(
    test_client, pagename
):
    """Links to attachments and subpages must be updated, no matter which
    characters of the page name url_for() or the browser encode."""
    storage = test_client.application.storage
    with test_client.application.test_request_context():
        page_url = url_for("view", path=pagename)
    save_shortcut(test_client, pagename, "# Page\n", "created page")
    save_shortcut(
        test_client,
        "Linker",
        f"![img]({page_url}/a.png)\n[sub]({page_url}/Sub?a=b#c)\n",
        "created linker",
    )
    rename_shortcut(test_client, pagename, "Neuer Name")
    assert storage.load("linker.md", mode="r") == (
        "![img](/Neuer%20Name/a.png)\n[sub](/Neuer%20Name/Sub?a=b#c)\n"
    )


@pytest.mark.parametrize(
    "link, pagename",
    [
        ("Version 1.2", "Version 12"),
        ("What is new?", "What is new"),
        ("Hello World!", "Hello World"),
        ("Docs/Dr. Who", "Docs/Dr Who"),
    ],
)
def test_rename_updates_links_with_characters_dropped_from_pagenames(
    test_client, link, pagename
):
    """Characters like . ? and ! can't be part of a page name, a link with
    them opens the page without them. Such links must follow a rename."""
    storage = test_client.application.storage
    save_shortcut(test_client, pagename, "# Page\n", "created page")
    url = quote(link)
    assert test_client.get(f"/{url}").status_code == 200
    save_shortcut(
        test_client,
        "Linker",
        f"[[{link}]] [[Title|{link}#top]] [[{link}/Sub v1.0]]\n"
        f"[page](/{url}) [sub](/{url}/Sub%20v1.0)\n",
        "created linker",
    )
    rename_shortcut(test_client, pagename, "New Name")
    assert storage.load("linker.md") == (
        "[[New Name]] [[Title|New Name#top]] [[New Name/Sub v1.0]]\n"
        "[page](/New%20Name) [sub](/New%20Name/Sub%20v1.0)\n"
    )


def test_rename_keeps_links_to_existing_page_with_dots(test_client):
    """/version1.2.md opens the file with the dot if there is one, so it is
    not a link to version12. The same goes for its attachments."""
    storage = test_client.application.storage
    for filename in ["version1.2.md", "version1.2/a.txt"]:
        storage.store(
            filename,
            "# Version 1.2\n",
            message="added",
            author=("Test User", "mail@example.org"),
        )
    save_shortcut(test_client, "version12", "# Twelve\n", "created page")
    content = "[[version1.2.md]] [a](/version1.2.md) [b](/version1.2/a.txt)\n"
    save_shortcut(test_client, "Linker", content, "created linker")
    rename_shortcut(test_client, "version12", "Twelve")
    assert storage.load("linker.md") == content
    # without .md, the link opens version12
    dotless = "[[version1.2]] [c](/version1.2)\n"
    save_shortcut(test_client, "Linker", content + dotless, "changed linker")
    rename_shortcut(test_client, "version1.2.md", "One Two")
    assert storage.load("linker.md") == (
        "[[One Two]] [a](/One%20Two) [b](/One%20Two/a.txt)\n" + dotless
    )


def test_rename_does_not_reveal_directories_outside_of_the_repository(
    test_client,
):
    """Whether a link is rewritten must not depend on a directory outside
    of the repository."""
    storage = test_client.application.storage
    save_shortcut(test_client, "outside", "# Page\n", "created page")
    content = "[a](/..%2Foutside/x.png)\n"
    save_shortcut(test_client, "Linker", content, "created linker")
    outside = os.path.join(os.path.dirname(storage.path), "outside")
    os.mkdir(outside)
    try:
        rename_shortcut(test_client, "outside", "New Name")
    finally:
        os.rmdir(outside)
    assert storage.load("linker.md") == "[a](/New%20Name/x.png)\n"
