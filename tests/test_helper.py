#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import pytest
import flask
from datetime import datetime
import otterwiki
import otterwiki.gitstorage


def test_toast(create_app, req_ctx, test_client):
    test_string = "aa bb cc dd"
    from otterwiki.helper import toast

    assert not flask.session.modified
    # test toast
    toast(test_string)
    assert flask.session.modified
    assert list(flask.get_flashed_messages()) == [test_string]


def test_toast_session(create_app, req_ctx, test_client):
    test_string = "aa bb cc dd"
    from otterwiki.helper import toast
    from flask import session

    html = test_client.get("/").data.decode()
    assert "<!DOCTYPE html>" in html
    assert test_string not in html
    # test toast
    toast(test_string)
    assert test_string in [x[1] for x in session["_flashes"]]
    toast(test_string, "non-existing-category")
    assert ("alert-primary", test_string) in session["_flashes"]


def test_serializer(create_app, req_ctx):
    s = "Hello World"
    from otterwiki.helper import serialize, deserialize, SerializeError

    assert s == deserialize(serialize(s))
    # check max_age
    with pytest.raises(SerializeError):
        deserialize(serialize(s), max_age=-1)
    # check salt
    with pytest.raises(SerializeError):
        deserialize(serialize(s), salt=s)


def test_health_check_ok(create_app, req_ctx):
    from otterwiki.helper import health_check

    healthy, messages = health_check()
    assert healthy is True
    assert messages == ["ok"]


def test_health_check_error_storage(create_app, req_ctx, tmpdir):
    from otterwiki.helper import health_check
    from otterwiki.gitstorage import GitStorage

    # update the Storage object with a storage on a not initialized directory
    _working_dir = create_app.storage.repo.git._working_dir
    create_app.storage.repo.git._working_dir = str(
        tmpdir.mkdir("test_health_check_error_storage")
    )

    healthy, messages = health_check()
    assert healthy is False
    assert True in [m.startswith("StorageError") for m in messages]
    # restore _working_dir FIXME: no idea why the pytest fixture doesn't work in scope=session
    create_app.storage.repo.git._working_dir = _working_dir


def test_health_check_error_storage(create_app, req_ctx, tmpdir):
    from otterwiki.helper import health_check
    from otterwiki.gitstorage import GitStorage

    # update the Storage object with a storage on a not initialized directory
    _working_dir = create_app.storage.repo.git._working_dir
    create_app.storage.repo.git._working_dir = str(
        tmpdir.mkdir("test_health_check_error_storage")
    )

    healthy, messages = health_check()
    assert healthy is False
    assert True in [m.startswith("StorageError") for m in messages]
    # restore _working_dir
    create_app.storage.repo.git._working_dir = _working_dir


def test_auto_url(create_app, req_ctx):
    from otterwiki.helper import auto_url

    name, path = auto_url("home.md")
    assert name == "Home"
    assert path == "/Home"
    name, path = auto_url("subspace/example.md")
    assert name == "Subspace/Example"
    assert path == "/Subspace/Example"
    name, path = auto_url("page/example.mp4")
    assert name == "page/example.mp4"
    assert path == "/Page/a/example.mp4"


@pytest.fixture
def create_app_raw_filenames(create_app):
    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    yield create_app
    create_app.config["RETAIN_PAGE_NAME_CASE"] = False


def test_auto_url_raw(create_app_raw_filenames, req_ctx):
    assert req_ctx
    from otterwiki.helper import auto_url

    name, path = auto_url("home.md")
    assert name == "home"
    assert path == "/home"
    name, path = auto_url("subspace/example.md")
    assert name == "subspace/example"
    assert path == "/subspace/example"
    name, path = auto_url("page/example.mp4")
    assert name == "page/example.mp4"
    assert path == "/page/a/example.mp4"


def test_get_filename(create_app, req_ctx):
    from otterwiki.helper import get_filename

    assert get_filename("Home") == "home.md"
    assert get_filename("hOme") == "home.md"
    assert get_filename("Home.md") == "home.md"
    assert get_filename("HOME.MD") == "home.md"


def test_get_filename_raw(create_app_raw_filenames, req_ctx):
    from otterwiki.helper import get_filename

    assert get_filename("Home") == "Home.md"
    assert get_filename("hOme") == "hOme.md"
    assert get_filename("Home.md") == "Home.md"
    assert get_filename("HOME.MD") == "HOME.MD.md"


def test_get_attachment_directoryname(create_app, req_ctx):
    from otterwiki.helper import get_attachment_directoryname

    assert get_attachment_directoryname("Home.md") == "home"
    with pytest.raises(ValueError):
        assert get_attachment_directoryname("Home")
    assert get_attachment_directoryname("Another/Test.md") == "another/test"


def test_get_attachment_directoryname_raw(create_app_raw_filenames, req_ctx):

    from otterwiki.helper import get_attachment_directoryname

    assert get_attachment_directoryname("Home.md") == "Home"
    with pytest.raises(ValueError):
        assert get_attachment_directoryname("Home")
    assert get_attachment_directoryname("Another/Test.md") == "Another/Test"


def test_get_pagename(create_app, req_ctx):
    from otterwiki.helper import get_pagename

    assert "Example" == get_pagename("subspace/example.md")
    assert "Example" == get_pagename("subspace/example")
    assert "Subspace/Example" == get_pagename("subspace/example.md", full=True)
    assert "Subspace/Example" == get_pagename("subspace/example", full=True)
    assert "Example" == get_pagename("example.md")
    assert "Example" == get_pagename("example.md", full=True)
    # updated version which respects upper and lowercase
    assert "ExamplE" == get_pagename("ExamplE")
    assert "Two Words" == get_pagename("two words.md")
    assert "Two Words" == get_pagename("two words")
    assert "Two words" == get_pagename("Two words")
    assert "Two words" == get_pagename("two words", header="Two words")
    # and with subdirectories
    assert "Two words" == get_pagename("subdir/two words", header="Two words")
    assert "Two words" == get_pagename(
        "subdir/two words.md", header="Two words"
    )
    assert "Two words" == get_pagename(
        "subdir1/subdir2/two words.md", header="Two words"
    )
    assert "Two Words" == get_pagename("subdir1/subdir2/two words.md")
    assert "Two Words" == get_pagename("subdir1/subdir2/Two Words")
    assert "Subdir/Two words" == get_pagename("subdir/Two words", full=True)
    assert "Two words/Two words" == get_pagename(
        "Two words/Two words", full=True
    )


def test_title_key():
    from otterwiki.helper import title_key

    assert title_key("Jean-Luc") == "jean luc"
    assert title_key("no_clue-watson") == "no clue watson"
    assert title_key("  A--Page__x  y ") == "a page x y"
    # dots are not separators
    assert title_key("version-1.2") == "version 1.2"


def test_get_pagename_for_title_header_wins(create_app, req_ctx):
    from otterwiki.helper import get_pagename_for_title

    # the header is used exactly as written when the letters match
    assert "Jean-Luc" == get_pagename_for_title(
        "jean-luc.md", header="Jean-Luc"
    )
    assert "Example A" == get_pagename_for_title(
        "example-a.md", header="Example A"
    )
    assert "No clue watson" == get_pagename_for_title(
        "no_clue-watson.md", header="No clue watson"
    )
    assert "a page" == get_pagename_for_title("a--page.md", header=" a page ")
    # no match: the filename is used
    assert "Example-A" == get_pagename_for_title(
        "example-a.md", header="Something else"
    )
    assert "Example-A" == get_pagename_for_title("example-a.md")
    # dots are not separators
    assert "Version-1.2" == get_pagename_for_title(
        "version-1.2.md", header="Version 1 2"
    )
    # with full=True only the basename uses the header
    assert "Sub-Dir/Example A" == get_pagename_for_title(
        "sub-dir/example-a.md", full=True, header="Example A"
    )


def test_get_pagename_for_title_header_wins_underscore(create_app, req_ctx):
    from otterwiki.helper import get_pagename_for_title

    create_app.config["TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES"] = True
    try:
        assert "My Page" == get_pagename_for_title("my_page.md")
        assert "My Page" == get_pagename_for_title("my_page", header="Other")
        # the header wins over the underscore option
        assert "My_Page" == get_pagename_for_title(
            "my_page.md", header="My_Page"
        )
        assert "Sub Dir/My_Page" == get_pagename_for_title(
            "sub_dir/my_page.md", full=True, header="My_Page"
        )
    finally:
        create_app.config["TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES"] = False


def test_get_pagename_for_title_header_wins_retain_case(
    create_app_raw_filenames, req_ctx
):
    from otterwiki.helper import get_pagename_for_title

    assert "Example A" == get_pagename_for_title(
        "example-a.md", header="Example A"
    )
    assert "example-a" == get_pagename_for_title(
        "example-a.md", header="Something else"
    )


def test_frontmatter_title_wins_page_title(test_client):
    from test_otterwiki import save_shortcut

    save_shortcut(
        test_client,
        "frontmatter-page",
        "---\ntitle: Title from frontmatter\n---\n## Intro\n",
        "added",
    )
    rv = test_client.get("/frontmatter-page")
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "<title>Title from frontmatter" in html
    assert 'href="#title-from-frontmatter"' in html


def test_header_wins_page_title(test_client):
    from test_otterwiki import save_shortcut
    from otterwiki.helper import get_breadcrumbs

    save_shortcut(test_client, "Sub-Dir", "# Sub Dir", "added")
    save_shortcut(
        test_client, "Sub-Dir/no_clue-watson", "# No clue watson", "added"
    )
    save_shortcut(test_client, "example-a", "no header", "added")
    rv = test_client.get("/Sub-Dir/no_clue-watson")
    assert rv.status_code == 200
    assert "<title>No clue watson" in rv.data.decode()
    rv = test_client.get("/example-a")
    assert rv.status_code == 200
    assert "<title>Example-A" in rv.data.decode()
    # the page index uses the same titles
    html = test_client.get("/-/index").data.decode()
    assert "No clue watson</a>" in html
    assert "Example-A</a>" in html
    # and so do the breadcrumbs
    assert get_breadcrumbs("sub-dir/no_clue-watson") == [
        ("Sub Dir", "sub-dir"),
        ("No clue watson", "sub-dir/no_clue-watson"),
    ]


def test_get_pagename_for_title_hyphen(create_app, req_ctx):
    from otterwiki.helper import get_pagename_for_title

    # the option is off by default
    assert "A-Page" == get_pagename_for_title("a-page.md")
    create_app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] = True
    try:
        assert "A Page" == get_pagename_for_title("a-page.md")
        assert "A Page" == get_pagename_for_title("a-page", header="Other")
        assert "Sub Dir/A Page" == get_pagename_for_title(
            "sub-dir/a-page.md", full=True
        )
        # underscores stay, unless the underscore option is on, too
        assert "Snake_Case Page" == get_pagename_for_title(
            "snake_case-page.md"
        )
        # the first header wins
        assert "Jean-Luc" == get_pagename_for_title(
            "jean-luc.md", header="Jean-Luc"
        )
        assert "Sub Dir/Jean-Luc" == get_pagename_for_title(
            "sub-dir/jean-luc.md", full=True, header="Jean-Luc"
        )
        create_app.config["TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES"] = True
        assert "Snake Case Page" == get_pagename_for_title(
            "snake_case-page.md"
        )
    finally:
        create_app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] = False
        create_app.config["TREAT_UNDERSCORE_AS_SPACE_FOR_TITLES"] = False


def test_hyphen_page_title(test_client):
    from test_otterwiki import save_shortcut

    app = test_client.application
    app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] = True
    try:
        save_shortcut(test_client, "kebab-case-page", "no header", "added")
        save_shortcut(test_client, "jean-luc", "# Jean-Luc", "added")
        rv = test_client.get("/kebab-case-page")
        assert rv.status_code == 200
        assert "<title>Kebab Case Page" in rv.data.decode()
        rv = test_client.get("/jean-luc")
        assert rv.status_code == 200
        assert "<title>Jean-Luc" in rv.data.decode()
        html = test_client.get("/-/index").data.decode()
        assert "Kebab Case Page</a>" in html
        assert "Jean-Luc</a>" in html
    finally:
        app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] = False


def test_admin_hyphen_preference(admin_client):
    app = admin_client.application
    rv = admin_client.post(
        "/-/admin/content_and_editing",
        data={"treat_hyphen_as_space_for_titles": "True"},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    try:
        assert app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] is True
    finally:
        admin_client.post(
            "/-/admin/content_and_editing",
            data={},
            follow_redirects=True,
        )
    assert app.config["TREAT_HYPHEN_AS_SPACE_FOR_TITLES"] is False


def test_get_breadcrumbs_uses_header(test_client):
    # see issue #516: breadcrumbs must use the page header capitalization,
    # like the page title/sidebar/index do, when RETAIN_PAGE_NAME_CASE is off
    from otterwiki.helper import get_breadcrumbs
    from test_otterwiki import save_shortcut

    save_shortcut(
        test_client,
        "Subdir/HP Color LaserJet MFP M477FDW",
        "# HP Color LaserJet MFP M477FDW",
        "added page",
    )
    save_shortcut(test_client, "Subdir", "# SubDir", "added subdir")

    crumbs = get_breadcrumbs("subdir/hp color laserjet mfp m477fdw")
    assert crumbs == [
        ("SubDir", "subdir"),
        (
            "HP Color LaserJet MFP M477FDW",
            "subdir/hp color laserjet mfp m477fdw",
        ),
    ]

    # a segment without a page falls back to title-case
    assert get_breadcrumbs("no such page") == [
        ("No Such Page", "no such page")
    ]


def test_get_pagename_raw(create_app_raw_filenames, req_ctx):
    assert req_ctx
    assert create_app_raw_filenames

    from otterwiki.helper import get_pagename

    # testing raw page name functionality
    assert "example" == get_pagename("subspace/example.md")
    assert "example" == get_pagename(
        "subspace/example",
    )
    assert "subspace/example" == get_pagename("subspace/example.md", full=True)
    assert "subspace/example" == get_pagename("subspace/example", full=True)
    assert "example" == get_pagename("example.md")
    assert "example" == get_pagename("example.md", full=True)
    # updated version which respects upper and lowercase
    assert "ExamplE" == get_pagename("ExamplE")
    assert "two words" == get_pagename("two words.md")
    assert "Two words" == get_pagename("Two words.md")
    assert "two Words" == get_pagename("two Words.md")
    assert "two words" == get_pagename("two words")
    assert "Two words" == get_pagename("Two words")
    assert "two words" == get_pagename("two words", header="Two words")
    # and with subdirectories
    assert "two words" == get_pagename("subdir/two words", header="Two words")
    assert "two words" == get_pagename(
        "subdir/two words.md", header="Two words"
    )
    assert "Two words" == get_pagename(
        "subdir1/subdir2/Two words.md", header="Two words"
    )
    assert "two words" == get_pagename("subdir1/subdir2/two words.md")
    assert "Two Words" == get_pagename("subdir1/subdir2/Two Words")
    assert "subdir/Two words" == get_pagename("subdir/Two words", full=True)
    assert "Two words/Two words" == get_pagename(
        "Two words/Two words", full=True
    )


def test_get_pagename_prefixes(test_client):
    from otterwiki.helper import get_pagename_prefixes
    from test_otterwiki import save_shortcut

    pages = ["Example", "Random page", "Directory/Content"]

    # Create test pages
    for pagename in pages:
        save_shortcut(
            test_client, pagename, f"# {pagename}", f"added {pagename}"
        )
    # session lives in this block
    with test_client:
        # View test pages
        for pagename in pages:
            rv = test_client.get("/{}".format(pagename))
            assert rv.status_code == 200
        assert sorted(get_pagename_prefixes()) == [
            'Directory',
            'Directory/Content',
            'Example',
            'Random page',
        ]


def test_ftoc_cache(create_app, req_ctx):
    assert create_app
    assert req_ctx
    from otterwiki.helper import get_ftoc, update_ftoc_cache

    mtime = datetime.fromtimestamp(0)
    filename = "ftoc.md"
    ftoc = [
        [0, "Ftoc", 1, "Ftoc", "ftoc"],
        [1, "Header 2", 2, "Header 2", "header-2"],
        [2, "Header 3", 3, "Header 3", "header-3"],
    ]
    update_ftoc_cache(filename=filename, ftoc=ftoc, mtime=mtime)
    assert get_ftoc(filename=filename, mtime=mtime) == ftoc
    # store the file
    assert True == create_app.storage.store(
        filename,
        content="# Header 1\n\n## Header 2",
        author=("John", "john@doe.com"),
        message=f"added {filename}",
    )

    assert [
        (0, 'Header 1', 1, 'Header 1', 'header-1'),
        (1, 'Header 2', 2, 'Header 2', 'header-2'),
    ] == get_ftoc(filename)


def test_url_for_passthrough(create_app, req_ctx):
    from otterwiki.helper import url_for

    # non-edit endpoints are passed through to flask.url_for unchanged
    assert url_for("index") == "/"
    assert url_for("view", path="Example") == "/Example"


def test_url_for_edit_query_flag(create_app, req_ctx):
    from otterwiki.helper import url_for

    # the editor endpoint is rewritten to the view route with an ?edit flag
    assert url_for("edit", path="Example") == "/Example?edit"
    # nested pagepaths are kept intact
    assert url_for("edit", path="Sub/Page") == "/Sub/Page?edit"
    # additional values (e.g. revision) are appended as query arguments
    assert (
        url_for("edit", path="Example", revision="abc123")
        == "/Example?edit&revision=abc123"
    )
    # the _external flag is forwarded to the underlying view url
    url = url_for("edit", path="Example", _external=True)
    assert url.endswith("/Example?edit")
    assert url.startswith("http")
