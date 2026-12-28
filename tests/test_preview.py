#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai

import bs4
import re
from otterwiki.renderer import render

markdown_example = """# Header

Bla Bla.

```bash
WORLD="World"
echo "Hello $WORLD"
```

- a
- b
- c

1. one
2. two
3. three

| column1 | column2 |
|---------|---------|
| row11   | row21   |
| row12   | row22   |
| row13   | row23   |

Inline math: `$a^2+b^2=c^2$`

Math block:
```math
a^2+b^2=c^2
```

---

> This is a quote.
> It can span multiple lines!
>> And multiple levels.
>> *With markdown syntax.*


[[WikiPage]]

[[Text to display|WikiPage]]

[Example Link with text](http://example.com)


:::danger
Test
:::

"""

"""
<span class=".highlight nb">echo</span> <span class=".highlight s2">&quot;Hello </span><span class=".highlight nv">$WORLD</span><span class=".highlight s2">&quot;</span>
"""


def test_preview(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    data = p.preview(content=markdown_example, cursor_line=1)
    assert render.htmlcursor in data['preview_content']


def test_preview_all(create_app, req_ctx):
    whitespace = re.compile(r"\s+")
    markdown_arr = markdown_example.splitlines()
    html_example, _, _ = render.markdown(markdown_example)
    html_example_soup = bs4.BeautifulSoup(html_example, "html.parser")
    from otterwiki.wiki import Page

    p = Page("test")
    data = p.preview(content=markdown_example, cursor_line=1)
    preview_soup = bs4.BeautifulSoup(
        data['preview_content'].replace(render.htmlcursor, ""), "html.parser"
    )
    preview_soup = preview_soup.find("div", {"class": "page"})
    assert preview_soup
    for element in html_example_soup:
        assert str(element) in str(preview_soup)
    assert render.htmlcursor in data['preview_content']
    # check every cursor line
    for i, md_line in enumerate(markdown_example.splitlines(), start=1):
        data = p.preview(content=markdown_example, cursor_line=i)
        assert render.htmlcursor.strip() in data['preview_content']
        # clean cursor and newlines
        preview_soup = bs4.BeautifulSoup(
            data['preview_content']
            .replace(render.htmlcursor, "")
            .replace(render.htmlcursor.strip(), ""),
            "html.parser",
        )
        # remove all the whitespace (the htmlcursor leaves annoying artifatcs)
        preview_soup = preview_soup.find("div", {"class": "page"})
        preview_html = whitespace.sub("", str(preview_soup))
        # and check if everything made it into html
        for element in html_example_soup:
            if not element:
                continue
            element = whitespace.sub("", str(element))
            if not len(element):
                continue
            # assert str(element).strip() in str(preview_soup)
            assert str(element) in preview_html


def test_preview_list_bug(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    content = """Zeile
1. eins
2. zwei
3. drei"""
    data = p.preview(content=content, cursor_line=5)
    assert "<li>eins" in data['preview_content']
    assert "<li>zwei" in data['preview_content']
    assert "<li>drei" in data['preview_content']


def test_preview_italic_bug(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    content = """# Header

_A paragraph_"""
    data = p.preview(content=content, cursor_line=3)
    assert "<em>A paragraph</em>" in data['preview_content']
    soup = bs4.BeautifulSoup(data['preview_content'], "html.parser").find("em")
    assert soup
    text = soup.text.strip()
    assert "A paragraph" == text


def test_preview_cursor_in_codeblock(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    content = """# Header

    ```
    code in block
    ```
    """
    data = p.preview(content=content, cursor_line=2)
    soup = bs4.BeautifulSoup(str(data['preview_content']), "html.parser").find(
        "pre"
    )
    assert soup
    text = soup.text.strip("`\n")
    # the "  " are an artifact from the html cursor and expected
    assert "code in block  " == text


def test_preview_cursor_in_abbr(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    content = """*[HTML]: Hypertext Markup Language
*[CSS]: Cascading Style Sheets

HTML and CSS are essential web technologies.
"""

    data = p.preview(content=content, cursor_line=0)
    assert data and data['preview_content']
    soup = bs4.BeautifulSoup(str(data['preview_content']), "html.parser").find(
        "div", class_="page"
    )
    assert soup and soup.text
    # the "   " are an artifact from the html cursor and expected
    assert "HTML and   CSS are essential web technologies." in soup.text


def test_preview_cursor_in_images(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    # pasting a bunch of images: the lines end with ')' and have no
    # trailing word, the cursor must still land in the image block and
    # not jump to the top of the document
    content = """# Header

Some intro paragraph.

![img1](/a/image1.png)
![img2](/a/image2.png)
![img3](/a/image3.png)
"""
    data = p.preview(content=content, cursor_line=6)
    assert data and data['preview_content']
    assert render.htmlcursor in data['preview_content']
    # the cursor must be placed in the paragraph holding the images,
    # not prepended at the top of the document
    soup = bs4.BeautifulSoup(str(data['preview_content']), "html.parser")
    cursor = soup.find("span", {"id": "otterwiki_cursor"})
    assert cursor
    parent = cursor.find_parent("p")
    assert parent and parent.find("img")


def test_preview_cursor_in_links(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    # pasting links in a list: the lines end with ')' and have no
    # trailing word, the cursor must still land in the list and not jump
    # to the top of the document
    content = """# Header

Some intro paragraph.

- [link1](http://example.com/one)
- [link2](http://example.com/two)
- [link3](http://example.com/three)
"""
    data = p.preview(content=content, cursor_line=6)
    assert data and data['preview_content']
    assert render.htmlcursor in data['preview_content']
    # the cursor must be placed in the list item holding the link,
    # not prepended at the top of the document
    soup = bs4.BeautifulSoup(str(data['preview_content']), "html.parser")
    cursor = soup.find("span", {"id": "otterwiki_cursor"})
    assert cursor
    parent = cursor.find_parent("li")
    assert parent and parent.find("a")


def test_preview_cursor_autolink_in_alert(create_app, req_ctx):
    from otterwiki.wiki import Page

    p = Page("test")
    # the cursor magic word ends up in the href of the autolink, which
    # must not break the closing tags of the alert block (issue #595)
    content = """# Alert block issue

> [!NOTE]
> Some note.
>
> See: https://otterwiki.com

Some text.
"""
    data = p.preview(content=content, cursor_line=4)
    assert data and data['preview_content']
    html = str(data['preview_content'])
    assert html.count(render.htmlcursor) == 1
    soup = bs4.BeautifulSoup(html, "html.parser")
    alert = soup.find("div", {"class": "quote-alert"})
    assert alert
    assert "Some text." not in alert.text
    assert alert.find("a", {"href": "https://otterwiki.com"})


def test_preview_cursor_codeblock_with_language(create_app, req_ctx):
    from otterwiki.util import cursormagicword
    from otterwiki.wiki import Page

    p = Page("test")
    # the cursor magic word must not show up in the preview, when the
    # cursor is placed on a code block with a language (issue #607)
    content = """# Broken code syntax - cursor magic word

```css
a.sample {
    color: black;
}
```
"""
    for cursor_line in range(len(content.splitlines()) + 1):
        data = p.preview(content=content, cursor_line=cursor_line)
        assert data and data['preview_content']
        html = str(data['preview_content'])
        assert cursormagicword not in html
        assert html.count(render.htmlcursor.strip()) == 1


def test_preview_cursor_magicword_in_attribute(create_app, req_ctx):
    from otterwiki.util import cursormagicword
    from otterwiki.wiki import Page

    p = Page("test")
    # the cursor magic word in the content must not break out of an
    # attribute that contains a "<"
    content = (
        '<p title="'
        + cursormagicword
        + '<img src=x onerror=alert(1)>">x</p>\nhello\n'
    )
    for cursor_line in range(3):
        data = p.preview(content=content, cursor_line=cursor_line)
        html = str(data['preview_content'])
        soup = bs4.BeautifulSoup(html, "html.parser")
        assert soup.find("img") is None
        assert cursormagicword not in html
        assert html.count(render.htmlcursor.strip()) == 1


def test_preview_cursor_in_multiline_attribute(create_app, req_ctx):
    from otterwiki.util import cursormagicword
    from otterwiki.wiki import Page

    p = Page("test")
    # the cursor is placed after the last word of a line, which can be
    # inside an attribute that spans multiple lines
    content = (
        'first\n<p title="x< c\n<img src=x onerror=alert(1)>">x</p>\n'
        'hello\n'
    )
    for cursor_line in range(4):
        data = p.preview(content=content, cursor_line=cursor_line)
        html = str(data['preview_content'])
        soup = bs4.BeautifulSoup(html, "html.parser")
        assert soup.find("img") is None
        assert soup.find("p", {"title": True})
        assert cursormagicword not in html
        assert html.count(render.htmlcursor.strip()) == 1


def test_text_direction(test_client):
    # the browser detects the direction of the content, see #364
    content = "---\ntags: rtl\n---\n# דף\n\nصفحة\n"
    rv = test_client.post("/Rtl/preview", data={"content": content})
    assert rv.status_code == 200
    soup = bs4.BeautifulSoup(rv.get_json()["preview_content"], "html.parser")
    page = soup.find("div", class_="page")
    assert page and page["dir"] == "auto"
    # the saved page
    rv = test_client.post(
        "/Rtl/save",
        data={"content": content, "commit": "added page"},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    page = bs4.BeautifulSoup(rv.data, "html.parser").find(
        "article", class_="page"
    )
    assert page and page["dir"] == "auto"
    # with its own dir, the frontmatter is not used for the detection
    frontmatter = page.find(id="frontmatter")
    assert frontmatter and frontmatter["dir"] == "ltr"
