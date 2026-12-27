#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:
"""
Tests for redirecting from the former name of a renamed page
(REDIRECT_RENAMED_PAGES), see #503.
"""

import json
import re

import git
import pytest

AUTHOR = ("Test Author", "author@example.org")


def _content(name):
    return f"# {name}\n\n" + "".join(f"{name} line {i}\n" for i in range(9))


def _store(storage, filename, content=None):
    assert storage.store(
        filename,
        content=content or _content(filename),
        author=AUTHOR,
        message=f"added {filename}",
    )


def _rename(storage, old, new):
    storage.rename(old, new, author=AUTHOR)


@pytest.fixture
def storage(create_app):
    return create_app.storage


@pytest.fixture
def redirect_app(app_with_user):
    app_with_user.config["REDIRECT_RENAMED_PAGES"] = True
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_user.config["WRITE_ACCESS"] = "ANONYMOUS"
    return app_with_user


@pytest.fixture
def client(redirect_app):
    return redirect_app.test_client()


#
# finding the renames in the git history
#
def test_storage_rename(storage):
    _store(storage, "a.md")
    assert storage.get_renamed_filename("a.md") is None
    assert storage.get_renamed_filename("never-existed.md") is None
    _rename(storage, "a.md", "sub/b.md")
    # the cached renames are updated
    assert storage.get_renamed_filename("a.md") == "sub/b.md"
    assert storage.get_renamed_filename("sub/b.md") is None
    # follow a page that is renamed again, and rename it back
    _rename(storage, "sub/b.md", "c.md")
    assert storage.get_renamed_filename("a.md") == "c.md"
    assert storage.get_renamed_filename("sub/b.md") == "c.md"
    _rename(storage, "c.md", "a.md")
    assert storage.get_renamed_filename("a.md") is None
    assert storage.get_renamed_filename("sub/b.md") == "a.md"
    assert storage.get_renamed_filename("c.md") == "a.md"


def test_storage_rename_name_is_used_again(storage):
    _store(storage, "a.md")
    _rename(storage, "a.md", "b.md")
    _rename(storage, "b.md", "c.md")
    # a.md still belongs to c.md and not to the new b.md
    _store(storage, "b.md", "something completely different\n")
    assert storage.get_renamed_filename("a.md") == "c.md"
    assert storage.get_renamed_filename("b.md") is None
    # the last thing that happened to b.md is that it was deleted
    storage.delete("b.md", author=AUTHOR)
    assert storage.get_renamed_filename("b.md") is None
    # a new page with the former name is not taken along by the old page
    _store(storage, "a.md", "a new page, not related to the first one\n")
    _rename(storage, "c.md", "d.md")
    assert storage.get_renamed_filename("a.md") is None
    _rename(storage, "a.md", "e.md")
    assert storage.get_renamed_filename("a.md") == "e.md"
    assert storage.get_renamed_filename("c.md") == "d.md"


def test_storage_rename_name_of_a_deleted_page_is_used_again(storage):
    _store(storage, "a.md")
    _rename(storage, "a.md", "b.md")
    storage.delete("b.md", author=AUTHOR)
    # neither the new page nor the page it is renamed to was ever a.md
    _store(storage, "b.md", "something completely different\n")
    assert storage.get_renamed_filename("a.md") is None
    _rename(storage, "b.md", "c.md")
    assert storage.get_renamed_filename("a.md") is None
    assert storage.get_renamed_filename("b.md") == "c.md"


def test_storage_rename_empty_pages(storage):
    author = git.Actor(*AUTHOR)
    tree = storage.repo.working_tree_dir
    open(f"{tree}/a.md", "w").close()
    storage.repo.index.add(["a.md"])
    storage.repo.index.commit("added an empty page", author=author)
    storage.repo.index.remove(["a.md"], working_tree=True)
    open(f"{tree}/b.md", "w").close()
    storage.repo.index.add(["b.md"])
    storage.repo.index.commit("another empty page", author=author)
    assert storage.get_renamed_filename("a.md") is None


def test_storage_rename_special_filenames(storage):
    _store(storage, "größe & \"maß\".md")
    _rename(storage, "größe & \"maß\".md", "日本語/new name.md")
    assert (
        storage.get_renamed_filename("größe & \"maß\".md")
        == "日本語/new name.md"
    )


def test_storage_rename_empty_repository(tmpdir):
    from otterwiki.gitstorage import GitStorage

    empty_storage = GitStorage(path=str(tmpdir), initialize=True)
    assert empty_storage.get_renamed_filename("a.md") is None


def test_storage_rename_ignores_git_config(storage):
    with storage.repo.config_writer() as config:
        config.set_value("diff", "renames", "false")
    _store(storage, "a.md")
    _rename(storage, "a.md", "b.md")
    assert storage.get_renamed_filename("a.md") == "b.md"


@pytest.mark.parametrize("wiki_is_first_parent", [True, False])
def test_storage_rename_merged(storage, tmpdir, wiki_is_first_parent):
    """A page renamed in a clone, while the wiki has changed, too."""
    _store(storage, "a.md")
    _store(storage, "x.md")
    clone = git.Repo.clone_from(storage.path, str(tmpdir.join("clone")))
    author = git.Actor(*AUTHOR)
    clone.git.mv("a.md", "b.md")
    clone.index.commit("renamed in the clone", author=author)
    clone.git.mv("b.md", "c.md")
    clone.index.commit("renamed again", author=author)
    _rename(storage, "x.md", "y.md")
    assert storage.get_renamed_filename("a.md") is None

    environment = {
        "GIT_AUTHOR_NAME": AUTHOR[0],
        "GIT_AUTHOR_EMAIL": AUTHOR[1],
        "GIT_COMMITTER_NAME": AUTHOR[0],
        "GIT_COMMITTER_EMAIL": AUTHOR[1],
    }
    into, other = (
        (storage.repo, clone)
        if wiki_is_first_parent
        else (clone, storage.repo)
    )
    into.git.fetch(other.working_dir, "HEAD")
    into.git.merge("--no-ff", "--no-edit", "FETCH_HEAD", env=environment)
    if not wiki_is_first_parent:
        # like a push into the wiki
        storage.repo.git.fetch(clone.working_dir, "HEAD")
        storage.repo.git.reset("--hard", "FETCH_HEAD")

    assert storage.get_renamed_filename("a.md") == "c.md"
    assert storage.get_renamed_filename("x.md") == "y.md"


#
# redirects
#
def test_disabled_by_default(app_with_user, test_client, storage):
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    _store(storage, "old.md")
    _rename(storage, "old.md", "new.md")
    rv = test_client.get("/Old")
    assert rv.status_code == 404
    assert "/Old?edit" in rv.data.decode()


def test_redirect(client):
    for path in ["Old/Page", "Old/Page/Sub"]:
        client.post(
            f"/{path}/save", data={"content": _content(path), "commit": path}
        )
    rv = client.post(
        "/Old/Page/rename", data={"new_pagename": "New/Place", "message": ""}
    )
    assert rv.status_code == 302

    for path in ["/Old/Page", "/Old/Page/", "/old/page", "/Old/Page/view"]:
        rv = client.get(path)
        assert rv.status_code == 301, path
        assert rv.headers["Location"] == "/New/Place"
        # a browser must not remember the redirect
        assert rv.headers["Cache-Control"] == "no-cache"
    assert client.head("/Old/Page").status_code == 301
    # pages below the renamed page
    assert client.get("/Old/Page/Sub").headers["Location"] == "/New/Place/Sub"


def test_message_links_to_the_former_name(client, storage):
    _store(storage, "q&a <b>.md")
    _rename(storage, "q&a <b>.md", "questions.md")
    rv = client.get("/Q&A <b>", follow_redirects=True)
    assert rv.status_code == 200
    assert rv.request.path == "/Questions"
    # the message is passed to the script that displays it as a json string
    messages = re.findall(r'content: (".*?"),', rv.data.decode())
    assert [json.loads(message) for message in messages] == [
        'This page was renamed. You have been redirected from '
        '<a href="/Q&amp;A%20%3Cb%3E?redirect=no" class="alert-link">'
        'Q&amp;A &lt;b&gt;</a>.'
    ]
    # and is displayed once
    html = client.get("/Questions").data.decode()
    assert "You have been redirected from" not in html

    # the link does not redirect, but offers to create the page
    rv = client.get("/Q&A <b>?redirect=no")
    assert rv.status_code == 404
    assert "?edit" in rv.data.decode()


def test_former_name_can_be_used_again(client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "new.md")
    assert client.get("/Old").status_code == 301
    # the editor for the new page opens and the new page is displayed
    assert client.get("/Old?edit").status_code == 200
    client.post(
        "/Old/save", data={"content": "Brand new page.", "commit": "new"}
    )
    rv = client.get("/Old")
    assert rv.status_code == 200
    assert "Brand new page." in rv.data.decode()


def test_renamed_page_was_deleted(client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "new.md")
    storage.delete("new.md", author=AUTHOR)
    assert client.get("/Old").status_code == 404


def test_revision_is_not_redirected(client, storage):
    _store(storage, "old.md")
    revision = storage.metadata("old.md")["revision"]
    _rename(storage, "old.md", "new.md")
    # the page as it was before it was renamed
    rv = client.get(f"/Old?revision={revision}")
    assert rv.status_code == 200
    assert "old.md line 3" in rv.data.decode()
    assert client.get("/Old/view/abcdef").status_code == 404


def test_only_get_is_redirected(client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "new.md")
    assert client.post("/Old").status_code == 404


def test_query_string_is_kept(client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "new.md")
    rv = client.get("/Old?a=1&b=%ff")
    assert rv.headers["Location"] == "/New?a=1&b=%ff"


def test_target_is_not_disclosed(redirect_app, client, storage):
    redirect_app.config["READ_ACCESS"] = "REGISTERED"
    _store(storage, "old.md")
    _rename(storage, "old.md", "secret.md")
    rv = client.get("/Old")
    assert rv.status_code == 302
    assert rv.headers["Location"].startswith("/-/login")
    assert "secret" not in rv.data.decode().lower()


def test_retain_page_name_case(redirect_app, client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "Upper/New.md")
    # /Upper/New opens upper/new.md, which does not exist
    assert client.get("/Old").status_code == 404
    redirect_app.config["RETAIN_PAGE_NAME_CASE"] = True
    assert client.get("/old").headers["Location"] == "/Upper/New"


def test_no_redirect_to_the_same_url(redirect_app, client, storage):
    redirect_app.config["RETAIN_PAGE_NAME_CASE"] = True
    for name in ["x", "ä b"]:
        _store(storage, f"{name}.md")
        _rename(storage, f"{name}.md", f"{name}/view.md")
        # opens the page x and not the page x/view
        assert client.get(f"/{name}/view").status_code == 404


def test_target_with_dots(client, storage):
    _store(storage, "old.md")
    _rename(storage, "old.md", "version1.2.md")
    rv = client.get("/Old", follow_redirects=True)
    assert rv.status_code == 200
    assert "old.md line 3" in rv.data.decode()


def test_renamed_home_page(client, storage):
    _rename(storage, "home.md", "welcome.md")
    rv = client.get("/")
    assert rv.status_code == 301
    assert rv.headers["Location"] == "/Welcome"


#
# configuration
#
def test_preference(app_with_user, admin_client):
    def save(**kwargs):
        rv = admin_client.post(
            "/-/admin",
            data={
                "site_name": "TEST WIKI",
                "update_preferences": "true",
                **kwargs,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        return rv.data.decode().split('id="redirect_renamed_pages"')[0][-60:]

    assert "checked" in save(redirect_renamed_pages="True")
    assert app_with_user.config["REDIRECT_RENAMED_PAGES"] is True
    assert "checked" not in save()
    assert app_with_user.config["REDIRECT_RENAMED_PAGES"] is False
