#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import pytest
from otterwiki.renderer import pygments_render_lines
from otterwiki.util import (
    sha256sum,
    sizeof_fmt,
    plural,
    slugify,
    split_lines,
    split_path,
    join_path,
    is_valid_email,
    empty,
    sanitize_pagename,
    sanitize_filename,
    get_pagepath,
    get_page_directoryname,
    random_password,
    mkdir,
    titleSs,
    patchset2filedict,
    get_header,
    strfdelta_round,
    is_valid_name,
    int_or_None,
    diff_content,
    diff_side_by_side,
    diff_side_by_side_html,
    diff_words,
)


def test_sizeof_fmt():
    assert sizeof_fmt(1024) == "1.0KiB"
    assert sizeof_fmt(1024**2) == "1.0MiB"
    assert sizeof_fmt(4 * 1024**3) == "4.0GiB"
    assert sizeof_fmt(8.5 * 1024**4) == "8.5TiB"
    assert sizeof_fmt(512) == "512.0B"
    assert sizeof_fmt(42 * 1024**8) == "42.0YiB"


def test_plural():
    assert plural(0, "page") == "0 pages"
    assert plural(1, "page") == "1 page"
    assert plural(2, "page") == "2 pages"


def test_slugigy():
    assert slugify("") == ""
    assert slugify("abc") == "abc"
    assert slugify("a b c") == "a-b-c"
    assert slugify("a    b") == "a-b"
    assert slugify("äüöÄÜÖß") == "auoauo"
    # test keep_slashes=True for use with pagepath
    assert slugify("abc", keep_slashes=True) == "abc"
    assert (
        slugify("Some Random Sub/with/A page", keep_slashes=True)
        == "some-random-sub/with/a-page"
    )
    assert (
        slugify("Multiple    Spaces", keep_slashes=True) == "multiple-spaces"
    )
    assert (
        slugify("With Trailing Slash/", keep_slashes=True)
        == "with-trailing-slash/"
    )


def test_split_path():
    assert split_path("a/b") == ["a", "b"]
    assert split_path("a/b /c") == ["a", "b ", "c"]


def test_join_path():
    assert join_path(["a", "b"]) == "a/b"


def test_split_and_join_path():
    for x in [["a", "b"], ["c", "d", "e"]]:
        assert split_path(join_path(x)) == x
    for x in ["a/b", "c/d/e"]:
        assert join_path(split_path(x)) == x


def test_is_valid_email():
    for e in ["mail@example.de", "mail.mail@mail.example.tld", "ex@mp-le.com"]:
        assert is_valid_email(e) is True
    for e in ["@example.com", "mail@", "mail@.example.com", "john"]:
        assert is_valid_email(e) is False
    for e in ["", " ", None]:
        assert is_valid_email(e) is False


def test_is_valid_name():
    for n in [
        "James S. A. Corey",
        "Marc-Uwe Kling",
        "Masamune Shirow 士郎 正宗",
        "Liu Cixin 刘慈欣",
        "Félix José Palma Macías",
        "Peter Høeg",
    ]:
        assert is_valid_name(n)[0] is True
    for n in ["", "A"]:
        assert is_valid_name(n, min_length=2)[0] is False
    for n in [
        "Click for discount drugs: http://example.com/uri",
        "<random tags>",
        "Click%20for%20discount%20drugs%3A%20http%3A%2F%2Fexample.com%2Furi",
    ]:
        assert is_valid_name(n)[0] is False


def test_is_valid_name_combining_marks():
    for n in [
        "प्रिया शर्मा",  # Hindi
        "মোঃ রহিম",  # Bengali
        "தமிழ்ச்செல்வி",  # Tamil
        "กิตติ ศรีสุข",  # Thai
        "လျှို့ဝှက်",  # Burmese, five marks on the first letter
        "សុខ ស្រីមុំ",  # Khmer
        "דָּוִד",  # Hebrew with vowel points
        "مُحَمَّد",  # Arabic with vowel marks
    ]:
        assert is_valid_name(n) == (True, "name is valid")
    for n in [
        "\u0301",  # only a mark
        "\u093f\u093e",  # only marks
        "\u0301Anna",  # no letter before the mark
        "Anna \u0301Lee",
        "Anna-\u0301Lee",
        "Z" + "\u0335\u0322\u0353\u034e\u0359\u0348" + "algo",  # stacked marks
        "An\u034fna",  # invisible: combining grapheme joiner
        "An\ufe0fna",  # invisible: variation selector
        "A\u20ddnna",  # enclosing circle
        "An\u202ena",  # right-to-left override
        "http\u0301://example.com",
        "<b\u0301>",
    ]:
        assert is_valid_name(n)[0] is False


def test_empty():
    assert empty(None) is True
    assert empty("") is True
    assert empty(" ") is True
    assert empty("x") is False
    assert empty(0) is False


def test_sanitize_pagename():
    assert sanitize_pagename("abc") == "abc"
    assert sanitize_pagename("-abc") == "abc"
    assert sanitize_pagename("-") == ""
    assert sanitize_pagename("Abc Def") == "Abc Def"
    assert sanitize_pagename("////abc") == "abc"
    assert sanitize_pagename("////abc") == "abc"
    assert sanitize_pagename("😊") == "😊"
    assert sanitize_pagename("\\\\abc") == "abc"
    assert sanitize_pagename("abc", allow_unicode=False) == "abc"
    assert sanitize_pagename("IT/SystemD") == "IT/SystemD"
    assert sanitize_pagename("IT/SystemD.md") == "IT/SystemDmd"
    # test handle_md (issue #344)
    assert sanitize_pagename("IT/SystemD", handle_md=True) == "IT/SystemD"
    assert sanitize_pagename("IT/Systemd", handle_md=True) == "IT/Systemd"
    assert sanitize_pagename("IT/Systemd.md", handle_md=True) == "IT/Systemd"


def test_sanitize_filename():
    # unicode is preserved (issue #560)
    assert sanitize_filename("Градове.pdf") == "Градове.pdf"
    assert sanitize_filename("test.png") == "test.png"
    assert sanitize_filename("😊.png") == "😊.png"
    # path components are stripped, keeping only the final segment
    assert sanitize_filename("../../Градове.pdf") == "Градове.pdf"
    assert sanitize_filename("foo/bar.txt") == "bar.txt"
    assert sanitize_filename("foo\\bar.txt") == "bar.txt"
    assert sanitize_filename("/etc/passwd") == "passwd"
    # pure traversal / empty names are rejected
    assert sanitize_filename("..") == ""
    assert sanitize_filename(".") == ""
    assert sanitize_filename("") == ""
    assert sanitize_filename("/") == ""
    # NUL and control characters are removed
    assert sanitize_filename("a\x00b.txt") == "ab.txt"
    assert sanitize_filename("a\tb\n.txt") == "ab.txt"
    # leading dots are preserved (e.g. dotfiles)
    assert sanitize_filename(".gitignore") == ".gitignore"
    # trailing dots and whitespace are stripped
    assert sanitize_filename("name. ") == "name"
    assert sanitize_filename("  name.txt  ") == "name.txt"


def test_random_password():
    p16_1 = random_password(16)
    p16_2 = random_password(16)
    assert len(p16_1) == 16
    assert p16_1 != p16_2


def test_get_pagepath():
    assert "Home" == get_pagepath("Home")


def test_get_page_directoryname():
    assert "" == get_page_directoryname("Home")
    assert "Sub" == get_page_directoryname("Sub/Dir")
    assert "Sub" == get_page_directoryname("/Sub/Dir")
    assert "Sub/Dir" == get_page_directoryname("/Sub/Dir/Page")


def test_mkdir(tmpdir):
    tmpdir.mkdir("aa")
    path_a = "aa"
    mkdir(path=tmpdir.join(path_a))
    assert os.path.exists(tmpdir.join("aa"))

    path_b = "aa/bb/cc/dd"
    mkdir(path=tmpdir.join(path_b))
    assert os.path.exists(tmpdir.join(path_b))

    path_c = "bb/cc/dd"
    mkdir(path=tmpdir.join(path_c))
    assert os.path.exists(tmpdir.join(path_c))


def test_titleSs():
    assert "Abc Def" == titleSs("abc dEf")
    assert "ßabc Def" == titleSs("ßabc def")
    assert "Åbcd Éfgh" == titleSs("åbcd éfgh")
    assert "Test Magicword" == titleSs("Test MAGICWORD")
    assert "Test M🙉A🙈G🙊I🐤C🐣W🐥O🦆R🐔D" == titleSs(
        "Test M🙉A🙈G🙊I🐤C🐣W🐥O🦆R🐔D"
    )
    assert "\"Foobarß\"" == titleSs("\"foobarß\"")
    assert "Foobarß" == titleSs("foobarß")
    assert "Page's Title" == titleSs("page's title")
    assert "Don't Stop" == titleSs("don't stop")
    assert "It's Foobarß" == titleSs("it's foobarß")
    # typographic apostrophes
    assert "Don’t Stop" == titleSs("don’t stop")
    assert "П’ять" == titleSs("п’ять")
    assert "Пʼять" == titleSs("пʼять")
    # not an apostrophe but quotation marks
    assert "‘Foo’ Bar" == titleSs("‘foo’ bar")
    assert "’Foo’ Bar" == titleSs("’foo’ bar")


def test_patchset2filedict():
    from unidiff import PatchSet

    diff = """diff --git a/test_show_commit.md b/test_show_commit.md
index 72943a1..f761ec1 100644
--- a/test_show_commit.md
+++ b/test_show_commit.md
@@ -1 +1 @@
-aaa
+bbb
"""
    p = PatchSet(diff)
    fd = patchset2filedict(p)
    assert len(fd.keys()) == 1
    assert list(fd.keys())[0] == "test_show_commit.md"


def test_get_header():
    md = """# simple

random text.
"""
    assert "simple" == get_header(md)

    md = """#    simple with spaces

random text.
"""
    assert "simple with spaces" == get_header(md)

    md = """random block

# first header

random text.
"""
    assert "first header" == get_header(md)

    md = """random block

# first header

random text.

## second header

random text.
"""
    assert "first header" == get_header(md)

    md = """random block

some header
===========

random text.

second header
-------------

random text.
"""
    assert "some header" == get_header(md)


def test_strfdelta_round():
    from datetime import timedelta

    assert (
        strfdelta_round(timedelta(seconds=2), round_period="second")
        == "2 secs"
    )
    assert (
        strfdelta_round(
            timedelta(hours=1, minutes=2, seconds=3), round_period="second"
        )
        == "1 hour 2 mins 3 secs"
    )
    assert (
        strfdelta_round(timedelta(days=1, seconds=3), round_period="second")
        == "1 day 3 secs"
    )
    assert (
        strfdelta_round(
            timedelta(days=4, hours=3, minutes=1, seconds=3),
            round_period="second",
        )
        == "4 days 3 hours 1 min 3 secs"
    )
    assert strfdelta_round(timedelta(seconds=2), round_period="minute") == ""
    assert (
        strfdelta_round(timedelta(days=21), round_period="minute") == "3 weeks"
    )


def test_int_or_None():
    assert int_or_None(10) == 10
    assert int_or_None("20") == 20
    assert int_or_None([1, 2]) is None
    assert int_or_None(None) is None
    assert int_or_None("abc") is None
    assert int_or_None(3.14) == 3
    assert int_or_None("") is None
    assert int_or_None(True) == 1
    assert int_or_None(False) == 0
    assert int_or_None(10.9) == 10
    assert int_or_None(2.7) == 2


def test_sha256sum():
    assert (
        sha256sum("")
        == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    )
    assert (
        sha256sum("\n")
        == "01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b"
    )
    assert (
        sha256sum("An Otter Wiki")
        == "c0b00e171401dfa2c70f2524fa977d66ead451ec9837543556fc66087b211646"
    )


def test_diff_content():
    lines = diff_content("a\nb\nc\n", "a\nB\nc\nd\n")
    assert lines[0]["style"] == "hunk"
    changed = [(l["type"], l["value"]) for l in lines[1:] if l["style"]]
    assert changed == [("-", "b\n"), ("+", "B\n"), ("+", "d\n")]
    # identical content, line endings and the trailing newline are ignored
    assert diff_content("a\nb\n", "a\nb\n") == []
    assert diff_content("a\r\nb\r\n", "a\nb") == []


@pytest.mark.parametrize("char", ["\x0b", "\x0c", "\x1c", "\x85", "\u2028"])
def test_diff_content_line_separators(char):
    # only \n ends a line, not everything str.splitlines() splits on
    lines = diff_content(f"a{char}b\nc\n", f"a{char}b\nC\n")
    assert [(l["type"], l["value"]) for l in lines[1:]] == [
        (" ", f"a{char}b\n"),
        ("-", "c\n"),
        ("+", "C\n"),
    ]
    assert split_lines(f"a{char}b\n\nc\n") == [f"a{char}b", "", "c"]
    assert len(pygments_render_lines(f"a{char}b\nc\n", "markdown")) == 2


def test_diff_side_by_side():
    lines = diff_content("a\nb\nc\nx\n", "a\nB\nB2\nc\n")
    rows = diff_side_by_side(lines)

    def cell(line):
        return (line["type"], line["value"]) if line else None

    assert rows[0] == {"hunk": "@@ 1,4 1,4 @@"}
    assert [(cell(r["left"]), cell(r["right"])) for r in rows[1:]] == [
        ((" ", "a\n"), (" ", "a\n")),
        (("-", "b\n"), ("+", "B\n")),
        (None, ("+", "B2\n")),
        ((" ", "c\n"), (" ", "c\n")),
        (("-", "x\n"), None),
    ]
    assert diff_side_by_side([]) == []


def test_diff_side_by_side_html():
    lines = diff_content("a <b>\nsome text\nc\n", "a <b>\nsome new text\n")
    html_a = ["A", "B", "C"]
    rows = diff_side_by_side_html(lines, html_a=html_a)
    assert rows[0] == {"hunk": "@@ 1,3 1,2 @@"}
    # unchanged lines use the highlighted html if given
    assert rows[1] == {
        "left": {"number": 1, "style": "", "html": "A", "partial": False},
        "right": {
            "number": 1,
            "style": "",
            "html": "a &lt;b&gt;",
            "partial": False,
        },
        "context": True,
    }
    # changed lines are compared word by word and marked as partial
    assert rows[2]["context"] is False
    assert rows[2]["left"]["html"] == "some text"
    assert rows[2]["right"]["html"] == (
        'some <span class="diff-word added">new </span>text'
    )
    assert rows[2]["left"]["partial"] is True
    assert rows[2]["right"]["partial"] is True
    # removed lines without a counterpart
    assert rows[3]["left"] == {
        "number": 3,
        "style": "removed",
        "html": "C",
        "partial": False,
    }
    assert rows[3]["right"] is None


def test_diff_side_by_side_html_replaced_line():
    lines = diff_content(
        "This line will be replaced completely.\n",
        "Something totally different written here instead.\n",
    )
    rows = diff_side_by_side_html(lines)
    # a completely changed line is not compared word by word
    assert rows[1]["left"]["partial"] is False
    assert rows[1]["right"]["partial"] is False
    assert "diff-word" not in rows[1]["left"]["html"]
    assert "diff-word" not in rows[1]["right"]["html"]


def test_diff_words():
    assert diff_words("a <b> simple wiki", "a <b> small wiki") == (
        'a &lt;b&gt; <span class="diff-word removed">simple</span> wiki',
        'a &lt;b&gt; <span class="diff-word added">small</span> wiki',
    )
    # only the added words are marked, the removed side has none
    assert diff_words("Donec arcu vel.", "Donec arcu vel. Abc.") == (
        "Donec arcu vel.",
        'Donec arcu vel.<span class="diff-word added"> Abc.</span>',
    )
    # lines without much in common are not compared word by word
    assert diff_words("completely different", "nothing alike here") is None
    # matching whitespace doesn't make different lines look alike
    assert (
        diff_words(
            "This line will be removed entirely.",
            "A brand new line added by the draft.",
        )
        is None
    )
    assert diff_words("", "") is None


def test_natural_sort_key():
    from otterwiki.util import natural_sort_key

    expected = [
        "Page 0",
        "Page 1",
        "Page 1.1",
        "Page    1.2",
        "Page 01.10",
        "Page 1.10.1",
        "Page 1.11a",
        "Page  2",
        "Page 2.1",
        "Page\t\t2_2",
        "Page 2.10_0",
        "Page 2.10_1",
        "Page 2_11_",
        "Page\t3",
        "Page 04",
        "Page 10",
    ]
    assert sorted(reversed(expected), key=natural_sort_key) == expected
    assert (
        sorted(
            expected[::3] + expected[1::3] + expected[2::3],
            key=natural_sort_key,
        )
        == expected
    )

    assert natural_sort_key("Page 9") < natural_sort_key("Page 10")
    # case is ignored
    assert sorted(["b", "A", "a10", "a2"], key=natural_sort_key) == [
        "A",
        "a2",
        "a10",
        "b",
    ]
    # whitespace runs compare like a single space (only the tie-breaker differs)
    assert (
        natural_sort_key("Page\t3")[0]
        == natural_sort_key("Page   3")[0]
        == natural_sort_key("page 3")[0]
    )
    # "_" and "." are treated the same
    assert natural_sort_key("a_1")[0] == natural_sort_key("a.1")[0]


def test_natural_path_key():
    from otterwiki.util import natural_path_key

    paths = [
        "Stage 10.md",
        "Stage 1/Sub 10.md",
        "Stage 2.md",
        "Stage 1.md",
        "Stage 1/Sub 2.md",
    ]
    assert sorted(paths, key=natural_path_key) == [
        "Stage 1.md",
        "Stage 1/Sub 2.md",
        "Stage 1/Sub 10.md",
        "Stage 2.md",
        "Stage 10.md",
    ]


def test_natural_sort_key_number_before_its_subnumbers():
    from otterwiki.util import natural_sort_key

    expected = [
        "Stage 1: Test",
        "Stage 2: Test",
        "Stage 2_5_: Test",
        "Stage 2.6: Test",
        "Stage 3: Test",
        "Stage 10: Test",
    ]
    assert sorted(reversed(expected), key=natural_sort_key) == expected
    # anything after a number sorts before a "." or "_" joining it to the next
    assert sorted(["Page 1.1", "Page 1a", "Page 1"], key=natural_sort_key) == [
        "Page 1",
        "Page 1a",
        "Page 1.1",
    ]
    # a "." that doesn't join two numbers is ordinary text
    assert natural_sort_key("v1.") < natural_sort_key("v1.2")
    assert natural_sort_key("v1.a") < natural_sort_key("v1.2")
