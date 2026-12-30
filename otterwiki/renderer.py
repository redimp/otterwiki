#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import re
import mistune
import urllib.parse
from html import unescape
from html.parser import HTMLParser
from bs4 import BeautifulSoup
from bs4.element import Comment, PreformattedString
from markupsafe import Markup, escape
from mistune.plugins.formatting import strikethrough as plugin_strikethrough
from mistune.plugins.table import table as plugin_table, table_in_list
from mistune.plugins.url import url as plugin_url
from mistune.plugins.abbr import abbr as plugin_abbr
from mistune.util import striptags as mistune_striptags
from pygments.formatters import HtmlFormatter
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from otterwiki.mdutils import unique_anchor
from otterwiki.plugins import chain_hooks
from otterwiki.renderer_plugins import (
    mistunePluginAlerts,
    plugin_alerts,
    plugin_fancy_blocks,
    plugin_fold,
    plugin_footnotes,
    plugin_mark,
    plugin_math,
    plugin_spoiler,
    plugin_task_lists,
    plugin_wikilink,
    plugin_frontmatter,
    plugin_frontmatter_title,
    plugin_embeddings,
    plugin_strict_tables,
    plugin_table_gfm_pipes,
)
from otterwiki.util import empty, slugify, split_lines, cursormagicword

#
# patch mistune helpers to support parenthesis-delimited link titles per CommonMark spec.
# mistune 3.2.0 only recognises "title" and 'title' forms; adding (...) fixes link
# reference definitions like: [modeline]: # ( vim: set ft=markdown: )
#
import string as _string

_PUNCTUATION = r"[" + re.escape(_string.punctuation) + r"]"
mistune.helpers.LINK_TITLE_RE = re.compile(  # pyright: ignore
    r"[ \t\n]+("
    r'"(?:\\' + _PUNCTUATION + r'|[^"\x00])*"|'  # "title"
    r"'(?:\\" + _PUNCTUATION + r"|[^'\x00])*'|"  # 'title'
    r"\((?:\\" + _PUNCTUATION + r"|[^()\x00])*\)"  # (title)
    r")"
)


def _pre_copy_to_clipboard_tag():
    return f"""<div class="copy-to-clipboard-outer"><div class="copy-to-clipboard-inner"><button class="btn alt-dm btn-xsm copy-to-clipboard" type="button" aria-label="Copy to clipboard" onclick="otterwiki.copy_to_clipboard(this);"><i class="fa fa-copy" aria-hidden="true"></i></button></div><pre class="copy-to-clipboard code">"""


class CodeHtmlFormatter(HtmlFormatter):
    def wrap(self, source):
        yield 0, _pre_copy_to_clipboard_tag()
        for i, t in source:
            yield i, t
        yield 0, '</pre></div>'


def pygments_render(code, lang, linenumbers=False):
    try:
        lexer = get_lexer_by_name(lang.strip(), stripall=False)
    except ClassNotFound:
        return (
            '\n'
            + _pre_copy_to_clipboard_tag()
            + '%s\n%s</pre></div>\n'
            % (
                mistune.escape(lang),
                mistune.escape(code),
            )
        )
    linenos = "table" if linenumbers else None
    formatter = CodeHtmlFormatter(classprefix=".highlight ", linenos=linenos)
    html = highlight(code, lexer, formatter)
    # make sure wikilinks are not present in the code block
    html = (
        html.replace("&#39;", "&apos;")
        .replace("[", "&#91;")
        .replace("]", "&#93;")
    )
    return html


def pygments_render_lines(code, lang):
    """
    Highlight code and return the html of each line. The spans pygments
    creates are closed at the end of each line, so the lines can be used
    on their own, e.g. in a diff.
    """
    try:
        lexer = get_lexer_by_name(lang.strip(), stripall=False)
    except ClassNotFound:
        return [str(escape(line)) for line in split_lines(code)]
    html = highlight(code, lexer, HtmlFormatter(nowrap=True))
    return split_lines(html)


def hidemagicword(text):
    arr = text.splitlines(True)
    for n, line in enumerate(arr):
        if cursormagicword in line:
            arr[n] = line.replace(cursormagicword, "")
            return n, "".join(arr)
    return None, text


def showmagicword(line, html):
    if line is None:
        return html
    arr = html.splitlines(True)
    arr[line] = cursormagicword + arr[line]
    return "".join(arr)


def parse_custom_allowlist(custom_allowlist: str = None) -> tuple:
    """
    Parse custom allowlist string into tags and attributes dictionaries.
    """
    custom_tags = []
    custom_attributes = {}

    if custom_allowlist and custom_allowlist.strip():
        for item in custom_allowlist.split(','):
            item = item.strip()
            if not item:
                continue

            # to separate tag from attributes
            parts = item.split('[', 1)
            tag_name = parts[0].strip().lower()

            if tag_name:
                custom_tags.append(tag_name)

            if len(parts) > 1:
                attrs_str = parts[1].rstrip(']').strip()
                if attrs_str:
                    attrs = [
                        attr.strip().lower()
                        for attr in attrs_str.split()
                        if attr.strip()
                    ]
                    if attrs:
                        custom_attributes[tag_name] = attrs

    return custom_tags, custom_attributes


# attributes that carry an url and must be checked against the
# allowlist of protocols
URL_ATTRIBUTES = [
    'href',
    'src',
    'poster',
    'action',
    'formaction',
    'data',
    'background',
    'xlink:href',
]

# protocols that must never be reached from an attribute, neither from an
# url attribute nor from an url() inside a style attribute
DANGEROUS_PROTOCOLS = [
    'javascript:',
    'data:',
    'vbscript:',
    'file:',
    'about:',
]

# css constructs that run script or pull in a stylesheet. expression() and
# behavior: are only understood by ancient browsers, -moz-binding: by old
# geckos, but they cost nothing to reject.
DANGEROUS_CSS = [
    'expression(',
    'behavior:',
    '-moz-binding:',
    '@import',
]

# control characters and whitespace: browsers strip TAB, LF and CR from
# urls (and ignore leading/trailing control characters) before resolving
# the protocol, so "jav&#x09;ascript:" is executed as "javascript:".
_URL_STRIP_RE = re.compile(r"[\x00-\x20\x7f]")

# css comments may appear in the middle of a value, e.g. "expr/**/ession("
_CSS_COMMENT_RE = re.compile(r"/\*.*?(?:\*/|$)", re.S)

# css escapes: "\6a" (optionally followed by one whitespace) or "\<char>",
# browsers decode both before they interpret the value, so
# "url(\6a avascript:alert(1))" resolves to "url(javascript:alert(1))"
_CSS_ESCAPE_RE = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?|\\(.)", re.S)

# the target of an url(), quoted or bare
_CSS_URL_RE = re.compile(
    r"url\([ \t\r\n\f]*(?:\"([^\"]*)\"|'([^']*)'|([^)]*))",
    re.I,
)


def normalize_url_for_protocol_check(value: str) -> str:
    """
    Normalize an attribute value the way a browser does before it resolves
    the protocol of an url: decode html entities, drop control characters
    and whitespace, lowercase.

    BeautifulSoup already decodes entities while parsing, the additional
    unescape() guards against values that carry another layer of encoding.
    """
    # decode entities the parser may have left behind, e.g. "&amp;#106;"
    decoded = unescape(value)
    if decoded != value:
        # one more pass, in case of nested encoding
        decoded = unescape(decoded)
    return _URL_STRIP_RE.sub("", decoded).lower()


def _decode_css_escapes(value: str) -> str:
    def replace(m):
        if m.group(1) is not None:
            try:
                return chr(int(m.group(1), 16))
            except ValueError:
                return ""
        return m.group(2)

    return _CSS_ESCAPE_RE.sub(replace, value)


def is_dangerous_style(value: str) -> bool:
    """
    Check the value of a style attribute the way a browser reads it: decode
    html entities and css escapes, drop css comments, then reject script
    constructs and url()s that carry a dangerous protocol.
    """
    # every step below is guarded by a substring check: an ordinary style
    # value like "color:red" carries no entity, escape, comment or url() and
    # must not pay for a regex pass that cannot match anything
    decoded = value
    if "&" in decoded:
        # BeautifulSoup decoded the entities, the extra pass guards against
        # another layer of encoding, as it does for url attributes
        decoded = unescape(decoded)
        if "&" in decoded:
            decoded = unescape(decoded)
    if "\\" in decoded:
        decoded = _decode_css_escapes(decoded)
    # after decoding the escapes, "\2f\2a" has become a comment opener
    if "/*" in decoded:
        decoded = _CSS_COMMENT_RE.sub("", decoded)

    # css ignores whitespace between the parts of a declaration
    stripped = _URL_STRIP_RE.sub("", decoded).lower()
    if any(construct in stripped for construct in DANGEROUS_CSS):
        return True

    if "url(" in stripped:
        for match in _CSS_URL_RE.finditer(decoded):
            url = match.group(1) or match.group(2) or match.group(3) or ""
            normalized = normalize_url_for_protocol_check(url)
            if normalized.startswith(tuple(DANGEROUS_PROTOCOLS)):
                return True

    return False


def has_unparsed_markup(html: str) -> bool:
    """
    Check if html.parser leaves markup in html unparsed, e.g. a tag, comment
    or declaration without its closing ">", or any markup after a "&#" that
    is no character reference. html.parser turns such markup into text, so
    the allowlist never sees it, but the browser parses it as markup.
    """
    parser = HTMLParser(convert_charrefs=False)
    parser.feed(html)
    # feed() keeps what it could not parse in rawdata until close()
    return '<' in parser.rawdata


class _CursorFinder(HTMLParser):
    """
    Find the first place where the word occurs in the html: either inside
    a start tag or inside text. Occurrences in comments and in markup that
    the parser can not complete are ignored.
    """

    def __init__(self, word):
        super().__init__(convert_charrefs=False)
        self.word = word
        self.found = None

    def _offset(self):
        lineno, offset = self.getpos()
        return self.line_starts[lineno - 1] + offset

    def find(self, html):
        self.line_starts = [0] + [
            i + 1 for i, c in enumerate(html) if c == "\n"
        ]
        self.feed(html)
        return self.found

    def handle_starttag(self, tag, attrs):
        text = self.get_starttag_text() or ""
        if self.found is None and self.word in text:
            self.found = ("tag", self._offset())

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        if self.found is None and self.word in data:
            self.found = ("data", self._offset() + data.index(self.word))


def place_cursor(html: str, word: str, cursor: str) -> str:
    """
    Replace the first word in a text node with the cursor html. If the
    word is inside a tag, place the cursor in front of the tag. Remove
    every other occurrence of the word.
    """
    found = _CursorFinder(word).find(html)
    if found is None:
        return html.replace(word, "")
    kind, pos = found
    end = pos + len(word) if kind == "data" else pos
    return html[:pos].replace(word, "") + cursor + html[end:].replace(word, "")


def clean_html(
    html: str, custom_tags: list = None, custom_attributes: dict = None
) -> str:
    """
    Clean HTML using an allowlist approach - only allow safe tags and attributes.
    This prevents XSS attacks via various vectors like:
    - <script> tags
    - Event handlers (onclick, onload, onbegin, etc.)
    - Dangerous protocols (javascript:, data:)
    - Dangerous tags (object, embed, iframe, svg with events, etc.)
    - Dangerous css in style attributes (url(javascript:), expression(), ...)
    """

    # tags and attrs are logically groupped by types
    # fmt: off
    ALLOWED_TAGS = [
        'p', 'br', 'hr', 'span', 'div', 'i',
        'strong', 'em', 'b', 'i', 'u', 's', 'strike', 'del', 'ins', 'sub', 'sup', 'mark', 'small',
        'ul', 'ol', 'li', 'dl', 'dt', 'dd',
        'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'code', 'pre', 'kbd', 'samp', 'var',
        'blockquote', 'q', 'cite',
        'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'caption', 'col', 'colgroup',
        'a', 'img',
        'abbr', 'address', 'time', 'details', 'summary',
        'video', 'audio', 'source',
        'input','label'
    ]

    ALLOWED_ATTRIBUTES = {
        'a': ['href', 'title', 'name', 'id', 'class'],
        'img': ['src', 'alt', 'title', 'width', 'height', 'class'],
        'abbr': ['title'],
        'time': ['datetime'],
        'td': ['colspan', 'rowspan', 'align', 'valign', 'width'],
        'th': ['colspan', 'rowspan', 'align', 'valign', 'scope', 'width'],
        'col': ['span', 'width'],
        'colgroup': ['span', 'width'],
        'table': ['border', 'cellpadding', 'cellspacing', 'width'],
        'video': ['controls', 'width', 'height', 'poster'],
        'source': ['src', 'type'],
        'audio': ['controls', 'src'],
        'input': ['type', 'checked', 'id', 'value'],
        'label': ['for'],
        'span' : ['role'],
        # generic attributes allowed on most tags
        '*': ['id', 'class', 'title', 'style'],
    }
    # fmt: on

    # extend with custom user-defined tags and attributes
    if custom_tags:
        for tag_name in custom_tags:
            if tag_name and tag_name not in ALLOWED_TAGS:
                ALLOWED_TAGS.append(tag_name)

    if custom_attributes:
        for tag_name, attrs in custom_attributes.items():
            if tag_name in ALLOWED_ATTRIBUTES:
                ALLOWED_ATTRIBUTES[tag_name] = (
                    ALLOWED_ATTRIBUTES[tag_name] + attrs
                )
            else:
                ALLOWED_ATTRIBUTES[tag_name] = attrs

    soup = BeautifulSoup(html, 'html.parser')
    _escape = has_unparsed_markup(html)

    # html is returned verbatim, so constructs where html.parser and the
    # browser may disagree must not pass: cdata, doctype, declarations and
    # processing instructions are never needed, comments only when they
    # contain no angle brackets (e.g. <!--><script>..</script>-->)
    for node in [] if _escape else soup.descendants:
        if type(node) is Comment:
            if '<' in node or '>' in node:
                _escape = True
                break
        elif isinstance(node, PreformattedString):
            _escape = True
            break

    for element in [] if _escape else soup.find_all(True):
        if not hasattr(element, 'name') or element.name is None:
            continue

        if element.name.lower() not in ALLOWED_TAGS:
            _escape = True
            break

        if hasattr(element, 'attrs'):
            tag_name_lower = element.name.lower()
            allowed_attrs = ALLOWED_ATTRIBUTES.get(
                tag_name_lower, []
            ) + ALLOWED_ATTRIBUTES.get('*', [])

            for attr_name, attr_value in list(element.attrs.items()):
                attr_name_lower = attr_name.lower()

                if attr_name_lower not in allowed_attrs:
                    _escape = True
                    break

                if attr_name_lower in URL_ATTRIBUTES:
                    if isinstance(attr_value, str):
                        attr_normalized = normalize_url_for_protocol_check(
                            attr_value
                        )
                        for protocol in DANGEROUS_PROTOCOLS:
                            if attr_normalized.startswith(protocol):
                                _escape = True
                                break
                elif attr_name_lower == 'style':
                    if isinstance(attr_value, str) and is_dangerous_style(
                        attr_value
                    ):
                        _escape = True

                if _escape:
                    break

        if _escape:
            break

    if _escape:
        # take no prisoners
        html = escape(html)

    return html


class OtterwikiMdRenderer(mistune.HTMLRenderer):
    toc_count = 0
    toc_tree = []
    toc_anchors = {}

    def __init__(self, env, custom_allowlist=None, *args, **kwargs):
        # escape=False: html entities in text (e.g. &middot;, &#183;) must
        # pass through untouched so the browser renders them; actual html
        # tags are separate inline_html/block_html tokens and stay guarded
        # by clean_html
        kwargs.setdefault("escape", False)
        super().__init__(*args, **kwargs)
        self.env = env
        self.custom_tags, self.custom_attributes = parse_custom_allowlist(
            custom_allowlist
        )

    def inline_html(self, html):
        return clean_html(
            html,
            custom_tags=self.custom_tags,
            custom_attributes=self.custom_attributes,
        )

    def block_html(self, html):
        return clean_html(
            html,
            custom_tags=self.custom_tags,
            custom_attributes=self.custom_attributes,
        )

    def reset_toc(self):
        self.toc_count = 0
        self.toc_tree = []
        self.toc_anchors = {}

    def image(self, text, url="", title=None):
        # text is rendered alt children; strip tags for the alt attribute
        alt = mistune.escape(mistune_striptags(text))
        # escape url and title
        if title:
            title = mistune.escape(title)
        src = mistune.escape_url(self.safe_url(url))

        if not empty(title):
            image_html = (
                '<img src="{}" class="img-fluid" title="{}" alt="{}">'.format(
                    src, title, alt
                )
            )
        else:
            image_html = '<img src="{}" class="img-fluid" alt="{}">'.format(
                src, alt
            )

        processed_html = chain_hooks(
            "renderer_process_image",
            image_html,
            src,
            alt,
            title,
            self.env.get('page'),
        )
        return processed_html

    def link(self, text, url=None, title=None):
        if empty(text):
            # the url is used as visible text, escape it so sequences
            # like &reg are not interpreted as html entities (issue #545)
            text = mistune.escape(url)

        # escape url
        link = mistune.escape_url(self.safe_url(url))

        open_in_new_tab = self.env.get("config", {}).get(
            "OPEN_LINKS_IN_NEW_TAB", False
        )

        attrs = []

        # escape the url again for the html attribute context. escape_url
        # leaves a bare '&' behind (its internal unescape undoes the escaping
        # done by safe_url), which the final BeautifulSoup pass would otherwise
        # decode as an html entity, e.g. a trailing &reg becoming ® (issue #545)
        attrs.append('href="{}"'.format(mistune.escape(link)))

        if title:
            attrs.append('title="{}"'.format(mistune.escape(title)))

        if open_in_new_tab and self.is_external_link(link):
            attrs.append('class=external')
            attrs.append('target=_blank')

        link_html = '<a {}>{}</a>'.format(' '.join(attrs), text)

        processed_html = chain_hooks(
            "renderer_process_link",
            link_html,
            link,
            text,
            title,
            self.env.get('page'),
        )
        return processed_html

    def is_external_link(self, link):
        parsed_link = urllib.parse.urlparse(link)

        return parsed_link.scheme in ('http', 'https')

    def codespan(self, text):
        if len(text) >= 3 and text.startswith("$") and text.endswith("$"):
            # mark that MathJax is required
            if hasattr(self, 'renderer'):
                self.renderer.requires_mathjax = True
            return "\\(" + mistune.escape(text[1:-1]) + "\\)"
        return "<code>" + mistune.escape(text) + "</code>"

    def block_code(self, code, info=None):
        prefix = ""
        linenumbers = False
        if not info or not len(info):
            html = (
                '\n'
                + _pre_copy_to_clipboard_tag()
                + '{}</pre></div>\n'.format(mistune.escape(code))
            )
            return html
        if cursormagicword in info:
            info = info.replace(cursormagicword, "")
            prefix = cursormagicword
        if info[-1] == "=":
            info = info[:-1]
            linenumbers = True
        cursorline, code = hidemagicword(code)
        if info == "math":
            # mark that MathJax is required
            if hasattr(self, 'renderer'):
                self.renderer.requires_mathjax = True
            html = "".join(
                [
                    "\\[{}\\]".format(mistune.escape(line, quote=False))
                    for line in code.strip().splitlines()
                ]
            )
        elif info == "mermaid":
            # mark that Mermaid is required
            if hasattr(self, 'renderer'):
                self.renderer.requires_mermaid = True
            # replace \n with <br/> for convenient diagram writing (and match the github syntax)
            code = code.replace("\\n", "<br/>")
            html = '\n<pre class="mermaid">{}\n</pre>\n'.format(
                escape(code.strip())
            )
            return html
        else:
            html = pygments_render(code, info, linenumbers=linenumbers)
        html = showmagicword(cursorline, html)
        return prefix + html

    def heading(self, text, level, **attrs):
        raw = Markup(text).striptags()
        anchor = unique_anchor(slugify(raw), self.toc_anchors)

        rv = '<h{level} id="{anchor}">{text}<a href="#{anchor}" class="anchor"><i class="fas fa-link"></i></a></h{level}>\n'.format(
            level=level,
            count=self.toc_count,
            text=text,
            anchor=anchor,
        )

        processed_html = chain_hooks(
            "renderer_process_heading",
            rv,
            text,
            level,
            anchor,
            self.env.get('page'),
        )

        self.toc_tree.append((self.toc_count, text, level, raw, anchor))
        self.toc_count += 1
        return processed_html


class OtterwikiBlockParser(mistune.BlockParser):
    # Pattern to detect alert syntax in the first line of a blockquote
    _ALERT_DETECT = re.compile(
        r'\s*\[!(?:' + mistunePluginAlerts.TYPES_WITH_PIPES + r')\]',
        re.I,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    # block rules that parse their content as nested blocks
    NESTING_RULES = (
        'block_quote',
        'list',
        'fancy_block',
        'spoiler_block',
        'fold_block',
        'alert_block',
        'embedding_block',
    )

    def parse(self, state, rules=None):
        # At the nesting limit, remove the rules that nest blocks, so that
        # nested blocks cannot recurse without a limit (RecursionError).
        if state.depth() >= self.max_nested_level:
            rules = [
                r
                for r in (self.rules if rules is None else rules)
                if r not in self.NESTING_RULES
            ]
        return super().parse(state, rules)

    # Pattern to detect fold syntax (>|) in the first line of a blockquote
    _FOLD_DETECT = re.compile(r'\|')

    # Pattern to detect spoiler syntax (>!) in the first line of a blockquote
    _SPOILER_DETECT = re.compile(r'!')

    def _try_redirect(self, token_type, detect_re, m, state):
        """Re-match a blockquote as a different block type.

        When mistune's list parser matches a ``>``-prefixed line as a
        ``block_quote`` break, custom block types (alerts, folds,
        spoilers) are bypassed.  This helper checks whether the quoted
        content actually matches *detect_re* and, if the corresponding
        *token_type* parser is registered, re-scans from the match
        start so the correct parser handles it.
        """
        if token_type not in self._methods:
            return None
        if not detect_re.match(m.group('quote_1')):
            return None
        sc = self.compile_sc([token_type])
        m2 = sc.match(state.src, m.start())
        if m2:
            return self._methods[token_type](m2, state)
        return None

    def parse_block_quote(self, m, state):
        """Override to detect alerts/folds/spoilers matched as blockquotes.

        This handles the case where a blockquote-like pattern (e.g.
        ``> [!TIP]``, ``>|``, ``>!``) is matched by mistune's list
        parser as a ``block_quote`` break, bypassing the dedicated
        scanner.
        """
        for token_type, detect_re in (
            ('alert_block', self._ALERT_DETECT),
            ('fold_block', self._FOLD_DETECT),
            ('spoiler_block', self._SPOILER_DETECT),
        ):
            result = self._try_redirect(token_type, detect_re, m, state)
            if result is not None:
                return result
        return super().parse_block_quote(m, state)

    def parse_indent_code(self, m, state):
        """
        Overrides mistunes rendering to match the v2 convention of keeping a
        single trailing newline on indented code blocks.

        mistune v3 strips all surrounding blank lines via ``code.strip('\\n')``.
        We instead strip only leading blank lines and a single trailing
        newline, which matches the v2 convention (#212) while correctly
        preserving blank lines *inside* the block (#566). Using mistune's full
        scanner match (``m.group(0)``) instead of a custom regex avoids
        truncating the block at whitespace-only lines.
        """
        raw = m.group(0)
        text = mistune.block_parser.expand_leading_tab(raw)
        code = mistune.block_parser._INDENT_CODE_TRIM.sub(  # pyright: ignore
            '', text
        )
        code = code.lstrip('\n')
        if code.endswith('\n'):
            code = code[:-1]
        state.append_token(
            {"type": "block_code", "raw": code, "style": "indent"}
        )
        return m.end()


class OtterwikiInlineParser(mistune.InlineParser):
    def __init__(self, env, hard_wrap=False):
        super().__init__(hard_wrap=hard_wrap)
        self.env = env

    def parse_codespan(self, m, state):
        # Override: replace only newlines with spaces (not multiple spaces),
        # preserving internal whitespace beyond what the standard parser strips.
        marker = m.group(0)
        pattern = re.compile(r"(.*?[^`])" + marker + r"(?!`)", re.S)
        pos = m.end()
        m2 = pattern.match(state.src, pos)
        if m2:
            end_pos = m2.end()
            code = m2.group(1)
            # Replace newlines with spaces (our custom behaviour)
            code = re.sub(r'\n+', ' ', code)
            state.append_token({"type": "codespan", "raw": code})
            return end_pos
        else:
            state.append_token({"type": "text", "raw": marker})
            return pos

    def parse_link(self, m, state):
        # Call the standard v3 link parser first
        result = super().parse_link(m, state)
        if result is None:
            return result
        # Post-process: if the last token is a link/image with a ./relative URL,
        # prepend the PAGE_URL
        page_url = self.env.get("PAGE_URL")
        if page_url and state.tokens:
            last = state.tokens[-1]
            if last.get("type") in ("link", "image") and last.get("attrs"):
                url = last["attrs"].get("url", "")
                if url.startswith("./"):
                    last["attrs"]["url"] = page_url + "/" + url
        return result


class OtterwikiMdParser(mistune.Markdown):
    def __init__(
        self, renderer, block=None, inline=None, plugins=None, env={}
    ):
        self.env = env
        super().__init__(
            renderer=renderer, block=block, inline=inline, plugins=plugins
        )


class OtterwikiRenderer:
    def __init__(self, config={}):
        self.env = {
            "config": config,
        }
        self.requires_mermaid = False
        self.requires_mathjax = False
        self.requires_datatables = True

        custom_allowlist = (
            config.get('RENDERER_HTML_ALLOWLIST', '').strip() or None
        )
        self.md_renderer = OtterwikiMdRenderer(
            env=self.env, custom_allowlist=custom_allowlist
        )

        # set reference to renderer in md_renderer for library requirement tracking
        self.md_renderer.renderer = self
        self.inline_parser = OtterwikiInlineParser(
            env=self.env, hard_wrap=False
        )
        self.block_parser = OtterwikiBlockParser()

        self.mistune = OtterwikiMdParser(
            renderer=self.md_renderer,
            inline=self.inline_parser,
            block=self.block_parser,
            plugins=[
                plugin_table,
                plugin_strict_tables,
                plugin_table_gfm_pipes,
                plugin_url,
                plugin_strikethrough,
                plugin_task_lists,
                plugin_footnotes,
                plugin_mark,
                plugin_fancy_blocks,
                plugin_spoiler,
                plugin_fold,
                plugin_math,
                plugin_alerts,
                plugin_wikilink,
                plugin_frontmatter,
                plugin_frontmatter_title,
                plugin_abbr,
                plugin_embeddings,
            ],
            env=self.env,
        )
        self.lastword = re.compile(r"([a-zA-Z\-0-9\.]+)$")
        # lines that end with renderable content but no trailing word to
        # attach the cursor to (e.g. pasted images or links in a list);
        # the cursor is appended at the end of such lines
        self.contentlines = [
            re.compile(r"!\[[^\]]*\]\([^)]*\)\s*$"),  # image
            re.compile(r"\[[^\]]*\]\([^)]*\)\s*$"),  # link
        ]
        self.htmlcursor = " <span id=\"otterwiki_cursor\"></span> "
        # thanks to https://github.com/lepture/mistune/issues/158#issuecomment-830481284
        # we can enable tables in lists
        table_in_list(self.mistune)

    def markdown(self, text, cursor=None, **kwargs):
        self.md_renderer.reset_toc()
        self.requires_mermaid = False
        self.requires_mathjax = False
        # do the preparsing
        text = chain_hooks("renderer_markdown_preprocess", text)
        # to avoid that preparsing removes the trailing newline and to be
        # able to deal with manually committed files that lack the trailing newline
        # we add one in case it is missing
        if len(text) < 1 or text[-1] != "\n":
            text += "\n"

        # add cursor position
        if cursor is not None:
            # the cursor must be the only magic word in the text
            text = text.replace(cursormagicword, "")
            text_arr = text.splitlines()
            try:
                line = min(len(text_arr) - 1, int(cursor) + 1)
            except ValueError:
                line = 0
            # find a line to place the cursor
            while line > 0 and (
                (
                    not len(self.lastword.findall(text_arr[line])) > 0
                    and not any(
                        p.search(text_arr[line]) for p in self.contentlines
                    )
                )
                or text_arr[line].startswith(
                    "---"
                )  # --- (hr) needs extra space
            ):
                line -= 1
            if line > 0:
                if len(self.lastword.findall(text_arr[line])) > 0:
                    # add empty span after the last word of the edited line
                    text_arr[line] = self.lastword.sub(
                        r"\1{}".format(cursormagicword),
                        text_arr[line],
                        count=1,
                    )
                else:
                    # no trailing word (e.g. a line ending with an image
                    # or link), append the cursor right after it
                    text_arr[line] = text_arr[line] + cursormagicword
                text = "\n".join(text_arr)
        else:
            line = 0

        # store extra kwargs in environment
        for k, v in kwargs.items():
            self.env[k.upper()] = v
        html = self.mistune(text)
        # clean extra kwargs from environment
        for k, v in kwargs.items():
            del self.env[k.upper()]
        # generate the toc
        toc = self.md_renderer.toc_tree.copy()
        if cursor is not None and line > 0:
            # replace the magic word with the cursor span. The magic word
            # can end up inside a tag, e.g. in the href of an autolink or
            # in an attribute of inline html. Then the cursor is placed
            # in front of the tag.
            html = place_cursor(html, cursormagicword, self.htmlcursor)
        elif cursor is not None:
            html = self.htmlcursor + html

        html = chain_hooks("renderer_html_postprocess", html)

        # clean magicword out of toc
        toc = [
            (
                a,
                b.replace(cursormagicword, ""),
                c,
                d.replace(cursormagicword, ""),
                e,
            )
            for (a, b, c, d, e) in toc
        ]

        # make sure the page content is clean html.
        # we shove it through BeautifulSoup.prettify this will get rid
        # of wrong placed tags, too many closed tags and so on.
        soup = BeautifulSoup(html, 'html.parser')
        html = str(soup)

        return (
            html,
            toc,
            {
                'requires_mermaid': self.requires_mermaid,
                'requires_mathjax': self.requires_mathjax,
                'requires_datatables': self.requires_datatables,
            },
        )


# unconfigured renderer for testing and rendering about()
render = OtterwikiRenderer()
