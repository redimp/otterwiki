#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import json
import pytest
from unittest.mock import patch


class TestHousekeepingEmptyPages:
    """Tests for housekeeping empty pages functionality."""

    def test_housekeeping_empty_pages_scan(self, app_with_user, admin_client):
        """Test scanning for empty pages."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        empty_pagepath = "test_empty_page"
        storage.store(
            get_filename(empty_pagepath),
            "",
            message="Create empty page",
            author=("Test User", "mail@example.org"),
        )

        header_pagepath = "test_header_only"
        storage.store(
            get_filename(header_pagepath),
            "# Test_Header_Only",
            message="Create header-only page",
            author=("Test User", "mail@example.org"),
        )

        normal_pagepath = "test_normal_page"
        storage.store(
            get_filename(normal_pagepath),
            "# Normal Page\n\nThis has content.\n",
            message="Create normal page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "emptypages"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()
        assert empty_pagepath in html or "Page is empty" in html
        assert header_pagepath in html or "Header only" in html

    def test_housekeeping_clean_empty_pages(self, app_with_user, admin_client):
        """Test cleaning empty pages."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        empty_pagepath = "test_clean_empty"
        filename = get_filename(empty_pagepath)
        storage.store(
            filename,
            "",
            message="Create empty page",
            author=("Test User", "mail@example.org"),
        )

        assert storage.exists(filename)

        rv = admin_client.post(
            "/-/housekeeping",
            data={
                "task": "emptypages",
                "clean": "1",
                "delete_empty_page": [empty_pagepath],
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert not storage.exists(filename)

    def test_housekeeping_empty_pages_with_attachments(
        self, app_with_user, admin_client
    ):
        """Test that pages with attachments are not considered empty."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        pagepath = "test_page_with_attachment"
        filename = get_filename(pagepath)
        storage.store(
            filename,
            "# Test_Page_With_Attachment",
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        attachment_dir = filename[:-3]  # Remove .md extension
        storage.store(
            f"{attachment_dir}/test.txt",
            "Test attachment content",
            message="Add attachment",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "emptypages"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        if pagepath in html:
            assert (
                "Header only" not in html
                or pagepath not in html.split("Header only")[0].split("<")[-1]
            )

    def test_housekeeping_empty_pages_permissions(
        self, app_with_user, other_client
    ):
        """Test that users without WRITE permission cannot access empty pages scan."""
        original_write_access = app_with_user.config["WRITE_ACCESS"]

        try:
            app_with_user.config["WRITE_ACCESS"] = "ADMIN"

            rv = other_client.post(
                "/-/housekeeping",
                data={"task": "emptypages"},
                follow_redirects=False,
            )
            assert rv.status_code == 403
        finally:
            app_with_user.config["WRITE_ACCESS"] = original_write_access


class TestHousekeepingBrokenWikilinks:
    """Tests for housekeeping broken wikilinks functionality."""

    def test_housekeeping_broken_wikilinks_no_broken_links(
        self, app_with_user, admin_client
    ):
        """Test that pages with no broken links are not reported."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page A Valid"),
            "# Page A Valid\n\nContent.\n",
            message="Create page A",
            author=("Test User", "mail@example.org"),
        )
        storage.store(
            get_filename("Page B Valid"),
            "# Page B Valid\n\nLink to [[Page A Valid]].\n",
            message="Create page B",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "no broken" in html.lower()

    def test_housekeeping_broken_wikilinks_tables_structure(
        self, app_with_user, admin_client
    ):
        """Test that both tables are displayed with correct structure."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Broken Links"),
            "# Page With Broken Links\n\nLinks: [[Missing Page 1]] and [[Missing Page 2]].\n",
            message="Create page",
            author=("Test User", "mail@example.org"),
        )
        storage.store(
            get_filename("Another Page"),
            "# Another Page\n\nAlso links to [[Missing Page 1]].\n",
            message="Create another page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Pages with broken links" in html
        assert "Most wanted pages" in html

        assert "Broken links" in html
        assert "Quantity" in html

        assert "Found in" in html
        assert "Occurrences" in html

    def test_housekeeping_broken_wikilinks_default_style(
        self, app_with_user, admin_client
    ):
        """Test broken wikilinks detection with default WIKILINK_STYLE."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        pagepath = "test_broken_links_default"
        content = """# Test Broken Links

This page has [[Existing Page Default]] and [[Non Existent Page Default]].

Also [[display text|Another Missing Page Default]].
"""
        storage.store(
            get_filename(pagepath),
            content,
            message="Create page with broken links",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("Existing Page Default"),
            "# Existing Page Default\n\nThis exists.\n",
            message="Create existing page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert (
            "test_broken_links_default" in html.lower()
            or "test broken links default" in html.lower()
        )
        assert "broken" in html.lower()

    def test_housekeeping_broken_wikilinks_link_title_style(
        self, app_with_user, admin_client
    ):
        """Test broken wikilinks detection with LINK_TITLE WIKILINK_STYLE."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = "LINK_TITLE"

        # In LINK_TITLE mode: [[Link|Title]] means Link is the page, Title is display
        pagepath = "test_link_title_style"
        content = """# Test Link Title Style

This has [[existing-link-title|Existing Page Display]] and [[missing-link-title|Missing Page Display]].

Also [[another-missing-link-title|Another Display]].
"""
        storage.store(
            get_filename(pagepath),
            content,
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("existing-link-title"),
            "# Existing Link Title\n\nThis exists.\n",
            message="Create existing page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert (
            "test_link_title_style" in html.lower()
            or "test link title style" in html.lower()
        )
        assert "broken" in html.lower()

    def test_housekeeping_broken_wikilinks_page_name_title_style(
        self, app_with_user, admin_client
    ):
        """Test broken wikilinks detection with PAGE_NAME_TITLE WIKILINK_STYLE."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = "PAGE_NAME_TITLE"

        pagepath = "test_page_name_title_style"
        content = """# Test Page Name Title Style

This has [[real-page-pnt|Display Text]] and [[fake-page-pnt|Display Text]].
"""
        storage.store(
            get_filename(pagepath),
            content,
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("real-page-pnt"),
            "# Real Page PNT\n\nThis exists.\n",
            message="Create existing page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert (
            "test_page_name_title_style" in html.lower()
            or "test page name title style" in html.lower()
        )
        assert "broken" in html.lower()

    def test_housekeeping_broken_wikilinks_with_anchors(
        self, app_with_user, admin_client
    ):
        """Test that wikilinks with anchors are handled correctly."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""
        pagepath = "test_links_with_anchors"
        content = """# Test Links With Anchors

Link to [[Existing Page Anchor#section]] and [[Missing Page Anchor#section]].

Also anchor-only link [[#local-anchor]].
"""
        storage.store(
            get_filename(pagepath),
            content,
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("Existing Page Anchor"),
            "# Existing Page Anchor\n\n## Section\n\nContent.\n",
            message="Create existing page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert (
            "test_links_with_anchors" in html.lower()
            or "test links with anchors" in html.lower()
        )
        assert "broken" in html.lower()

    def test_housekeeping_broken_wikilinks_with_dropped_characters(
        self, app_with_user, admin_client
    ):
        """Links that open a page or directory although page names can't
        contain characters like . ? and ! are not broken."""
        from otterwiki.server import storage

        author = ("Test User", "mail@example.org")
        for filename, content in [
            ("version 12.md", "# Version 1.2\n"),
            ("what is new.md", "# What is new?\n"),
            ("dr who/notes.md", "# Notes\n"),
            (
                "linker.md",
                "[[Version 1.2]] [[What is new?#top]] [[Dr. Who]]"
                " [[Missing 1.2]] [[!]]\n",
            ),
        ]:
            storage.store(filename, content, message="add", author=author)
        for path in ["Version 1.2", "What is new%3F", "Dr. Who"]:
            assert admin_client.get(f"/{path}").status_code == 200

        html = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        ).data.decode()

        assert "Missing 1.2" in html
        assert ">!</a>" in html
        assert "Version 1.2" not in html
        assert "What is new?" not in html
        assert "Dr. Who" not in html

    def test_housekeeping_broken_wikilinks_case_sensitivity(
        self, app_with_user, admin_client
    ):
        """Test broken wikilinks with RETAIN_PAGE_NAME_CASE setting."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        original_retain_case = app_with_user.config["RETAIN_PAGE_NAME_CASE"]

        try:
            # Test with case-sensitive (RETAIN_PAGE_NAME_CASE = True)
            app_with_user.config["RETAIN_PAGE_NAME_CASE"] = True
            app_with_user.config["WIKILINK_STYLE"] = ""

            pagepath = "test_case_sensitivity"
            content = """# Test Case Sensitivity

Link to [[Test Page Case]] and [[ANOTHER PAGE CASE]].
"""
            storage.store(
                get_filename(pagepath),
                content,
                message="Create page",
                author=("Test User", "mail@example.org"),
            )

            storage.store(
                get_filename("test page case"),
                "# Test Page Case\n\nContent.\n",
                message="Create existing page",
                author=("Test User", "mail@example.org"),
            )

            rv = admin_client.post(
                "/-/housekeeping",
                data={"task": "brokenwikilinks"},
                follow_redirects=True,
            )
            assert rv.status_code == 200
            html = rv.data.decode()

            # With RETAIN_PAGE_NAME_CASE=True, [[Test Page Case]] won't match "test page case"
            assert (
                "test_case_sensitivity" in html.lower()
                or "test case sensitivity" in html.lower()
            )
            assert "broken" in html.lower()
        finally:
            app_with_user.config["RETAIN_PAGE_NAME_CASE"] = (
                original_retain_case
            )

    def test_housekeeping_broken_wikilinks_subpages(
        self, app_with_user, admin_client
    ):
        """Test broken wikilinks with subpages."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        pagepath = "test_subpage_links"
        content = """# Test Subpage Links

Link to [[Parent Sub/Child Sub]] and [[Parent Sub/Missing Sub]].
"""
        storage.store(
            get_filename(pagepath),
            content,
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("Parent Sub/Child Sub"),
            "# Child Sub Page\n\nContent.\n",
            message="Create existing subpage",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert (
            "test_subpage_links" in html.lower()
            or "test subpage links" in html.lower()
        )
        assert "broken" in html.lower()

    def test_housekeeping_broken_wikilinks_permissions(
        self, app_with_user, other_client
    ):
        """Test that users without WRITE permission cannot access broken wikilinks scan."""
        original_write_access = app_with_user.config["WRITE_ACCESS"]

        try:
            # Set WRITE_ACCESS to require admin
            app_with_user.config["WRITE_ACCESS"] = "ADMIN"

            rv = other_client.post(
                "/-/housekeeping",
                data={"task": "brokenwikilinks"},
                follow_redirects=False,
            )
            assert rv.status_code == 403
        finally:
            app_with_user.config["WRITE_ACCESS"] = original_write_access

    def test_housekeeping_broken_wikilinks_unique_lists(
        self, app_with_user, admin_client
    ):
        """Test that broken links and found_in lists are unique."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Duplicates"),
            "# Page With Duplicates\n\n[[Missing]] and [[Missing]] and [[Missing]].\n",
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("Another Duplicate Page"),
            "# Another Duplicate Page\n\n[[Missing]] [[Missing]].\n",
            message="Create another page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        # Count occurrences of "Missing" in the broken links for the first page
        # Should appear only once per page, not three times
        assert html.count(">Missing</a>") >= 2  # At least once per section

    def test_housekeeping_broken_wikilinks_fragments_removed(
        self, app_with_user, admin_client
    ):
        """Test that #fragments are removed from displayed pagenames."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Fragments"),
            "# Page With Fragments\n\n[[Missing#section1]] and [[Missing#section2]].\n",
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Missing" in html
        assert "#section1" not in html or "Missing#section1" not in html

    def test_housekeeping_broken_wikilinks_relative_links(
        self, app_with_user, admin_client
    ):
        """Test that relative links like [[../Home]] are detected correctly."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Parent/Child"),
            "# Child Page\n\nLink to [[../Home]] and [[../Missing]].\n",
            message="Create child page",
            author=("Test User", "mail@example.org"),
        )

        storage.store(
            get_filename("Home"),
            "# Home\n\nThis is home.\n",
            message="Create home page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Missing" in html or "../Missing" in html

    def test_housekeeping_broken_wikilinks_ignores_mermaid_nodes(
        self, app_with_user, admin_client
    ):
        """Mermaid's [["Node Label"]] double-bracket node syntax inside a
        fenced code block must not be mistaken for a WikiLink."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Mermaid"),
            (
                "# Page With Mermaid\n\n"
                "```mermaid\n"
                "graph TD\n"
                '    attic_switch[["Switch"]]:::switch\n'
                '    attic_switch --> attic_lightbulb[["Lightbulb"]]\n'
                "```\n"
            ),
            message="Create page with mermaid diagram",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "no broken" in html.lower()
        assert "Switch" not in html
        assert "Lightbulb" not in html

    def test_housekeeping_broken_wikilinks_mermaid_does_not_mask_real_links(
        self, app_with_user, admin_client
    ):
        """A genuinely broken WikiLink outside a mermaid fence must still
        be reported, proving the fence-stripping fix doesn't mask real
        broken links."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Mermaid And Broken Link"),
            (
                "# Page With Mermaid And Broken Link\n\n"
                "```mermaid\n"
                "graph TD\n"
                '    attic_switch[["Switch"]]:::switch\n'
                "```\n\n"
                "See also [[Missing Page]].\n"
            ),
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Missing Page" in html
        assert "Switch" not in html

    def test_housekeeping_broken_wikilinks_mermaid_longer_closing_fence(
        self, app_with_user, admin_client
    ):
        """A closing fence longer than the opener (mistune allows this,
        e.g. opened with ``` and closed with ````) must still be
        recognized as the end of the block, and content in a second
        fenced block right after it must not be swallowed along with
        it."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Longer Closing Fence"),
            (
                "# Page With Longer Closing Fence\n\n"
                "```mermaid\n"
                'attic_switch[["Switch"]]\n'
                "````\n"
                "See also [[Missing Page Longer Fence]].\n"
            ),
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Switch" not in html
        assert "Missing Page Longer Fence" in html

    def test_housekeeping_broken_wikilinks_mermaid_unclosed_fence(
        self, app_with_user, admin_client
    ):
        """An unclosed fence (mistune treats the rest of the page as
        code, running to EOF) must still have its mermaid node syntax
        stripped, not just a fence with a matching close."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Unclosed Fence"),
            (
                "# Page With Unclosed Fence\n\n"
                "```mermaid\n"
                'attic_switch[["Switch"]]\n'
            ),
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Switch" not in html

    def test_housekeeping_broken_wikilinks_inline_code_span(
        self, app_with_user, admin_client
    ):
        """A [[...]] inside an inline code span (single backticks) is not
        a WikiLink and must not be reported as broken, e.g. a `[[Page]]`
        reference or python subscripts like `df[['a', "b"]]`."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Inline Code"),
            (
                "# Page With Inline Code\n\n"
                "A reference `[[Inline Code Page]]` in text.\n\n"
                'And a subscript `df[[\'a\', "b"]]` too.\n\n'
                "Double ticks ``[[Double Tick Page]]`` as well.\n"
            ),
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "Inline Code Page" not in html
        assert "Double Tick Page" not in html

    def test_housekeeping_broken_wikilinks_inline_code_does_not_mask_real(
        self, app_with_user, admin_client
    ):
        """A genuinely broken WikiLink next to an inline code span must
        still be reported, and a stray unmatched backtick must not
        swallow it."""
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        app_with_user.config["WIKILINK_STYLE"] = ""

        storage.store(
            get_filename("Page With Inline Code And Broken Link"),
            (
                "# Page With Inline Code And Broken Link\n\n"
                "See `[[In Code]]` and also [[Missing Inline Page]].\n\n"
                "A ` stray backtick then [[Second Missing Page]].\n"
            ),
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()

        assert "In Code" not in html
        assert "Missing Inline Page" in html
        assert "Second Missing Page" in html

    def test_housekeeping_broken_wikilinks_no_backtracking(
        self, app_with_user, admin_client
    ):
        """Test that an unclosed wikilink does not stall the scan."""
        import time
        from otterwiki.server import storage
        from otterwiki.helper import get_filename

        storage.store(
            get_filename("Page Backtracking"),
            "[[#" * 600 + "a\n",
            message="Create page",
            author=("Test User", "mail@example.org"),
        )

        t_start = time.perf_counter()
        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "brokenwikilinks"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert time.perf_counter() - t_start < 1


class TestHousekeepingSecurityCheck:
    """Tests for the security check functionality."""

    def test_security_check_endpoint_returns_json(
        self, app_with_user, admin_client
    ):
        """Test that the security check endpoint returns valid JSON with issues and passed lists."""
        rv = admin_client.get("/-/housekeeping/security-check")
        assert rv.status_code == 200
        data = json.loads(rv.data)
        assert "issues" in data
        assert "passed" in data
        assert isinstance(data["issues"], list)
        assert isinstance(data["passed"], list)

    def test_security_check_results_have_expected_fields(
        self, app_with_user, admin_client
    ):
        """Test that each security check result has the required fields."""
        rv = admin_client.get("/-/housekeeping/security-check")
        assert rv.status_code == 200
        data = json.loads(rv.data)
        for issue in data["issues"]:
            assert "issue" in issue
            assert "description" in issue
            assert issue.get("passed") is False
            assert "severity" in issue
            assert issue["severity"] in [
                "NOTICE",
                "LOW",
                "MEDIUM",
                "HIGH",
                "CRITICAL",
            ]
        for ok in data["passed"]:
            assert "issue" in ok
            assert "description" in ok
            assert ok.get("passed") is True

    def test_security_check_requires_login(self, app_with_user, test_client):
        """Test that the security check endpoint requires authentication."""
        rv = test_client.get(
            "/-/housekeeping/security-check", follow_redirects=False
        )
        assert rv.status_code == 302
        assert "/-/login" in rv.headers.get("Location", "")

    def test_security_check_requires_admin(self, app_with_user, other_client):
        """Test that non-admin users get 403 from the security check endpoint."""
        rv = other_client.get("/-/housekeeping/security-check")
        assert rv.status_code == 403

    def test_housekeeping_page_contains_security_check_section(
        self, app_with_user, admin_client
    ):
        """Test that the housekeeping page includes the security check UI."""
        rv = admin_client.get("/-/housekeeping")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Security Check" in html
        assert "Perform security check" in html
        assert "security-check-btn" in html

    def test_housekeeping_page_hides_security_check_for_non_admin(
        self, app_with_user, other_client
    ):
        """Non-admin users should not see the security check panel."""
        rv = other_client.get("/-/housekeeping")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "security-check-btn" not in html

    def test_backend_checks_runnable(self, app_with_user, req_ctx):
        """Test that backend security checks can be run directly."""
        from otterwiki.security_check import run_backend_checks

        results = run_backend_checks()
        assert isinstance(results, dict)
        assert "issues" in results and "passed" in results
        # In test config, we expect at least some findings
        # (e.g., SERVER_NAME not set, anonymous write access)
        assert len(results["issues"]) > 0


class TestHousekeepingGitGc:
    """Tests for the git garbage collection functionality."""

    def test_housekeeping_page_contains_gitgc_section(
        self, app_with_user, admin_client
    ):
        rv = admin_client.get("/-/housekeeping")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Git Garbage Collection" in html
        assert 'value="gitgc"' in html

    def test_housekeeping_page_hides_gitgc_for_non_admin(
        self, app_with_user, other_client
    ):
        rv = other_client.get("/-/housekeeping")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Git Garbage Collection" not in html
        assert 'value="gitgc"' not in html

    def test_gitgc_packs_loose_objects(self, app_with_user, admin_client):
        from otterwiki.server import storage

        storage.store(
            "gitgc.md",
            content="gitgc\n",
            author=("Test User", "mail@example.org"),
        )
        assert "packs: 0" in storage.count_objects()

        rv = admin_client.post("/-/housekeeping", data={"task": "gitgc"})
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Packed " in html
        assert "Pack size 0 bytes → " in html
        assert "Finished in" in html

        stats = storage.count_objects()
        assert "count: 0" in stats
        assert "packs: 1" in stats

    @pytest.mark.parametrize(
        "before,after,summary",
        [
            (
                (175, "852.00 KiB", 1383, "20.61 MiB", 28),
                (0, "0 bytes", 1530, "20.80 MiB", 0),
                "Packed 147 loose objects (852.00 KiB), removed 28"
                " duplicates. Pack size 20.61 MiB → 20.80 MiB.",
            ),
            (
                (1, "4.00 KiB", 10, "1.00 MiB", 0),
                (0, "0 bytes", 11, "1.01 MiB", 0),
                "Packed 1 loose object (4.00 KiB). Pack size 1.00 MiB"
                " → 1.01 MiB.",
            ),
            (
                (0, "0 bytes", 10, "1.00 MiB", 0),
                (0, "0 bytes", 10, "1.00 MiB", 0),
                "No loose objects to pack. Pack size 1.00 MiB → 1.00 MiB.",
            ),
            (
                (5, "20.00 KiB", 10, "1.00 MiB", 1),
                (2, "8.00 KiB", 12, "1.01 MiB", 0),
                "Packed 2 loose objects (20.00 KiB), removed 1 duplicate."
                " Pack size 1.00 MiB → 1.01 MiB. 2 loose objects kept.",
            ),
        ],
    )
    def test_gitgc_summary(
        self, app_with_user, admin_client, before, after, summary
    ):
        def count_objects(stats):
            count, size, in_pack, size_pack, prune_packable = stats
            return (
                f"count: {count}\nsize: {size}\nin-pack: {in_pack}\n"
                f"packs: 1\nsize-pack: {size_pack}\n"
                f"prune-packable: {prune_packable}\ngarbage: 0\n"
                f"size-garbage: 0 bytes"
            )

        with (
            patch(
                "otterwiki.gitstorage.GitStorage.count_objects",
                side_effect=[count_objects(before), count_objects(after)],
            ),
            patch("otterwiki.gitstorage.GitStorage.gc"),
        ):
            rv = admin_client.post("/-/housekeeping", data={"task": "gitgc"})
        assert rv.status_code == 200
        assert summary in rv.data.decode()

    def test_gitgc_error(self, app_with_user, admin_client):
        from otterwiki.gitstorage import StorageError

        with patch(
            "otterwiki.gitstorage.GitStorage.gc",
            side_effect=StorageError("gc exploded"),
        ):
            rv = admin_client.post("/-/housekeeping", data={"task": "gitgc"})
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Git Garbage Collection failed" in html
        assert "gc exploded" in html

    def test_gitgc_requires_admin(self, app_with_user, other_client):
        rv = other_client.post(
            "/-/housekeeping",
            data={"task": "gitgc"},
            follow_redirects=False,
        )
        assert rv.status_code == 403


class TestHousekeepingGeneral:
    """General housekeeping tests."""

    def test_housekeeping_unknown_task(self, app_with_user, admin_client):
        """Test that unknown task shows error."""
        rv = admin_client.post(
            "/-/housekeeping",
            data={"task": "unknown_task"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Unknown task" in html

    def test_housekeeping_requires_login(self, app_with_user, test_client):
        """Test that housekeeping requires login."""
        rv = test_client.get("/-/housekeeping", follow_redirects=False)
        # Should redirect to login
        assert rv.status_code == 302
        assert "login" in rv.location
