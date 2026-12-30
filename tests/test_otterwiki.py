#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import pathlib
import re
import time
from io import BytesIO
from flask import url_for
import bs4
import pytest


def _link_by_text(soup, text):
    return soup.find("a", string=text)


def test_html(test_client):
    result = test_client.get("/")
    assert "<!DOCTYPE html>" in result.data.decode()
    assert "<title>" in result.data.decode()
    assert "</html>" in result.data.decode()


def test_healthz(test_client):
    result = test_client.get("/-/healthz")
    assert "ok" in result.data.decode()


@pytest.fixture
def internal_page_symlink(create_app):
    storage = create_app.storage

    storage.store(
        "target/page.md",
        content="# Target\n",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../target/page.md",
        os.path.join(storage.path, "shortcuts/link.md"),
    )

    storage.commit(
        ["shortcuts/link.md"],
        message="Add shortcut",
        author=("Test", "test@example.org"),
    )

    return storage


@pytest.fixture
def internal_directory_symlink(create_app):
    storage = create_app.storage

    storage.store(
        "target/folder/page.md",
        content="# Directory Target\n",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../target/folder",
        os.path.join(storage.path, "shortcuts/folder"),
    )

    return storage


def test_internal_symlinks_empty_revision_do_not_redirect(
    test_client, internal_page_symlink, internal_directory_symlink
):
    for path in ("/Shortcuts/Link", "/Shortcuts/Folder"):
        rv = test_client.get(f"{path}?revision=")

        assert rv.status_code in (200, 404)
        assert rv.headers.get("Location") is None


def test_internal_page_symlink_redirects_to_target(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page"


def test_internal_page_symlink_edit_redirects_to_target(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link?edit")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page?edit"


def test_internal_page_symlink_post_does_not_redirect(
    test_client, internal_page_symlink
):
    rv = test_client.post("/Shortcuts/Link")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_preserves_percent_encoded_query(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link?raw=%FF&encoded=%FF+%20&a=1&a=2")

    assert rv.status_code == 302
    assert rv.headers["Location"] == (
        "/Target/Page?raw=%FF&encoded=%FF+%20&a=1&a=2"
    )


def test_internal_page_symlink_encodes_raw_invalid_query_bytes(test_client):
    from otterwiki.wiki import _redirect_internal_symlink_target

    # Werkzeug parses request.values before routing. The raw-byte case
    # therefore exercises only the redirect helper.
    with test_client.application.test_request_context(
        "/Shortcuts/Link",
        environ_overrides={"QUERY_STRING": "raw=\xff&encoded=%FF+%20&a=1&a=2"},
    ):
        rv = _redirect_internal_symlink_target("Target/Page")

    assert rv.status_code == 302
    assert rv.headers["Location"] == (
        "/Target/Page?raw=%FF&encoded=%FF+%20&a=1&a=2"
    )


def test_internal_page_symlink_revision_is_not_redirected(
    test_client, internal_page_symlink
):
    revision = internal_page_symlink.log("shortcuts/link.md")[0]["revision"]

    rv = test_client.get(f"/Shortcuts/Link?revision={revision}")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_empty_revision_is_not_redirected(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link?revision=")

    assert rv.status_code == 404
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_does_not_leak_target_without_read_permission(
    test_client, create_app, internal_page_symlink, monkeypatch
):
    monkeypatch.setitem(create_app.config, "READ_ACCESS", "REGISTERED")

    rv = test_client.get("/Shortcuts/Link")

    assert rv.status_code == 302
    assert "/-/login" in rv.headers["Location"]
    assert "/Target/Page" not in rv.headers["Location"]


def test_internal_page_symlink_sanitizes_before_redirect(
    test_client, create_app, monkeypatch
):
    monkeypatch.setitem(create_app.config, "RETAIN_PAGE_NAME_CASE", False)
    storage = create_app.storage
    storage.store(
        "foobar.md",
        content="# Ordinary page\n",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "target/page.md",
        content="# Target page\n",
        author=("Test", "test@example.org"),
    )
    os.symlink("target/page.md", os.path.join(storage.path, "foo.bar.md"))

    rv = test_client.get("/Foo.Bar")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None
    assert "Ordinary page" in rv.data.decode()


def test_internal_page_symlink_with_noncanonical_case_is_not_redirected(
    test_client, create_app, monkeypatch
):
    storage = create_app.storage
    monkeypatch.setitem(create_app.config, "RETAIN_PAGE_NAME_CASE", False)

    storage.store(
        "Upper/Page.md",
        content="# Upper Target\n",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../Upper/Page.md",
        os.path.join(storage.path, "shortcuts/case.md"),
    )

    rv = test_client.get("/Shortcuts/Case")

    assert rv.status_code == 200
    assert "Upper Target" in rv.data.decode()


def test_internal_nonpage_symlink_is_not_redirected(test_client, create_app):
    storage = create_app.storage

    storage.store(
        "target/data.txt",
        content="plain target\n",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../target/data.txt",
        os.path.join(storage.path, "shortcuts/file.md"),
    )

    rv = test_client.get("/Shortcuts/File")

    assert rv.status_code == 200
    assert "plain target" in rv.data.decode()


def test_internal_page_symlink_to_directory_is_not_redirected(
    test_client, create_app
):
    storage = create_app.storage

    os.makedirs(os.path.join(storage.path, "target/folder.md"), exist_ok=True)
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../target/folder.md",
        os.path.join(storage.path, "shortcuts/directory.md"),
    )

    rv = test_client.get("/Shortcuts/Directory")

    assert rv.status_code == 404
    assert rv.headers.get("Location") is None


def test_internal_page_in_symlinked_directory_redirects(
    test_client, create_app, monkeypatch
):
    monkeypatch.setitem(create_app.config, "RETAIN_PAGE_NAME_CASE", False)
    storage = create_app.storage
    storage.store(
        "target/page.md",
        content="# Target\n",
        author=("Test", "test@example.org"),
    )
    os.symlink("target", os.path.join(storage.path, "alias"))

    rv = test_client.get("/Alias/Page")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page"


def test_internal_directory_symlink_redirects_to_target(
    test_client, internal_directory_symlink
):
    rv = test_client.get("/Shortcuts/Folder")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Folder"

    rv = test_client.get("/Shortcuts/Folder", follow_redirects=True)

    assert rv.status_code == 200
    assert "/Target/Folder/Page" in rv.data.decode()


def test_internal_directory_symlink_post_does_not_redirect(
    test_client, internal_directory_symlink
):
    rv = test_client.post("/Shortcuts/Folder")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_explicit_view_redirects_to_target(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link/view")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page"


def test_internal_page_symlink_explicit_edit_redirects_to_target(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link/edit")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page?edit"


def test_internal_page_symlink_blame_redirects_to_target(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link/blame")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page/blame"


def test_internal_page_symlink_explicit_view_query_revision_stays_on_alias(
    test_client, internal_page_symlink
):
    revision = internal_page_symlink.log("shortcuts/link.md")[0]["revision"]

    rv = test_client.get(f"/Shortcuts/Link/view?revision={revision}")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_directory_symlink_preserves_query_string(
    test_client, internal_directory_symlink
):
    rv = test_client.get("/Shortcuts/Folder?x=1&x=2")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Folder?x=1&x=2"


def test_internal_directory_symlink_revision_is_not_redirected(
    test_client, internal_directory_symlink
):
    rv = test_client.get("/Shortcuts/Folder?revision=HEAD")

    assert rv.headers.get("Location") is None


def test_internal_directory_symlink_edit_redirects_to_target(
    test_client, internal_directory_symlink
):
    rv = test_client.get("/Shortcuts/Folder?edit")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Folder?edit"


def test_internal_directory_symlink_does_not_leak_target_without_read_permission(
    test_client, create_app, internal_directory_symlink, monkeypatch
):
    monkeypatch.setitem(create_app.config, "READ_ACCESS", "REGISTERED")

    rv = test_client.get("/Shortcuts/Folder")

    assert rv.status_code == 302
    assert "/-/login" in rv.headers["Location"]
    assert "/Target/Folder" not in rv.headers["Location"]


def test_internal_directory_symlink_with_noncanonical_case_is_not_redirected(
    test_client, create_app, monkeypatch
):
    storage = create_app.storage
    monkeypatch.setitem(create_app.config, "RETAIN_PAGE_NAME_CASE", False)

    storage.store(
        "Upper/Folder/page.md",
        content="# Upper Directory Target\n",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../Upper/Folder",
        os.path.join(storage.path, "shortcuts/case"),
    )

    rv = test_client.get("/Shortcuts/Case")

    assert rv.status_code == 200
    assert "Page Index" in rv.data.decode()


def test_internal_directory_symlink_sanitizes_before_redirect(
    test_client, create_app, monkeypatch
):
    monkeypatch.setitem(create_app.config, "RETAIN_PAGE_NAME_CASE", False)
    storage = create_app.storage
    storage.store(
        "foobar.md",
        content="# Ordinary page\n",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "target/folder/page.md",
        content="# Directory target\n",
        author=("Test", "test@example.org"),
    )
    os.symlink("target/folder", os.path.join(storage.path, "foo.bar"))

    rv = test_client.get("/Foo.Bar")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None
    assert "Ordinary page" in rv.data.decode()


def test_internal_directory_symlink_trailing_slash_redirects(
    test_client, internal_directory_symlink
):
    rv = test_client.get("/Shortcuts/Folder/")

    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Folder"


def test_internal_directory_symlink_page_takes_precedence(
    test_client, internal_directory_symlink
):
    internal_directory_symlink.store(
        "shortcuts/folder.md",
        content="# Shadowing Page\n",
        author=("Test", "test@example.org"),
    )

    rv = test_client.get("/Shortcuts/Folder")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None
    assert "Shadowing Page" in rv.data.decode()


@pytest.mark.parametrize("path", ["!", ".", ".md", "///"])
def test_internal_directory_symlink_ignores_empty_sanitized_paths(
    create_app, path
):
    from otterwiki.auth import has_permission
    from otterwiki.wiki import get_internal_directory_symlink_target

    with create_app.test_request_context("/"):
        assert has_permission("READ")
        assert get_internal_directory_symlink_target(path) is None


def test_internal_directory_symlink_external_target_does_not_redirect(
    test_client, create_app, tmp_path
):
    outside_directory = tmp_path / "external"
    outside_directory.mkdir()
    storage = create_app.storage
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        str(outside_directory),
        os.path.join(storage.path, "shortcuts", "external"),
    )

    rv = test_client.get("/Shortcuts/External")

    assert rv.status_code == 404
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_explicit_revision_stays_on_alias(
    test_client, internal_page_symlink
):
    revision = internal_page_symlink.log("shortcuts/link.md")[0]["revision"]

    rv = test_client.get(f"/Shortcuts/Link/view/{revision}")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_history_stays_on_alias(
    test_client, internal_page_symlink
):
    rv = test_client.get("/Shortcuts/Link/history")

    assert rv.status_code == 200
    assert rv.headers.get("Location") is None


def test_internal_page_symlink_rename_renames_alias_only(
    test_client, internal_page_symlink
):
    storage = internal_page_symlink
    old_alias = os.path.join(storage.path, "shortcuts/link.md")
    new_alias = os.path.join(storage.path, "shortcuts/renamed.md")

    rv = test_client.post(
        "/Shortcuts/Link/rename",
        data={
            "new_pagename": "Shortcuts/Renamed",
            "message": "Rename shortcut",
        },
    )

    assert rv.status_code == 302
    assert not os.path.lexists(old_alias)
    assert os.path.islink(new_alias)
    assert os.readlink(new_alias) == "../target/page.md"
    assert storage.exists("target/page.md")


@pytest.mark.parametrize(
    ("new_pagename", "new_filename", "expected_target"),
    [
        ("Moved", "moved.md", "target/page.md"),
        (
            "Archive/Nested/Moved",
            "archive/nested/moved.md",
            "../../target/page.md",
        ),
    ],
)
def test_internal_page_symlink_rename_across_directories_preserves_target(
    test_client,
    internal_page_symlink,
    new_pagename,
    new_filename,
    expected_target,
):
    storage = internal_page_symlink
    old_alias = os.path.join(storage.path, "shortcuts/link.md")
    new_alias = os.path.join(storage.path, new_filename)

    rv = test_client.post(
        "/Shortcuts/Link/rename",
        data={"new_pagename": new_pagename, "message": "Move shortcut"},
    )

    assert rv.status_code == 302
    assert not os.path.lexists(old_alias)
    assert os.path.islink(new_alias)
    assert os.readlink(new_alias) == expected_target
    assert storage.load(new_filename) == "# Target\n"
    assert storage.repo.git.show(f"HEAD:{new_filename}") == expected_target
    assert storage.exists("target/page.md")

    rv = test_client.get(f"/{new_pagename}")
    assert rv.status_code == 302
    assert rv.headers["Location"] == "/Target/Page"


def test_internal_page_symlink_delete_deletes_alias_only(
    test_client, internal_page_symlink
):
    storage = internal_page_symlink
    alias = os.path.join(storage.path, "shortcuts/link.md")

    rv = test_client.post(
        "/Shortcuts/Link/delete",
        data={"message": "Delete shortcut"},
    )

    assert rv.status_code == 302
    assert not os.path.lexists(alias)
    assert storage.exists("target/page.md")


@pytest.mark.parametrize(
    ("path", "filename"),
    [
        ("Target/Page", "target/page.md"),
        ("Shortcuts/Link", "shortcuts/link.md"),
    ],
)
@pytest.mark.parametrize("with_attachment", [False, True])
def test_rename_into_symlinked_directory_outside_repository(
    test_client,
    internal_page_symlink,
    tmp_path,
    path,
    filename,
    with_attachment,
):
    storage = internal_page_symlink
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(str(outside), os.path.join(storage.path, "out"))
    if with_attachment:
        storage.store(
            filename[:-3] + "/file.txt",
            content="attachment\n",
            author=("Test", "test@example.org"),
        )

    rv = test_client.post(
        f"/{path}/rename",
        data={"new_pagename": "Out/Moved", "message": "Move"},
    )

    assert rv.status_code == 200
    assert "Renaming failed" in rv.data.decode()
    assert list(outside.iterdir()) == []
    assert os.path.lexists(os.path.join(storage.path, filename))
    assert storage.load("target/page.md") == "# Target\n"
    assert not storage.repo.is_dirty()


def test_create_form(test_client):
    result = test_client.get("/-/create")
    html = result.data.decode()
    assert "Create Page</h2>" in html
    assert '<form action="/-/create" method="POST"' in html


def test_create_page_sanitized(test_client):
    pagename = "CreateTest?"
    html = test_client.post(
        "/-/create",
        data={
            "pagename": pagename,
        },
        follow_redirects=True,
    ).data.decode()
    assert "Please check the pagename" in html


def test_create_page_in(test_client):
    # create a page in a subdirectory
    subdir = "subdir"
    pagename = f"{subdir}/pagename"
    html = test_client.post(
        f"/{pagename}/save",
        data={
            "content": f"{pagename}\n\nTest test 12345678",
            "commit": "Initial commit",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Test test 12345678" in html

    html = test_client.get("/-/create").data.decode()
    assert f'data-prefix="{pagename}"' in html.lower()
    assert f'data-prefix="{subdir}"' in html.lower()


@pytest.mark.parametrize("url", ["/-/create", "/Home/rename"])
def test_pagename_prefix_buttons_escaped(test_client, url):
    pagename = "X');alert(1);('"
    rv = test_client.post(
        f"/{pagename}/save",
        data={"content": "xss", "commit": "xss"},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    # viewing the page adds it to the pagecrumbs
    assert test_client.get(f"/{pagename}").status_code == 200
    soup = bs4.BeautifulSoup(test_client.get(url).data.decode(), "html.parser")
    buttons = soup.find_all(
        "button",
        onclick=lambda v: v and "toggle_pagename_prefix" in v,
    )
    assert len(buttons) > 0
    # the prefix must never end up in the JavaScript of the handler
    for button in buttons:
        assert "alert" not in button["onclick"]
        assert button["onclick"].endswith(",this.dataset.prefix)")
    assert pagename in [b.get("data-prefix") for b in buttons]


def test_create_page(test_client, req_ctx):
    test_client.application.config["RETAIN_PAGE_NAME_CASE"] = False
    pagename = "createtest"
    html = test_client.post(
        "/-/create",
        data={
            "pagename": pagename,
        },
        follow_redirects=True,
    ).data.decode()
    # check textarea
    assert "<textarea" in html
    assert 'name="content_editor"' in html
    # check the preview and the live preview buttons
    assert 'id="preview_btn"' in html
    assert 'id="split_btn"' in html
    assert 'id="editor_split"' in html
    # test save
    html = test_client.post(
        "/{}/save".format(pagename),
        data={
            "content": "Test test 12345678\n\n**strong**",
            "commit": "Initial commit",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Test test 12345678" in html
    assert "<title>{}".format(pagename.title()) in html
    assert "<p><strong>strong</strong></p>" in html
    # check existing page
    html = test_client.post(
        "/-/create",
        data={
            "pagename": pagename,
        },
        follow_redirects=True,
    ).data.decode()
    assert "exists already" in html


def test_create_page_notlower(test_client, req_ctx):
    pagename = "Create/Test page"
    html = test_client.post(
        "/-/create",
        data={
            "pagename": pagename,
        },
        follow_redirects=True,
    ).data.decode()
    # check textarea
    assert "<textarea" in html
    assert 'name="content_editor"' in html
    # check the preview and the live preview buttons
    assert 'id="preview_btn"' in html
    assert 'id="split_btn"' in html
    assert 'id="editor_split"' in html
    # test save
    html = test_client.post(
        "/{}/save".format(pagename),
        data={
            "content": "Test test 12345678\n\n**strong**",
            "commit": "Initial commit",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Test test 12345678" in html
    assert "<title>Test page" in html
    assert "<p><strong>strong</strong></p>" in html
    # check existing page
    html = test_client.post(
        "/-/create",
        data={
            "pagename": pagename,
        },
        follow_redirects=True,
    ).data.decode()
    assert "exists already" in html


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


def test_pageindex(test_client):
    test_client.application.config["RETAIN_PAGE_NAME_CASE"] = False
    save_shortcut(
        test_client,
        "Random page",
        "# Random page\nrandom text",
        "added random page",
    )
    save_shortcut(
        test_client,
        "Sub directory/Nested Page",
        "# Nested page\n\n## Nested header\n",
        "added nested page",
    )
    html = test_client.get("/-/index").data.decode()
    soup = bs4.BeautifulSoup(html, "html.parser")
    # check capitalizing (from # Random page)
    a = _link_by_text(soup, "Random page")
    assert a is not None
    assert a.get("href") == "/Random page"
    # Test nested page
    a = _link_by_text(soup, "Nested page")
    assert a is not None
    assert a.get("href") == "/Sub Directory/Nested page"
    # and nested header
    a = _link_by_text(soup, "Nested header")
    assert a is not None
    assert a.get("href") == "/Sub%20Directory/Nested%20page#nested-header"
    # check data-index-path attribute
    body = soup.find("body")
    assert body
    data_index_path = body.get("data-index-path", "")
    assert data_index_path == "/"


def test_sanitized_path_redirects_to_index(test_client):
    """/%21 (!) gets sanitized to empty pagepath, should redirect to / with toast."""
    rv = test_client.get("/%21")
    assert rv.status_code == 302
    assert rv.headers["Location"] == "/"
    # follow the redirect and check for the toast message
    rv = test_client.get("/%21", follow_redirects=True)
    assert rv.status_code == 200
    assert "Invalid pagename." in rv.data.decode()


def test_page_save(test_client):
    from otterwiki.server import storage

    pagename = "Save Test"
    content = "*em*\n\n**strong**\n"
    commit_message = "Save test commit message"
    save_shortcut(test_client, pagename, content, commit_message)
    # check file content
    assert content == storage.load("{}.md".format(pagename.lower()))
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    assert "History" in html
    assert commit_message in html


def test_view_source(test_client):
    pagename = "Source Test"
    content = "# src test\n\n**strong text**\n"
    commit_message = "Source test commit message"
    save_shortcut(test_client, pagename, content, commit_message)
    html = test_client.get("/{}/source".format(pagename)).data.decode()
    assert "# src test" in html
    assert "**strong text**" in html
    # test with ?raw
    html = test_client.get("/{}/source?raw".format(pagename)).data.decode()
    assert content in html


def test_view_revision(test_client, req_ctx):
    pagename = "ViewRevisionTest"
    content = ["aaa", "bbb"]
    commit_messages = ["initial commit", "update"]
    # save page
    save_shortcut(test_client, pagename, content[0], commit_messages[0])
    html0 = test_client.get("/{}".format(pagename)).data.decode()
    assert content[0] in html0
    # update page
    save_shortcut(test_client, pagename, content[1], commit_messages[1])
    html1 = test_client.get("/{}".format(pagename)).data.decode()
    assert content[1] in html1
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    # find revisions
    revision = re.findall(
        r"class=\"btn revision-small\">([A-z0-9]+)</a>", html
    )
    assert len(revision) == 2
    # fetch revisions via pageview
    url0 = url_for("pageview", path=pagename, revision=revision[0])
    html0 = test_client.get(url0).data.decode()
    url1 = url_for("pageview", path=pagename, revision=revision[1])
    html1 = test_client.get(url1).data.decode()
    # and check them
    assert revision[0] in html0
    assert revision[1] in html1
    assert content[1] in html0
    assert content[0] in html1
    # fetch revisions via view
    url0 = url_for("view", path=pagename, revision=revision[0])
    html0 = test_client.get(url0).data.decode()
    url1 = url_for("view", path=pagename, revision=revision[1])
    html1 = test_client.get(url1).data.decode()
    # and check them
    assert revision[0] in html0
    assert revision[1] in html1
    assert content[1] in html0
    assert content[0] in html1


def test_view_commit(test_client, req_ctx):
    # check if an invalid commit triggers an 404
    rv = test_client.get(f"/-/commit/xxx")
    assert rv.status_code == 404

    pagename = "ViewCommitTest"
    content = ["aaa initial commit line", "bbb updated commit line"]
    commit_messages = ["initial commit", "update"]
    # save page
    save_shortcut(test_client, pagename, content[0], commit_messages[0])
    html0 = test_client.get("/{}".format(pagename)).data.decode()
    assert content[0] in html0
    # update page
    save_shortcut(test_client, pagename, content[1], commit_messages[1])
    html1 = test_client.get("/{}".format(pagename)).data.decode()
    assert content[1] in html1
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    # find revisions
    revision = re.findall(
        r"class=\"btn revision-small\">([A-z0-9]+)</a>", html
    )
    assert len(revision) == 2
    html = test_client.get(f"/-/commit/{revision[0]}").data.decode()

    assert revision[0] in html
    assert content[0] in html
    assert content[1] in html


def test_default_commit_message(test_client, create_app):
    from time import strftime

    pagename = "DefaultCommitTest"
    content = ["aaa", "bbb"]
    create_app.config["COMMIT_MESSAGE"] = "DISABLED"
    create_app.config["DEFAULT_COMMIT_MESSAGE"] = ""
    save_shortcut(test_client, pagename, content[0], commit_message="")
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    assert "-/-" in html

    # There is a slight race condition that could make this test fail
    # if run at new years eve. If this had happend: Happy New Year!
    create_app.config["DEFAULT_COMMIT_MESSAGE"] = "Updated %P in %Y"
    save_shortcut(test_client, pagename, content[1], commit_message="")
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    assert f"Updated {pagename} in {strftime('%Y')}" in html

    # back to default
    create_app.config["DEFAULT_COMMIT_MESSAGE"] = ""
    create_app.config["COMMIT_MESSAGE"] = "OPTIONAL"


def test_blame_line_separator(test_client):
    pagename = "Blame Line Separator"
    content = "first\u2028line\nsecond line\nthird line"
    save_shortcut(test_client, pagename, content, "initial commit")
    html = test_client.get("/{}/blame".format(pagename)).data.decode()
    # every line of the file is shown completely, in its own row
    for line in content.split("\n"):
        assert line in html


def test_blame_and_history_and_diff(test_client):
    pagename = "Blame Test"
    content = "Blame Test\naaa_aaa_aaa"
    commit_messages = ["initial commit", "update"]
    save_shortcut(test_client, pagename, content, commit_messages[0])
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    assert commit_messages[0] in html
    # check blame
    html = test_client.get("/{}/blame".format(pagename)).data.decode()
    for line in content.splitlines():
        assert line in html
    # update content
    content = "Blame Test\nbbb\nccc\nddd"
    save_shortcut(test_client, pagename, content, commit_messages[1])
    # check history
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    # find revision
    revision = re.findall(
        r"class=\"btn revision-small\">([A-z0-9]+)</a>", html
    )
    assert len(revision) == 2
    for line in commit_messages:
        assert line in html
    # check blame
    html = test_client.get("/{}/blame".format(pagename)).data.decode()
    for line in content.splitlines():
        assert line in html
    assert "aaa_aaa_aaa" not in html
    # fetch diff
    rv = test_client.post(
        "/{}/history".format(pagename),
        data={"rev_a": revision[1], "rev_b": revision[0]},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    html = rv.data.decode()
    assert pagename in html
    assert revision[0] in html
    assert revision[1] in html


def test_diff_shows_revision_metadata(test_client):
    pagename = "Diff Metadata Test"
    save_shortcut(test_client, pagename, "aaa", "first diff message")
    save_shortcut(test_client, pagename, "bbb", "second diff message")
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    revision = re.findall(
        r"class=\"btn revision-small\">([A-z0-9]+)</a>", html
    )
    assert len(revision) == 2
    rv = test_client.get(
        "/{}/diff/{}/{}".format(pagename, revision[1], revision[0])
    )
    assert rv.status_code == 200
    html = rv.data.decode()
    messages = re.findall(
        r"<td class=\"text-wrap diff-revision-message\">([^<]*)</td>", html
    )
    assert messages == ["first diff message", "second diff message"]
    assert html.count("class=\"datetime\"") == 2


def get_history_revisions(test_client, pagename):
    html = test_client.get("/{}/history".format(pagename)).data.decode()
    return re.findall(r"class=\"btn revision-small\">([A-z0-9]+)</a>", html)


def test_history_compare_revisions(test_client):
    pagename = "HistoryCompareTest"
    for i in range(3):
        save_shortcut(test_client, pagename, "line {}".format(i), str(i))
    # newest first
    r = get_history_revisions(test_client, pagename)
    assert len(r) == 3
    url = "/{}/history".format(pagename)
    # same revision twice: no redirect, but a toast
    rv = test_client.post(url, data={"rev_a": r[1], "rev_b": r[1]})
    assert rv.status_code == 200
    assert "Please select two different revisions." in rv.data.decode()
    # only one revision selected
    rv = test_client.post(url, data={"rev_a": r[1]})
    assert rv.status_code == 200
    assert "Please select two revisions to compare." in rv.data.decode()
    # correct order
    rv = test_client.post(url, data={"rev_a": r[2], "rev_b": r[0]})
    assert rv.status_code == 302
    assert rv.location.endswith("/{}/diff/{}/{}".format(pagename, r[2], r[0]))
    # swapped order: the older revision ends up as rev_a
    rv = test_client.post(url, data={"rev_a": r[0], "rev_b": r[2]})
    assert rv.status_code == 302
    assert rv.location.endswith("/{}/diff/{}/{}".format(pagename, r[2], r[0]))
    # plain GET shows no toast
    html = test_client.get(url).data.decode()
    assert "Please select" not in html


def test_diff_previous_and_next_edit(test_client):
    pagename = "DiffNavigationTest"
    for i in range(4):
        save_shortcut(test_client, pagename, "line {}".format(i), str(i))
    # newest first
    r = get_history_revisions(test_client, pagename)
    assert len(r) == 4

    def nav(rev_a, rev_b):
        html = test_client.get(
            "/{}/diff/{}/{}".format(pagename, rev_a, rev_b)
        ).data.decode()
        prev_url = re.findall(
            r"<a class=\"btn\" href=\"([^\"]*)\"><i [^>]*></i> Previous edit",
            html,
        )
        next_url = re.findall(
            r"<a class=\"btn\" href=\"([^\"]*)\">Next edit", html
        )
        return (
            prev_url[0] if prev_url else None,
            next_url[0] if next_url else None,
        )

    url = "/{}/diff/{}/{}".format
    # oldest diff: no previous edit
    assert nav(r[3], r[2]) == (None, url(pagename, r[2], r[1]))
    # middle diff
    assert nav(r[2], r[1]) == (
        url(pagename, r[3], r[2]),
        url(pagename, r[1], r[0]),
    )
    # newest diff: no next edit
    assert nav(r[1], r[0]) == (url(pagename, r[2], r[1]), None)
    # a diff spanning several edits steps out of both ends
    assert nav(r[2], r[0]) == (url(pagename, r[3], r[2]), None)
    # reversed order is treated the same
    assert nav(r[1], r[2]) == (
        url(pagename, r[3], r[2]),
        url(pagename, r[1], r[0]),
    )
    # a diff spanning the whole history shows both buttons disabled
    assert nav(r[3], r[0]) == (None, None)
    html = test_client.get(url(pagename, r[3], r[0])).data.decode()
    assert '<span class="btn disabled" aria-disabled="true"><i' in html
    assert '<span class="btn disabled" aria-disabled="true">Next edit' in html


def test_diff_across_rename(test_client):
    old_pagename, new_pagename = "Diff Rename Old", "Diff Rename New"
    save_shortcut(test_client, old_pagename, "old content", "first")
    save_shortcut(test_client, old_pagename, "changed content", "second")
    test_client.post(
        "/{}/rename".format(old_pagename),
        data={"new_pagename": new_pagename, "message": ""},
        follow_redirects=True,
    )
    save_shortcut(test_client, new_pagename, "newest content", "third")
    r = get_history_revisions(test_client, new_pagename)
    assert len(r) == 4
    # the diff before the rename shows the old filename
    html = test_client.get(
        "/{}/diff/{}/{}".format(new_pagename, r[3], r[2])
    ).data.decode()
    assert "diff rename old.md" in html
    assert "changed content" in html


def test_diff_side_by_side(test_client):
    pagename = "DiffSideBySideTest"
    save_shortcut(test_client, pagename, "# Head\n\nsimple <b>wiki", "1")
    save_shortcut(test_client, pagename, "# Head\n\nsmall <b>wiki", "2")
    r = get_history_revisions(test_client, pagename)
    url = "/{}/diff/{}/{}".format(pagename, r[1], r[0])
    # inline is the default
    html = test_client.get(url).data.decode()
    assert "diff-side-by-side" not in html
    assert 'id="switch-side-by-side" autocomplete="off"\n' in html
    # switch to side by side
    html = test_client.get(url + "?view=side-by-side").data.decode()
    assert '<table class="diff diff-side-by-side' in html
    assert 'id="switch-side-by-side" autocomplete="off" checked' in html
    # markdown is highlighted, changed words are marked
    assert '<span class="gh"># Head</span>' in html
    assert (
        '<span class="diff-word removed">simple</span> &lt;b&gt;wiki' in html
    )
    assert '<span class="diff-word added">small</span> &lt;b&gt;wiki' in html
    # the choice is remembered
    html = test_client.get(url).data.decode()
    assert '<table class="diff diff-side-by-side' in html
    # invalid views are ignored
    html = test_client.get(url + "?view=invalid").data.decode()
    assert '<table class="diff diff-side-by-side' in html
    # switch back to inline
    html = test_client.get(url + "?view=inline").data.decode()
    assert "diff-side-by-side" not in html
    html = test_client.get(url).data.decode()
    assert "diff-side-by-side" not in html


def test_blame_and_history_404(test_client):
    pagename = "Does not exist"
    # check blame
    rv = test_client.get("/{}/blame".format(pagename), follow_redirects=True)
    assert "Page not found" in rv.data.decode()
    assert rv.status_code == 404
    # check history
    rv = test_client.get("/{}/history".format(pagename), follow_redirects=True)
    assert "Page not found" in rv.data.decode()
    assert rv.status_code == 404


def _search_result_snippets(response):
    html = response.data.decode()
    return [
        p.strip()
        for p in re.findall(r'<p>(.*?)</p>', html, re.S)
        if 'class="text-match"' in p
    ]


def test_search_match_summary_keeps_line_order(test_client):
    save_shortcut(
        test_client,
        "Search order",
        "needle one\nneedle two\nneedle three\nomega\n",
        "initial commit",
    )
    rv = test_client.post("/-/search", data={"query": "needle"})
    assert rv.status_code == 200
    assert _search_result_snippets(rv) == [
        '<span class="text-match">needle</span> one '
        '<span class="text-match">needle</span> two '
        '<span class="text-match">needle</span> three'
    ]


def test_search_match_summary_edges_single_and_multiple(test_client):
    save_shortcut(
        test_client,
        "Search edges",
        "alpha first\nplain\nalpha last\n",
        "initial commit",
    )
    save_shortcut(
        test_client,
        "Search single",
        "plain\nonly beta here\nafter\n",
        "initial commit",
    )
    save_shortcut(
        test_client,
        "Search repeated",
        "gamma and gamma\n",
        "initial commit",
    )

    rv = test_client.post("/-/search", data={"query": "alpha"})
    assert _search_result_snippets(rv) == [
        '<span class="text-match">alpha</span> first [..] '
        '<span class="text-match">alpha</span> last'
    ]

    rv = test_client.post("/-/search", data={"query": "beta"})
    assert _search_result_snippets(rv) == [
        '[..] only <span class="text-match">beta</span> here'
    ]

    rv = test_client.post("/-/search", data={"query": "gamma"})
    assert _search_result_snippets(rv) == [
        '<span class="text-match">gamma</span> and '
        '<span class="text-match">gamma</span>'
    ]


def test_search_match_summary_case_whole_word_and_escaping(test_client):
    save_shortcut(
        test_client,
        "Search case",
        "NeEdle exact\nneedle lower\n",
        "initial commit",
    )
    save_shortcut(
        test_client,
        "Search whole word",
        "zuluwork not\nzulu whole\nzulu again\n",
        "initial commit",
    )
    save_shortcut(
        test_client,
        "Search escaped",
        "delta <b> &\n",
        "initial commit",
    )

    rv = test_client.post(
        "/-/search",
        data={"query": "NeEdle", "is_casesensitive": "y"},
    )
    assert _search_result_snippets(rv) == [
        '<span class="text-match">NeEdle</span> exact'
    ]

    rv = test_client.post(
        "/-/search",
        data={"query": r"\bzulu\b", "is_regexp": "y"},
    )
    assert _search_result_snippets(rv) == [
        '[..] <span class="text-match">zulu</span> whole '
        '<span class="text-match">zulu</span> again'
    ]

    rv = test_client.post("/-/search", data={"query": "delta"})
    assert _search_result_snippets(rv) == [
        '<span class="text-match">delta</span> &lt;b&gt; &amp;'
    ]


def test_search_match_summary_omitted_middle_is_separated(test_client):
    lines = ["omega line {:02d} {}".format(i, "x" * 18) for i in range(1, 13)]
    save_shortcut(
        test_client,
        "Search long",
        "\n".join(lines) + "\n",
        "initial commit",
    )

    rv = test_client.post("/-/search", data={"query": "omega"})
    snippets = _search_result_snippets(rv)
    assert len(snippets) == 1
    snippet = snippets[0]
    assert snippet.startswith('<span class="text-match">omega</span> line 01')
    assert ' [..] ' in snippet
    assert '[..] [..]' not in snippet
    assert snippet.index("line 01") < snippet.index("line 02")
    assert snippet.index("line 02") < snippet.index("line 03")
    assert snippet.index("line 03") < snippet.index("line 04")
    assert snippet.index("line 09") < snippet.index("line 10")
    assert snippet.index("line 10") < snippet.index("line 11")
    assert snippet.index("line 11") < snippet.index("line 12")
    assert "line 04line" not in snippet
    assert snippet.index("line 04") < snippet.index("[..]")
    assert snippet.index("[..]") < snippet.index("line 09")


def test_search_match_summary_collapses_separators(test_client):
    # matching lines with gaps in between: every match has its own [..]
    lines = []
    for i in range(1, 13):
        lines += ["omega line {:02d} {}".format(i, "x" * 7), "plain"]
    save_shortcut(
        test_client,
        "Search gaps",
        "\n".join(lines) + "\n",
        "initial commit",
    )

    rv = test_client.post("/-/search", data={"query": "omega"})
    snippets = _search_result_snippets(rv)
    assert len(snippets) == 1
    assert " [..] " in snippets[0]
    assert "[..] [..]" not in snippets[0]


def test_search(test_client):
    # create additional haystacks
    save_shortcut(test_client, "HayStack 0", "Needle 0", "initial commit")
    save_shortcut(test_client, "HayStack 1", "Needle 1", "initial commit")
    save_shortcut(test_client, "Haystack 1a", "NeEdle 1", "initial commit")
    save_shortcut(
        test_client, "Haystack 2", "NeEdle 2\nNeEdle 2", "initial commit"
    )
    # search 1
    rv = test_client.get("/-/search/{}".format("Haystack"))
    assert "Search matched 4 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search 2
    rv = test_client.get("/-/search/{}".format("Needle"))
    assert "Search matched 4 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search 3
    rv = test_client.get("/-/search/{}".format("Needle 1"))
    assert "Search matched 2 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search 4
    rv = test_client.get("/-/search/{}".format("Haystack 1"))
    assert "Search matched 2 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search via post 1
    rv = test_client.post("/-/search", data={"query": "Haystack"})
    assert "Search matched 4 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search via post 2: case sensitive
    rv = test_client.post(
        "/-/search", data={"query": "HayStack", "is_casesensitive": "y"}
    )
    assert "Search matched 4 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search via post 3: case sensitive
    rv = test_client.post(
        "/-/search", data={"query": "NeEdle", "is_casesensitive": "y"}
    )
    assert "Search matched 2 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search via post 4: regex
    rv = test_client.post(
        "/-/search",
        data={"query": "NeEdle", "is_regexp": "y", "is_casesensitive": "y"},
    )
    assert "Search matched 2 pages" in rv.data.decode()
    assert rv.status_code == 200
    # search via post 4: regex
    rv = test_client.post(
        "/-/search", data={"query": "N[eE]+dle", "is_regexp": "y"}
    )
    assert "Search matched 4 pages" in rv.data.decode()
    assert rv.status_code == 200


def test_search_regex_timeout(test_client, monkeypatch):
    import otterwiki.wiki

    monkeypatch.setattr(otterwiki.wiki, "_REGEX_TIMEOUT", 0.5)
    # lines that make (a|aa)+$ backtrack catastrophically
    content = "\n".join(["a" * 35 + "!"] * 4)
    for i in range(4):
        save_shortcut(test_client, f"ReDoS {i}", content, "redos")
    t_start = time.time()
    rv = test_client.post(
        "/-/search", data={"query": "(a|aa)+$", "is_regexp": "y"}
    )
    duration = time.time() - t_start
    assert rv.status_code == 200
    assert "Search regex timed out" in rv.data.decode()
    # the search stops after the first timeout, 16 timeouts take 8 seconds
    assert duration < 3


@pytest.mark.parametrize("retain_case", [True, False])
def test_search_pagename_xss(test_client, retain_case):
    # the pagename in the search results must be escaped
    saved = test_client.application.config["RETAIN_PAGE_NAME_CASE"]
    test_client.application.config["RETAIN_PAGE_NAME_CASE"] = retain_case
    try:
        pagename = "<img src=x onerror=alert(1)>"
        save_shortcut(test_client, pagename, "pocmarker", "xss test")
        # match in the content
        rv = test_client.get("/-/search/pocmarker")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Search matched 1 page" in html
        assert "<img src=x" not in html.lower()
        assert "&lt;img src=x" in html.lower()
        # match in the pagename, the highlight span must survive
        rv = test_client.get("/-/search/onerror")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "<img src=x" not in html.lower()
        assert '<span class="page-match">' in html
    finally:
        test_client.application.config["RETAIN_PAGE_NAME_CASE"] = saved


def test_rename(test_client):
    old_pagename = "RenameTest"
    new_pagename = "RenameTestNew"
    content = "# Rename content\nabc abc abc def def def."
    # create page
    save_shortcut(
        test_client,
        pagename=old_pagename,
        content=content,
        commit_message="initial commit",
    )
    # check content
    rv = test_client.get("/{}/view".format(old_pagename))
    assert rv.status_code == 200
    # check new page doesn't exist
    rv = test_client.get("/{}/view".format(new_pagename))
    assert rv.status_code == 404
    # rename form
    rv = test_client.get("/{}/rename".format(old_pagename))
    assert (
        'form action="/{}/rename" method="POST"'.format(old_pagename)
        in rv.data.decode()
    )
    assert rv.status_code == 200
    # rename page
    rv = test_client.post(
        "/{}/rename".format(old_pagename),
        data={"new_pagename": new_pagename, "message": ""},
        follow_redirects=True,
    )
    # check old page doesn't exist
    rv = test_client.get("/{}/view".format(old_pagename))
    assert rv.status_code == 404
    # check new page exists
    rv = test_client.get("/{}/view".format(new_pagename))
    assert rv.status_code == 200


def test_delete(test_client):
    pagename = "DeleteTest"
    content = "# Delete content\nabc abc abc def def def."
    # create page
    save_shortcut(
        test_client,
        pagename=pagename,
        content=content,
        commit_message="initial commit",
    )
    # check content
    rv = test_client.get("/{}/view".format(pagename))
    assert rv.status_code == 200
    # delete form
    rv = test_client.get("/{}/delete".format(pagename))
    assert rv.status_code == 200
    assert (
        'form action="/{}/delete" method="POST"'.format(pagename)
        in rv.data.decode()
    )
    # delete page
    rv = test_client.post(
        "/{}/delete".format(pagename),
        data={"message": "deleted ..."},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    # check deletion
    rv = test_client.get("/{}/view".format(pagename))
    assert rv.status_code == 404


def test_non_version_control_file(test_client):
    p = test_client.application._otterwiki_tempdir

    filename = "no version file"
    content = 'oh no! no control!'
    with open(os.path.join(p, f'{filename}.md'), 'w') as f:
        f.write(content)

    # first, assert that a file that doesn't exists returns a 404
    response = test_client.get(f"/some crazy file name that doesn't exist")
    assert response.status_code == 404

    # then try that file that was previous created (but not added to version control)
    response = test_client.get(f"/{filename}")
    assert response.status_code == 200
    assert (
        "This page was loaded from the repository but is not added under git version control"
        in response.data.decode()
    )
    assert content in response.data.decode()


def test_move_page(test_client):
    '''test that moving a file works'''
    p = test_client.application._otterwiki_tempdir
    _inner_folder = "a_folder/another_folder/"
    _file_name = "wiki_page"
    _new_file_name = "wiki_page_new"

    pagename = f"{_inner_folder}{_file_name}"
    new_pagename = f"{_inner_folder}{_new_file_name}"

    content = "# My nested file\n\nDid it work?"
    commit = "my commit"

    rv = test_client.post(
        "/{}/save".format(pagename),
        data={
            "content": content,
            "commit": commit,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    rv = test_client.post(
        "/{}/rename".format(pagename),
        data={
            "new_pagename": f"{new_pagename}",
            "message": commit,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    response_text = rv.data.decode().lower()
    if test_client.application.config.get(
        "TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES", False
    ):
        # when underscore replacement is enabled, expect spaces in display text
        expected_display_name = _new_file_name.replace("_", " ")
        assert (
            f'<a href="/{new_pagename}">{expected_display_name}</a>'.lower()
            in response_text
        )
    else:
        # when underscore replacement is disabled, expect original underscores
        assert (
            f'<a href="/{new_pagename}">{_new_file_name}</a>'.lower()
            in response_text
        )


def test_nested_files(test_client):
    test_client.application.config["RETAIN_PAGE_NAME_CASE"] = False
    p = test_client.application._otterwiki_tempdir
    _inner_folder = "a_folder/another_folder/"
    _file_name = "examplepage"
    pagename = f"{_inner_folder}{_file_name}"

    content = "# My nested file\n\nDid it work?"
    commit = "my commit"

    rv = test_client.post(
        "/{}/save".format(pagename),
        data={
            "content": content,
            "commit": commit,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    nested_wiki_file = pathlib.Path(p, pagename + '.md')
    nested_file_exists = nested_wiki_file.exists()
    assert nested_file_exists == True

    # check the page is there
    rv = test_client.get("/{}".format(pagename))
    assert rv.status_code == 200

    # check path with a trailing slash
    rv = test_client.get("/{}/".format(pagename))
    assert rv.status_code == 200

    # check that the parent page returns the page index
    rv = test_client.get("/{}".format(_inner_folder))
    assert rv.status_code == 200
    assert 'Page Index' in rv.data.decode()
    assert _file_name.capitalize() in rv.data.decode()

    # upload an image
    file_name = 'test_image.png'
    _file_path = pathlib.Path(__file__).parent / file_name
    data = dict(
        file=(BytesIO(open(_file_path, 'rb').read()), file_name),
    )
    response = test_client.post(
        "/{}/attachments".format(pagename),
        content_type='multipart/form-data',
        data=data,
        follow_redirects=True,
    )

    # check the image exists
    assert response.status_code == 200
    assert f'{file_name}">{file_name}</a>' in response.data.decode()

    nest_file_location = pathlib.Path(p, pagename, file_name)

    # check it's location on disk
    exists = nest_file_location.exists()
    assert exists == True

    # delete the image
    rv = test_client.post(
        "/{}/delete".format(pagename),
        data={"message": "deleted ...", "recursive": "recursive"},
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # check all locations are deleted
    assert nested_wiki_file.exists() == False
    assert nest_file_location.exists() == False
    rv = test_client.get("/{}".format(pagename))
    assert rv.status_code == 404


def test_blame_issue200_empty_trailing_lines(test_client, create_app):
    # store the file
    pagename = "blametesttrailinglines"
    content = "# Blame Test 1\n\nBlame Test\n\n\n"
    assert True == create_app.storage.store(
        f"{pagename}.md",
        content=content,
        author=("John", "john@doe.com"),
        message=f"added {pagename}",
    )
    # check blame
    rv = test_client.get("/{}/blame".format(pagename))
    assert rv.status_code == 200


def test_meta_og(test_client):
    pagename = "Meta Test"
    content = (
        "# Meta Test\n\n**strong text** with a [link](https://example.com).\n"
    )
    commit_message = "Meta test commit message"
    save_shortcut(test_client, pagename, content, commit_message)
    html = test_client.get("/{}".format(pagename)).data.decode()
    soup = bs4.BeautifulSoup(html, "html.parser")
    assert soup
    title = soup.find("meta", property="og:title")
    assert title
    title = title.get("content", None)
    description = soup.find("meta", property="og:description")
    assert description
    description = description.get("content", None)
    assert title == pagename
    assert description == "strong text with a link."


@pytest.mark.parametrize(
    "pagename, slug",
    [
        ("MyPage", "mypage"),
        ("Sub/My Other Page", "sub/my-other-page"),
        (
            "'Lots' & \"Lots\" \U0001f525 of <Special Chars>",
            "lots-lots-of-special-chars",
        ),
    ],
)
def test_data_pagepath_attribute(test_client, pagename, slug):
    content = "# Data Page Path Test\n\nTesting data-page-path attribute."
    commit_message = "Data page path test commit message"
    save_shortcut(test_client, pagename, content, commit_message)
    html = test_client.get("/{}".format(pagename)).data.decode()
    soup = bs4.BeautifulSoup(html, "html.parser")
    assert soup
    body = soup.find("body")
    assert body
    data_page_path = body.get("data-page-path", "")
    assert data_page_path == slug


def test_data_indexpath_attribute(test_client):
    pagename = "IndexPathTest/Page"
    content = "# Data Index Path Test\n\nTesting data-index-path attribute."
    commit_message = "Data index path test commit message"
    save_shortcut(test_client, pagename, content, commit_message)
    html = test_client.get("/IndexPathTest").data.decode()
    soup = bs4.BeautifulSoup(html, "html.parser")
    assert soup
    body = soup.find("body")
    assert body
    data_index_path = body.get("data-index-path", "")
    assert data_index_path == "indexpathtest"


def _create_broken_utf8_page(storage, pagename="brokenutf8"):
    """Helper: create a page with invalid UTF-8 bytes in the repo."""
    filename = f"{pagename}.md"
    # first create a valid commit so history exists
    storage.store(
        filename,
        "# Valid\n\nValid content.",
        author=("Test", "test@example.org"),
        message=f"added {pagename}",
    )
    # overwrite with broken bytes and commit
    broken_path = os.path.join(storage.path, filename)
    with open(broken_path, "wb") as f:
        f.write(b"# Broken\n\xff\xfe invalid utf8 sequence")
    storage.commit(
        [filename],
        message=f"break {pagename}",
        author=("Test", "test@example.org"),
    )
    # return both revisions
    log = storage.log(filename)
    return log[0]["revision"], log[1]["revision"]


def test_page_view_broken_utf8(test_client, create_app):
    """Viewing a page with broken UTF-8 shows the error in a danger alert."""
    _create_broken_utf8_page(create_app.storage)
    rv = test_client.get("/brokenutf8")
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "Storage error" in html
    assert "could not be decoded as text" in html


def test_page_view_broken_utf8_escapes_filename(test_client, create_app):
    """The filename in the storage error alert is HTML escaped."""
    _create_broken_utf8_page(
        create_app.storage, pagename="poc/<img src=x onerror=alert(1)>"
    )
    rv = test_client.get("/Poc/%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E")
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "Storage error" in html
    assert "could not be decoded as text" in html
    assert "<img src=x onerror=alert(1)>" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_page_view_broken_utf8_revision(test_client, create_app):
    """Viewing a broken UTF-8 page at a specific revision shows the error."""
    broken_rev, valid_rev = _create_broken_utf8_page(create_app.storage)
    # broken revision should show the error
    rv = test_client.get(f"/brokenutf8/view/{broken_rev}")
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "Storage error" in html
    assert "could not be decoded as text" in html
    # valid revision should render fine
    rv = test_client.get(f"/brokenutf8/view/{valid_rev}")
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "Storage error" not in html
    assert "Valid content" in html


def test_page_source_broken_utf8(test_client, create_app):
    """Source view of a page with broken UTF-8 returns 500."""
    _create_broken_utf8_page(create_app.storage)
    rv = test_client.get("/brokenutf8/source")
    assert rv.status_code == 500


def test_page_blame_broken_utf8(test_client, create_app):
    """Blame view of a page with broken UTF-8 returns 500."""
    _create_broken_utf8_page(create_app.storage)
    rv = test_client.get("/brokenutf8/blame")
    assert rv.status_code == 500


def test_search_highlights_text_with_html_special_characters(test_client):
    save_shortcut(
        test_client,
        "Special",
        "Tom & Jerry say x < y and \"quote\" it's",
        "special characters",
    )
    # searching for the character must not match inside the entity
    html = test_client.post("/-/search", data={"query": "&"}).data.decode()
    assert 'Tom <span class="text-match">&amp;</span> Jerry' in html
    assert "&amp;amp;" not in html
    assert '<span class="text-match">&</span>' not in html
    # characters that are escaped were not highlighted at all
    html = test_client.post("/-/search", data={"query": "<"}).data.decode()
    assert 'x <span class="text-match">&lt;</span> y' in html
    html = test_client.post("/-/search", data={"query": "it's"}).data.decode()
    assert '<span class="text-match">it&#39;s</span>' in html
    # a search for the name of an entity doesn't match the entity
    html = test_client.post("/-/search", data={"query": "amp"}).data.decode()
    assert 'class="text-match"' not in html


def test_save_page_too_deep(test_client):
    # a page at the maximum depth is saved and the page tree renders
    path = "/".join(["x"] * 32)
    save_shortcut(test_client, path, "# Deep\n", "deep page")
    assert test_client.get("/{}".format(path)).status_code == 200
    # a deeper page is rejected
    path = "/".join(["y"] * 350)
    rv = test_client.post(
        "/{}/save".format(path),
        data={"content": "# Deep\n", "commit": "deep", "revision": ""},
    )
    assert rv.status_code == 400
    storage_path = test_client.application.storage.path
    assert not os.path.exists(os.path.join(storage_path, "y"))
    for url in ["/", "/Home", "/-/index", "/-/changelog", "/-/create"]:
        assert test_client.get(url).status_code == 200


def test_rename_page_too_deep(test_client):
    save_shortcut(test_client, "RenameDeep", "# Rename\n", "initial")
    new_pagename = "/".join(["y"] * 350)
    rv = test_client.post(
        "/RenameDeep/rename",
        data={"new_pagename": new_pagename, "message": ""},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "The page path is too deep." in rv.data.decode()
    assert test_client.get("/RenameDeep").status_code == 200
    for url in ["/", "/-/index"]:
        assert test_client.get(url).status_code == 200


def test_deeply_nested_page(test_client):
    save_shortcut(test_client, "Nested", ":::a\n" * 400, "nested")
    for url in ["/Nested", "/-/index", "/Home?edit", "/Nested/edit"]:
        assert test_client.get(url).status_code == 200
