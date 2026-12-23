#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import json
import os

from bs4 import BeautifulSoup


def get_sidebar_shortcuts(test_client):
    """
    Helper function to get all links from the sidebar and the dropdown menu.
    """
    rv = test_client.get("/")
    assert rv.status_code == 200
    soup = BeautifulSoup(rv.data.decode(), "html.parser")
    sidebar_menu = soup.find_all("div", class_="sidebar-menu")
    assert len(sidebar_menu) == 1
    sidebar_shortcuts = sidebar_menu[0].find_all(
        "a", class_="sidebar-link-with-icon"
    )
    sidebar_shortcuts = [
        (x.text.strip(), x["href"]) for x in sidebar_shortcuts
    ]

    dropdown_menu = soup.find_all("div", class_="dropdown-menu")
    assert len(dropdown_menu) == 1
    dropdown_shortcuts = dropdown_menu[0].find_all(
        "a", class_="dropdown-item-with-icon"
    )
    dropdown_shortcuts = [
        (x.text.strip(), x["href"]) for x in dropdown_shortcuts
    ]

    return sidebar_shortcuts, dropdown_shortcuts


def test_sidebar_shortcuts(create_app, test_client):
    # test the default settings
    create_app.config["SIDEBAR_SHORTCUTS"] = "home pageindex createpage"
    sidebar_shortcuts, dropdown_shortcuts = get_sidebar_shortcuts(test_client)
    assert ('Home', '/') in sidebar_shortcuts
    assert ('A - Z', '/-/index') in sidebar_shortcuts
    assert ('Create page', '/-/create') in sidebar_shortcuts
    assert ("Changelog", "/-/changelog") not in sidebar_shortcuts

    assert ('Home', '/') not in dropdown_shortcuts
    assert ('A - Z', '/-/index') not in dropdown_shortcuts
    assert ('Create page', '/-/create') not in dropdown_shortcuts
    assert ("Changelog", "/-/changelog") in dropdown_shortcuts

    # change preferences
    create_app.config["SIDEBAR_SHORTCUTS"] = "changelog"
    assert ("Changelog", "/-/changelog") not in sidebar_shortcuts


def test_sidebar_shortcuts_empty(create_app, test_client):
    create_app.config["SIDEBAR_SHORTCUTS"] = ""
    sidebar_shortcuts, dropdown_shortcuts = get_sidebar_shortcuts(test_client)

    assert ('Home', '/') not in sidebar_shortcuts
    assert ('A - Z', '/-/index') not in sidebar_shortcuts
    assert ('Create page', '/-/create') not in sidebar_shortcuts
    assert ("Changelog", "/-/changelog") not in sidebar_shortcuts

    assert ('A - Z', '/-/index') in dropdown_shortcuts
    assert ('Create page', '/-/create') in dropdown_shortcuts
    assert ("Changelog", "/-/changelog") in dropdown_shortcuts


def get_sidebar_menu(test_client):
    """
    Helper function to get all elements in the custom menu including links and separators
    """
    rv = test_client.get("/")
    assert rv.status_code == 200
    soup = BeautifulSoup(rv.data.decode(), "html.parser")
    sidebar_custom_menu = soup.find("div", id="custom-menu")
    if sidebar_custom_menu is None:
        return None

    menu_items = []
    ul = sidebar_custom_menu.find("ul")
    if ul:
        for li in ul.find_all("li"):
            if li.find("hr"):
                menu_items.append({"type": "separator"})
            elif li.find("a"):
                a = li.find("a")
                menu_items.append(
                    {
                        "type": "link",
                        "text": a.text.strip(),
                        "href": a["href"],
                        "html": str(a),
                    }
                )

    # for backward compatibility, also return just the links in the old format
    sidebar_custom_links = [
        (item["text"], item["href"])
        for item in menu_items
        if item["type"] == "link"
    ]

    return {"items": menu_items, "links": sidebar_custom_links}


def test_sidebar_custom_menu(create_app, test_client, req_ctx):
    from otterwiki.sidebar import SidebarMenu

    create_app.config["SIDEBAR_CUSTOM_MENU"] = ""
    assert SidebarMenu().config == []
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is None

    create_app.config["SIDEBAR_CUSTOM_MENU"] = "[]"
    assert [] == SidebarMenu().config
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is None

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "Home", "title": ""}]"""
    )
    assert [{'link': 'Home', 'title': '', 'icon': ''}] == SidebarMenu().config
    menu_data = get_sidebar_menu(test_client)
    assert menu_data
    assert ('Home', '/Home') in menu_data["links"]

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link":"https://example.com", "title":"Example"}]"""
    )
    assert {
        "title": "Example",
        "link": "https://example.com",
        "icon": "",
    } in SidebarMenu().config
    menu_data = get_sidebar_menu(test_client)
    assert menu_data
    assert ('Example', 'https://example.com') in menu_data["links"]

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "/Example", "title": ""}]"""
    )
    assert [
        {'link': '/Example', 'title': '', 'icon': ''}
    ] == SidebarMenu().config
    menu_data = get_sidebar_menu(test_client)
    assert menu_data
    assert ('/Example', '/Example') in menu_data["links"]


def test_sidebar_custom_menu_error(create_app, test_client, req_ctx):
    from otterwiki.sidebar import SidebarMenu

    create_app.config["SIDEBAR_CUSTOM_MENU"] = "["
    assert SidebarMenu().config == []
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is None


def test_sidebar_custom_menu_with_icons(create_app, test_client, req_ctx):
    from otterwiki.sidebar import SidebarMenu

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "Home", "title": "Home Page", "icon": "<i class=\\"fas fa-home\\"></i>"}]"""
    )
    config = SidebarMenu().config
    assert len(config) == 1
    assert config[0]["link"] == "Home"
    assert config[0]["title"] == "Home Page"
    assert config[0]["icon"] == '<i class="fas fa-home"></i>'

    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert len(menu_data["items"]) == 1
    assert menu_data["items"][0]["type"] == "link"
    assert '<i class="fas fa-home"></i>' in menu_data["items"][0]["html"]
    assert "Home Page" in menu_data["items"][0]["text"]


def _assert_no_xss(link_html):
    """Assert that the rendered link contains no executable HTML."""
    soup = BeautifulSoup(link_html, "html.parser")

    # no dangerous elements
    assert soup.find("script") is None
    assert soup.find("img") is None
    assert soup.find("svg") is None
    assert soup.find("iframe") is None
    assert soup.find("object") is None
    assert soup.find("embed") is None

    # no event handler attributes anywhere
    for element in soup.find_all(True):
        for attr in element.attrs:
            assert not attr.lower().startswith("on"), (
                "event handler attribute found: %s" % attr
            )

    # no dangerous URL protocols in href/src
    for element in soup.find_all(True):
        for attr in ("href", "src", "poster"):
            value = element.get(attr)
            if value:
                assert (
                    not value.lower()
                    .lstrip()
                    .startswith(("javascript:", "data:", "vbscript:", "file:"))
                ), ("dangerous URL protocol in %s" % attr)


def test_sidebar_custom_menu_icon_xss(create_app, test_client, req_ctx):
    """
    Icons in the sidebar custom menu are rendered as raw HTML; a malicious
    payload must be neutralized so it cannot execute in a visitor's browser.
    """
    payloads = [
        # event handler on a tag (the reported PoC)
        "<img src=x onerror=alert('xss')>",
        "<svg onload=alert('xss')></svg>",
        # script injection
        "<script>alert('xss')</script>",
        # javascript: in an attribute
        '<a href="javascript:alert(1)">x</a>',
        # data: URL in an img src
        '<img src="data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==">',
        # attribute breakout trying to inject an event handler
        '<i class="fas fa-home" onclick="alert(1)"></i>',
    ]

    for payload in payloads:
        create_app.config["SIDEBAR_CUSTOM_MENU"] = (
            '[{"link": "Home", "title": "Home Page", "icon": %s}]'
            % json.dumps(payload)
        )
        menu_data = get_sidebar_menu(test_client)
        assert menu_data is not None
        _assert_no_xss(menu_data["items"][0]["html"])

    # the dangerous payload must not appear verbatim anywhere in the page
    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "Home", "title": "Home Page", "icon": "<img src=x onerror=alert('xss')>"}]"""
    )
    rv = test_client.get("/")
    assert rv.status_code == 200
    assert "<img src=x onerror=" not in rv.data.decode().lower()

    # legitimate font-awesome icons must still render as HTML
    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        '[{"link": "Home", "title": "Home Page", "icon": %s}]'
        % json.dumps('<i class="fas fa-home"></i>')
    )
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert '<i class="fas fa-home"></i>' in menu_data["items"][0]["html"]


def test_sidebar_custom_menu_icon_allowlist(create_app, test_client, req_ctx):
    """
    Icons are sanitized with the allowlist configured for the markdown
    renderer, so tags allowed there must not be stripped from the sidebar.
    """
    icon = '<svg class="icon"><path d="M0 0"></path></svg>'
    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        '[{"link": "Home", "title": "Home Page", "icon": %s}]'
        % json.dumps(icon)
    )

    # without the allowlist the icon is escaped
    create_app.config["RENDERER_HTML_ALLOWLIST"] = ""
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert "<svg" not in menu_data["items"][0]["html"]

    # with svg allowlisted the icon is rendered as html
    create_app.config["RENDERER_HTML_ALLOWLIST"] = "svg,path[d]"
    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert icon in menu_data["items"][0]["html"]


def test_sidebar_custom_menu_with_separator(create_app, test_client, req_ctx):
    from otterwiki.sidebar import SidebarMenu

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "Home", "title": "Home Page", "icon": ""}, {"link": "---", "title": "", "icon": ""}, {"link": "About", "title": "About Page", "icon": ""}]"""
    )
    config = SidebarMenu().config
    assert len(config) == 3

    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert len(menu_data["items"]) == 3
    assert menu_data["items"][0]["type"] == "link"
    assert menu_data["items"][1]["type"] == "separator"
    assert menu_data["items"][2]["type"] == "link"


def test_sidebar_custom_menu_backward_compatibility(
    create_app, test_client, req_ctx
):
    from otterwiki.sidebar import SidebarMenu

    create_app.config["SIDEBAR_CUSTOM_MENU"] = (
        """[{"link": "Home", "title": "Home Page"}]"""
    )
    config = SidebarMenu().config
    assert len(config) == 1
    assert config[0]["link"] == "Home"
    assert config[0]["title"] == "Home Page"
    assert config[0]["icon"] == ""

    menu_data = get_sidebar_menu(test_client)
    assert menu_data is not None
    assert ("Home Page", "/Home") in menu_data["links"]


def test_sidebar_menutree_with_invalid_utf8(create_app, req_ctx):
    """Sidebar menu tree renders valid pages even when one has invalid UTF-8."""
    from otterwiki.sidebar import SidebarPageIndex

    storage = create_app.storage

    # create valid pages
    storage.store(
        "ValidPage.md",
        "# Valid Page\n\nSome content.",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "AnotherPage.md",
        "# Another Page\n\nMore content.",
        author=("Test", "test@example.org"),
    )

    # write a file with invalid UTF-8 bytes directly to the repo
    broken_path = os.path.join(storage.path, "BrokenPage.md")
    with open(broken_path, "wb") as f:
        f.write(b"# Broken\n\xff\xfe invalid utf8 sequence")
    storage.commit(
        ["BrokenPage.md"],
        message="add broken page",
        author=("Test", "test@example.org"),
    )

    # disable focus so the sidebar loads all pages
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"
    tree = SidebarPageIndex(path="/").query()
    page_names = list(tree.keys())

    # all three pages (plus the default Home) should be present
    assert "ValidPage" in page_names
    assert "AnotherPage" in page_names
    assert "BrokenPage" in page_names

    # valid pages have their markdown header extracted
    valid_headers = dict(
        (fn, h) for fn, h in SidebarPageIndex(path="/").filenames_and_header
    )
    assert valid_headers["ValidPage"] == "Valid Page"
    assert valid_headers["AnotherPage"] == "Another Page"
    # broken page header could not be read, falls back to None
    assert valid_headers["BrokenPage"] is None


def _populate_menutree_fixture(storage):
    """Create a small folder tree used by the focus-option tests."""
    storage.store(
        "Alpha/PageA.md",
        "# Page A",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "Beta/PageB.md",
        "# Page B",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "Beta/Sub/PageBB.md",
        "# Page BB",
        author=("Test", "test@example.org"),
    )
    storage.store(
        "TopLevel.md",
        "# Top Level",
        author=("Test", "test@example.org"),
    )


def test_sidebar_menutree_focus_subtree(create_app, req_ctx):
    """SUBTREE only loads parents and siblings of the current page."""
    from otterwiki.sidebar import SidebarPageIndex

    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    _populate_menutree_fixture(create_app.storage)
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "SUBTREE"

    # viewing a page under Alpha must not load the Beta subtree
    tree = SidebarPageIndex(path="Alpha/PageA").query()
    assert "Alpha" in tree
    assert "Beta" not in tree


def test_sidebar_menutree_focus_top_loads_all(create_app, req_ctx):
    """TOP loads every page, just like OFF (only template behavior differs)."""
    from otterwiki.sidebar import SidebarPageIndex

    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    _populate_menutree_fixture(create_app.storage)
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "TOP"

    tree = SidebarPageIndex(path="Alpha/PageA").query()
    assert "Alpha" in tree
    assert "Beta" in tree
    assert "TopLevel" in tree


def test_sidebar_menutree_focus_off_loads_all(create_app, req_ctx):
    from otterwiki.sidebar import SidebarPageIndex

    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    _populate_menutree_fixture(create_app.storage)
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"

    tree = SidebarPageIndex(path="Alpha/PageA").query()
    assert "Alpha" in tree
    assert "Beta" in tree
    assert "TopLevel" in tree


def _menutree_details(html):
    """Return the <details> elements inside the rendered sidebar page index."""
    soup = BeautifulSoup(html, "html.parser")
    panels = soup.find_all("details", class_="collapse-panel")
    # the page index panel contains a <summary> "Page Index"
    for panel in panels:
        summary = panel.find("summary")
        if summary and "Page Index" in summary.get_text():
            return panel.find_all("details")
    return []


def test_sidebar_menutree_focus_top_folders_stay_folded(
    create_app, test_client
):
    """With TOP, folders not on the current path render closed."""
    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    _populate_menutree_fixture(create_app.storage)
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "TOP"

    rv = test_client.get("/Alpha/PageA")
    assert rv.status_code == 200
    details = _menutree_details(rv.data.decode())

    folder_state = {
        d.find("summary").find("a").get_text().strip(): d.has_attr("open")
        for d in details
    }
    # current path open, others folded
    assert folder_state.get("Alpha") is True
    assert folder_state.get("Beta") is False
    assert folder_state.get("Sub") is False


def test_sidebar_menutree_focus_off_unfolds_everything(
    create_app, test_client
):
    """With OFF, every folder in the index renders open."""
    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    _populate_menutree_fixture(create_app.storage)
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"

    rv = test_client.get("/Alpha/PageA")
    assert rv.status_code == 200
    details = _menutree_details(rv.data.decode())

    # every folder rendered must be open
    assert details
    for d in details:
        assert d.has_attr(
            "open"
        ), f"folder {d.find('summary').get_text(strip=True)!r} should be open"


def test_sidebar_menutree_lists_internal_directory_symlink_as_leaf(
    create_app, req_ctx
):
    from otterwiki.sidebar import SidebarPageIndex

    storage = create_app.storage
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"

    storage.store(
        "target/folder/page.md",
        "# Target Page",
        author=("Test", "test@example.org"),
    )
    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.makedirs(os.path.join(storage.path, "empty"), exist_ok=True)
    os.symlink(
        "../target/folder",
        os.path.join(storage.path, "shortcuts/folder"),
    )

    tree = SidebarPageIndex(path="/").query()

    assert "shortcuts" in tree
    assert "folder" in tree["shortcuts"].children

    alias = tree["shortcuts"].children["folder"]
    assert alias.path == "Shortcuts/Folder"
    assert not alias.children

    # Ordinary empty directories keep their existing behaviour: they are
    # not added to the sidebar tree merely because storage.list() sees them.
    assert "empty" not in tree

    directories_only = SidebarPageIndex(
        path="/", mode="DIRECTORIES_ONLY"
    ).query()
    assert "shortcuts" in directories_only
    assert "folder" in directories_only["shortcuts"].children
    directory_alias = directories_only["shortcuts"].children["folder"]
    assert directory_alias.is_directory_symlink
    assert not directory_alias.children
    assert "page" not in directories_only["target"].children["folder"].children

    # When a page shadows the alias, it remains a page (not a directory).
    storage.store(
        "shortcuts/folder.md",
        "# Shadowing Page",
        author=("Test", "test@example.org"),
    )
    directories_only = SidebarPageIndex(
        path="/", mode="DIRECTORIES_ONLY"
    ).query()
    assert "folder" not in directories_only["shortcuts"].children


def test_page_index_natural_sort(create_app, req_ctx):
    from otterwiki.sidebar import SidebarPageIndex

    storage = create_app.storage
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"
    for name in [
        "stage 1.md",
        "stage 2.md",
        "stage 10.md",
        "Alpha 3.md",
        "zeta/page.md",
        "stage 9/page 10.md",
        "stage 9/page 2.md",
    ]:
        storage.store(name, "content", author=("Test", "test@example.org"))

    try:
        create_app.config["PAGE_INDEX_NATURAL_SORT"] = False
        tree = SidebarPageIndex(path="/", mode="SORTED").query()
        assert list(tree.keys()).index("stage 10") < list(tree.keys()).index(
            "stage 2"
        )

        create_app.config["PAGE_INDEX_NATURAL_SORT"] = True
        tree = SidebarPageIndex(path="/", mode="SORTED").query()
        # case insensitive, numeric, directories not preferred
        assert list(tree.keys()) == [
            "Alpha 3",
            "home",
            "stage 1",
            "stage 2",
            "stage 9",
            "stage 10",
            "zeta",
        ]
        assert list(tree["stage 9"].children.keys()) == ["page 2", "page 10"]

        tree = SidebarPageIndex(path="/", mode="DIRECTORIES_GROUPED").query()
        assert list(tree.keys()) == [
            "stage 9",
            "zeta",
            "Alpha 3",
            "home",
            "stage 1",
            "stage 2",
            "stage 10",
        ]
    finally:
        create_app.config["PAGE_INDEX_NATURAL_SORT"] = False


def _menutree_folder_summary(html, name):
    """Return the <summary> of a folder in the rendered sidebar page index."""
    for details in _menutree_details(html):
        summary = details.find("summary")
        if summary and summary.get_text(strip=True) == name:
            return summary
    raise AssertionError(f"folder {name!r} not found in sidebar")


def test_sidebar_menutree_toggle_on_click(create_app, test_client):
    """Folders link to their page by default, and toggle when configured."""
    create_app.config["RETAIN_PAGE_NAME_CASE"] = True
    create_app.config["SIDEBAR_MENUTREE_FOCUS"] = "OFF"
    _populate_menutree_fixture(create_app.storage)

    rv = test_client.get("/Alpha/PageA")
    assert rv.status_code == 200
    summary = _menutree_folder_summary(rv.data.decode(), "Alpha")
    link = summary.find("a")
    assert link is not None
    assert link["href"] == "/Alpha"
    assert link.get_text(strip=True) == "Alpha"

    create_app.config["SIDEBAR_MENUTREE_TOGGLE_ON_CLICK"] = True
    rv = test_client.get("/Alpha/PageA")
    assert rv.status_code == 200
    html = rv.data.decode()
    summary = _menutree_folder_summary(html, "Alpha")
    assert summary.find("a") is None
    label = summary.find("span")
    assert label is not None
    assert label.get_text(strip=True) == "Alpha"
    # directory contents are still linked
    assert any(
        a["href"] == "/Alpha/PageA"
        for a in _menutree_details(html)[0].find_all("a")
    )
