#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import csv
import fnmatch
import io
import re
import threading
import urllib.parse
import json

from otterwiki.plugins import (
    hookimpl,
    plugin_manager,
    call_hook,
    EmbeddingArgs,
)
from bs4 import BeautifulSoup
from otterwiki.util import sha256sum
import mistune

"""
The default Embeddings are implemented as Plugins via pluggy despite of
being part of An Otter Wikis core.
"""


def _style_attr(styles):
    """Build a safe ` style="..."` attribute from CSS fragments.

    The joined value is HTML-escaped so user supplied input (e.g. the
    `|style=` option) cannot break out of the attribute and inject
    arbitrary markup or scripts. Escaped quotes are still interpreted as
    quotes inside a CSS value by the browser, so legitimate CSS keeps
    working.

    The value gets the same check as a style attribute in raw html. The
    joined value is checked, since a css comment can span two fragments.
    If the check fails the attribute is dropped, the content stays.
    """
    from otterwiki.renderer import is_dangerous_style

    styles = [s for s in styles if s]
    if not styles:
        return ""
    value = ";".join(styles)
    if is_dangerous_style(value):
        return ""
    return f' style="{mistune.escape(value)}"'


# a bare renderer instance, only used for its safe_url() helper below
_url_safety = mistune.HTMLRenderer()


def _safe_attr_url(url):
    """Return *url* safe to interpolate into an HTML src/href attribute.

    Harmful protocols (``javascript:``, ``data:``, ...) are neutralised and
    the value is escaped so a crafted value (e.g. an ImageFrame/Video
    ``|src=`` read from ``options_raw``) cannot break out of the attribute
    and inject event handlers. Mirrors OtterwikiMdRenderer's handling of
    link URLs: escape_url leaves a bare '&' behind, so without the final
    escape an entity like ``javascript&#58;`` would pass safe_url() and be
    decoded to a harmful protocol later.
    """
    return mistune.escape(mistune.escape_url(_url_safety.safe_url(url)))


class DatatableEmbedding:
    @hookimpl
    def info(self):
        return (
            "DataTable",
            "Renders sort-, search and pageable tables.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help_category_prelude(self, category):
        if category != self.info()[2]:
            return None
        return (
            "Embeddings are additions to the standard markdown syntax"
            " in An Otter Wiki. They provide capabilities beyond basic"
            " markdown, such as special layout elements, enhanced"
            " features, and entirely new functionality."
            " <br/><span class=\"text-secondary-dm bg-secondary-lm\">"
            "Embeddings are an experimental feature and subject to"
            " change.</span>\n\n"
            "<h4>Usage</h4>\n\n"
            "An embedding starts with <code>{{"
            "<em>EmbeddingName</em></code> and ends with"
            " <code>}}</code>. Between the opening and closing"
            " braces you can pass **options** and **args**.\n\n"
            "**Options** are key-value pairs separated by"
            " `|` in the form"
            " `|key=value`. "
            "Each option starts with a `|` followed by"
            " the key, an `=` and the value.\n\n"
            "**Args** are any remaining lines that are not options."
            " They form the body content of the embedding and can"
            " contain regular markdown.\n\n"
            "```\n"
            "{{EmbeddingName\n"
            "|option1=value1\n"
            "|option2=value2\n"
            "args content (markdown)\n"
            "}}\n"
            "```\n"
            "**Escaping:** Use <code>\\\\|</code> to include a"
            " literal <code>|</code> in a key, value, or args."
            " Use <code>\\\\=</code> to include a literal"
            " <code>=</code> in a key.\n\n"
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "datatable":
            return None

        return """
<div class="row mb-10">
The DataTable Embedding is for turning markdown tables into datatables that can be paginated, search and sorted.
<div class="col-md-8 col-sm-12">

```
{{datatable
|paging=false
|perPage=42
|searchable=false
|sortable=true
|fixedHeight=True
|caption=Python Stable
| Version | Released   |
| -------:| ---------- |
|    3.13 | 2024-10-07 |
|    3.12 | 2023-10-02 |
|    3.11 | 2022-10-24 |
|    3.10 | 2021-10-04 |
|     3.9 | 2020-10-05 |
|     3.8 | 2019-10-14 |
|     3.7 | 2018-06-27 |
|     3.0 | 2008-12-03 |
}}
```

</div><div class="col-md-4 col-sm-12 pl-20" style="padding-top:10px;">

{{datatable
|paging=true
|perPage=5
|searchable=false
|fixedHeight=True
|caption=Python Stable
| Version | Released   |
| -------:| ---------- |
|    3.13 | 2024-10-07 |
|    3.12 | 2023-10-02 |
|    3.11 | 2022-10-24 |
|    3.10 | 2021-10-04 |
|     3.9 | 2020-10-05 |
|     3.8 | 2019-10-14 |
|     3.7 | 2018-06-27 |
|     3.0 | 2008-12-03 |
}}

</div></div>

<div class="row mb-10">
CSV attachments can also be rendered as datatables:
<div class="col-md-8 col-sm-12">

```
{{datatable
|src=data.csv
|delimiter=;
|quotechar="
|header=true
|columns=1,3
|headers=Name,Score
|caption=My Data
}}
```

</div><div class="col-md-4 col-sm-12 pl-20">

Options specific to CSV:
- `src`: filename of a CSV attachment on the page
- `delimiter` field delimiter, default `;`
- `quotechar` character used to quote fields, default `"`
- `header` use first row as column headers (default `true`)
- `columns` comma-separated list of columns to include, given as 1-based indices (`1` = first column) or header names
- `column0` same as `columns`, but using 0-based indices (`0` = first column); ignored if `columns` is set
- `headers` comma-separated list of column header labels (overrides CSV headers)

</div></div>
"""

    str_options = ["caption"]
    int_options = ["perPage"]
    bool_options = ["searchable", "fixedHeight", "sortable", "paging"]

    # FIXME: abusing renderer_markdown_preprocess, we might need another hook
    @hookimpl
    def renderer_markdown_preprocess(self, md: str) -> str:
        self.datatables = {}
        return md

    @hookimpl
    def page_render_context(self, page, preview: bool):
        self.page = page

    def _csv_to_html_table(self, args: EmbeddingArgs) -> str:
        """Build an HTML table string from a CSV page attachment."""
        from otterwiki.wiki import Attachment

        src = args.options_raw.get('src', None)
        if not src:
            return ''

        # Reject path traversal early with a clear message. Attachment paths
        # are always relative to a page's attachment directory, so a `..`
        # component can only be an attempt to escape the repository.
        if '..' in src.replace('\\', '/').split('/'):
            raise ValueError(
                f'datatable: invalid src "{src}", path traversal is not'
                ' allowed.'
            )

        delimiter = args.options.get(
            'delimiter',
            args.options.get('sep', args.options.get('separator', ';')),
        )
        quotechar = args.options_raw.get('quotechar', '"')
        use_header = args.get_flag('header', True)
        columns_opt = args.options.get('columns', None)
        column0_opt = args.options.get('column0', None)
        headers_opt = args.options.get('headers', None)
        if delimiter == "\\t":
            delimiter = "\t"

        if src.startswith("/"):
            # absolute: /pagepath/filename — attachment from another page
            parts = src.lstrip("/").rsplit("/", 1)
            if len(parts) != 2:
                raise ValueError(
                    f'datatable: invalid absolute src "{src}",'
                    f' expected /pagepath/filename.'
                )
            att_pagepath, att_filename = parts
        else:
            # relative: attachment on the current page
            page = getattr(self, 'page', None)
            if page is None:
                raise ValueError('no page context available.')
            att_pagepath = page.pagepath
            att_filename = src

        attachment = Attachment(att_pagepath, att_filename)
        if not attachment.exists():
            raise ValueError(f'csv attachment "{src}" not found.')
        try:
            with open(
                attachment.abspath, 'r', encoding='utf-8-sig', newline=''
            ) as f:
                content = f.read()
        except OSError:
            # the exception text contains the absolute path
            raise ValueError(f'csv attachment "{src}" can not be read.')

        reader = csv.reader(
            io.StringIO(content), delimiter=delimiter, quotechar=quotechar
        )
        rows = list(reader)

        if not rows:
            return '<table></table>'

        if use_header:
            header_row = rows[0]
            data_rows = rows[1:]
        else:
            header_row = None
            data_rows = rows

        # Determine which columns to include
        n_cols = len(
            header_row
            if header_row is not None
            else (data_rows[0] if data_rows else [])
        )
        all_indices = list(range(n_cols))

        # `columns` uses 1-based indices, `column0` uses 0-based indices;
        # `columns` takes precedence if both are set.
        if columns_opt is not None:
            col_spec_str, index_offset = columns_opt, 1
        elif column0_opt is not None:
            col_spec_str, index_offset = column0_opt, 0
        else:
            col_spec_str, index_offset = None, 1

        if col_spec_str:
            col_specs = [c.strip() for c in col_spec_str.split(',')]
            try:
                col_indices = [int(c) - index_offset for c in col_specs]
            except ValueError:
                # column names — requires a header row
                if header_row is not None:
                    col_indices = [
                        header_row.index(name)
                        for name in col_specs
                        if name in header_row
                    ]
                else:
                    col_indices = all_indices
        else:
            col_indices = all_indices

        # Override display headers
        if headers_opt:
            override_headers = [h.strip() for h in headers_opt.split(',')]
        else:
            override_headers = None

        html = '<table>\n'

        if use_header or override_headers:
            html += '<thead><tr>'
            if override_headers:
                for h in override_headers:
                    html += f'<th>{mistune.escape(h)}</th>'
            elif header_row is not None:
                for i in col_indices:
                    cell = header_row[i] if 0 <= i < len(header_row) else ''
                    html += f'<th>{mistune.escape(cell)}</th>'
            html += '</tr></thead>\n'

        html += '<tbody>\n'
        for row in data_rows:
            html += '<tr>'
            for i in col_indices:
                cell = row[i] if 0 <= i < len(row) else ''
                html += f'<td>{mistune.escape(cell)}</td>'
            html += '</tr>\n'
        html += '</tbody>\n</table>\n'

        return html

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() != "datatable":
            return None

        src = args.options.get('src', None)
        if src:
            body = self._csv_to_html_table(args)
        else:
            body = "\n".join(args.args)

        # default options
        options = {
            "perpage": "25",
            "fixedheight": "true",
            "sortable": "true",
        }
        # collect options
        for k, v in args.options.items():
            # all lowercase
            if k.lower() in [
                x.lower()
                for x in self.bool_options
                + self.str_options
                + self.int_options
            ]:
                options[k.lower()] = v

        # find all tables
        soup = BeautifulSoup(body, 'html.parser')
        for table in soup.find_all('table'):
            id = ""
            while id == "" or id in self.datatables:
                id = sha256sum(str(table) + str(id))[:10]
            self.datatables[id] = options
            # add the id to the html table element
            table['id'] = f"s-dt-{id}"
        # after modifying the table, turn back into html
        return str(soup)

    @hookimpl
    def renderer_javascript(self) -> str | None:
        if not self.datatables or len(self.datatables) < 0:
            return None

        script = ""
        # add js block
        for id, options in self.datatables.items():
            # default values
            perPageSelect = {25: "25", 50: "50", 100: "100", 0: "All"}
            # add perPage value to perPageSelect if set
            try:
                add_page = int(options.get("perpage"))
                perPageSelect[add_page] = str(add_page)
            except ValueError:
                pass
            # glue perPageSelect into jsoptions
            jsoptions = [
                f"perPageSelect: ["
                + ",".join(
                    f"[\"{perPageSelect[k]}\", {k}]"
                    for k in sorted(perPageSelect.keys())
                )
                + "]"
            ]
            for bool_option in self.bool_options:
                if options.get(bool_option.lower(), None):
                    value = (
                        "true"
                        if options.get(bool_option.lower(), "").lower()
                        in ["yes", "true", "1", "y"]
                        else "false"
                    )
                    jsoptions.append(f"{bool_option}: {value}")
            for str_option in self.str_options:
                if options.get(str_option.lower(), None):
                    val = mistune.escape(options.get(str_option.lower()))
                    jsoptions.append(f"{str_option}: {json.dumps(val)}")
            for int_option in self.int_options:
                if options.get(int_option.lower(), None):
                    try:
                        jsoptions.append(
                            f"{int_option}: {int(options.get(int_option.lower()))}"
                        )
                    except ValueError as e:
                        print(e)
                        pass
            script += f"""
let options_{id} = {{{", ".join(jsoptions)}}};
try {{
    let datatable_{id} = new simpleDatatables.DataTable("#s-dt-{id}", options_{id});
}} catch (error) {{
    console.error("An Otter Wiki: failed to initialize DataTable #s-dt-{id}:", error);
}}
"""
        return script


class ImageFrameEmbedding:
    @hookimpl
    def info(self):
        return (
            "ImageFrame",
            "Render an image/images in a framed box next to the main content.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "imageframe":
            return None

        return """
<div class="row mb-10">
Display images in frames on the wiki page.
</div><div class="row mb-10">

<div class="col-md-8 col-sm-12">

```
{{ImageFrame
|caption=An Otter Wiki Logo
|width=30%
|position=right/left
|float=right/left
|text-align=center/left/right/justify
|style=custom css
[![](/static/img/otter.png)](/static/img/otter.png)
}}
```

Use `|src=` to embed an attachment directly, with an optional `|alt=` text:

```
{{ImageFrame
|caption=An Otter Wiki Logo
|src=otter.png
|alt=The Otter Wiki logo
}}
```

Use an absolute path to embed an attachment from another page:

```
{{ImageFrame
|src=/OtherPage/otter.png
}}
```

External images can be embedded via a full URL:

```
{{ImageFrame
|src=https://example.com/image.png
|alt=Description
}}
```

</div><div class="col-md-4 col-sm-12" style="padding-top:5px;">

{{ImageFrame
|caption=An Otter Wiki Logo
|width=80%
|position=right
[![](/static/img/otter.png)](/static/img/otter.png)
}}
</div></div>
"""

    @hookimpl
    def page_render_context(self, page, preview: bool):
        self.page = page

    @hookimpl
    def static_css(self):
        return """
div.imageframe-caption {
    border: 1px solid rgba(128, 128, 128, 0.3);
    padding: .5rem;
}
div.imageframe-caption.imageframe-float-right {
    float: right;
    clear: right;
    margin: .5rem 0 .5rem .5rem;
}
div.imageframe-caption.imageframe-float-left {
    float: left;
    clear: left;
    margin: .5rem .5rem 0 .5rem;
}
div.imageframe {
    text-align: center;
    width: 100%;
    font-weight: bold;
}
@media (max-width: 576px) {
    div.imageframe-caption.imageframe-float-right,
    div.imageframe-caption.imageframe-float-left {
        float: none;
        clear: both;
        margin: .5rem 0;
        width: 100% !important;
    }
}
"""

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if (
            embedding.lower() != "imageframe"
            and embedding.lower() != "image frame"
        ):
            return None
        caption = args.options.get("caption", "")
        content = args.options.get("content", "")
        text_align = args.options.get("text-align", None) or args.options.get(
            "align", ""
        )
        position = args.options.get("position", None) or args.options.get(
            "pos", "right"
        )
        floating = args.options.get("float", position)
        if floating.lower() != "left":
            floating = "right"

        userstyle = args.options_raw.get("style", "")
        width = args.options.get("width", "30%")

        src = args.options_raw.get("src", None)
        if src:
            alt = mistune.escape(args.options.get("alt", ""))
            if src.startswith("https://") or src.startswith("http://"):
                # external URL — embed directly
                img_url = src
            else:
                from otterwiki.wiki import Attachment

                if src.startswith("/"):
                    # absolute: /pagepath/filename — attachment from another page
                    parts = src.lstrip("/").rsplit("/", 1)
                    if len(parts) != 2:
                        raise ValueError(
                            f'ImageFrame: invalid absolute src "{src}",'
                            f' expected /pagepath/filename.'
                        )
                    att_pagepath, att_filename = parts
                else:
                    # relative: attachment on the current page
                    page = getattr(self, 'page', None)
                    if page is None:
                        raise ValueError(
                            "ImageFrame |src= requires a page context."
                        )
                    att_pagepath = page.pagepath
                    att_filename = src
                attachment = Attachment(att_pagepath, att_filename)
                if not attachment.exists():
                    raise ValueError(
                        f'ImageFrame: attachment "{src}" not found.'
                    )
                alt = alt or mistune.escape(att_filename)
                img_url = attachment.get_url()
            safe_img_url = _safe_attr_url(img_url)
            content += (
                f'<a href="{safe_img_url}" target="_blank">'
                f'<img src="{safe_img_url}" alt="{alt}" style="width:100%">'
                f'</a>'
            )
        else:
            content += "\n".join(args.args)

        # dynamic per-instance styles only; fixed styles live in static_css()
        inline_styles = []
        if width:
            inline_styles.append(f"width:{width}")
        if text_align:
            inline_styles.append(f"text-align:{text_align}")
        if userstyle:
            inline_styles.append(userstyle)
        style_attr = _style_attr(inline_styles)

        caption_html = (
            f'<div class="imageframe">{caption}</div>' if caption else ""
        )
        return f'<div class="imageframe-caption imageframe-float-{floating}"{style_attr}>{content}{caption_html}</div>'


class VideoEmbedding:
    @hookimpl
    def info(self):
        return (
            "Video",
            "Embed a video from an url or an attachment",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "video":
            return None

        return """<div class="row mb-10">
Embed a video player that supports video and audio playback in your document,
or embed a YouTube video by providing a YouTube URL.
<div class="col-md-8 col-sm-12">

```
{{Video
|width=10%
|muted=false/true
|controls=true/false
|autoplay=false/true
|loop=false/true
|src=/full/path/to/video.mp4
/alternative/full/path/to/video.mp4
}}
```

YouTube URLs (`youtube.com/watch?v=…` or `youtu.be/…`) are rendered as embedded iframes:

```
{{Video
|width=100%
|muted=false/true
|controls=true/false
|autoplay=false/true
|loop=false/true
https://www.youtube.com/watch?v=dQw4w9WgXcQ
}}
```

</div><div class="col-md-4 col-sm-12" style="text-align:right; padding-top:10px;">

{{Video
|width=100%
|muted=true
|controls=true
|autoplay=on
/static/img/otter.mp4
}}

</div></div>
"""

    @staticmethod
    def _get_youtube_id(url: str):
        """Extract YouTube video ID from various URL formats, or return None."""
        parsed = urllib.parse.urlparse(url)
        host = re.sub(r'^(www|m)\.', '', parsed.netloc.lower())
        yt_id = None
        if host == 'youtube.com' or host == 'youtube-nocookie.com':
            if parsed.path.startswith('/embed/') or parsed.path.startswith(
                '/e/'
            ):
                yt_id = parsed.path.split('/')[2]
            else:
                qs = urllib.parse.parse_qs(parsed.query)
                ids = qs.get('v', [])
                yt_id = ids[0] if ids else None
        elif host == 'youtu.be':
            yt_id = parsed.path.lstrip('/')
        # the id is interpolated into an iframe src attribute; reject anything
        # but a plain id so a crafted value cannot break out of the attribute
        if yt_id and re.fullmatch(r'[A-Za-z0-9_-]+', yt_id):
            return yt_id
        return None

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() != "video":
            return None
        # width is read raw and interpolated into an attribute; escape it so
        # a crafted value cannot break out and inject event handlers
        width = mistune.escape(args.options_raw.get("width", "100%"))
        flags = []
        if args.get_flag("controls", True):
            flags.append("controls")
        if args.get_flag("autoplay", False):
            flags.append("autoplay")
        if args.get_flag("muted", True):
            flags.append("muted")
        if args.get_flag("loop", True):
            flags.append("loop")
        src = args.options_raw.get("src", [])
        # first join all args blocks with new lines and split again
        args_list = "\n".join(args.args_raw).splitlines()
        if type(src) is str:
            src = [src] + args_list
        elif type(src) is list:
            src += args_list
        # filter out blank entries (e.g. from empty body)
        src = [s.strip() for s in src if s.strip()]

        if len(src) < 1:
            raise ValueError("No src given.")

        yt_sources = [s for s in src if self._get_youtube_id(s)]
        file_sources = [s for s in src if not self._get_youtube_id(s)]
        if yt_sources and file_sources:
            raise ValueError(
                "Cannot mix YouTube links and file sources in the same Video embedding."
            )

        # Build YouTube embed query params from options
        yt_params = {}
        if not args.get_flag("controls", True):
            yt_params['controls'] = '0'
        if args.get_flag("autoplay", False):
            yt_params['autoplay'] = '1'
        if args.get_flag("muted", True):
            yt_params['mute'] = '1'
        # loop requires playlist=VIDEO_ID; added per-video below

        html_parts = []
        video_sources = ""
        for s in src:
            yt_id = self._get_youtube_id(s)
            if yt_id:
                params = dict(yt_params)
                if args.get_flag("loop", True):
                    params['loop'] = '1'
                    params['playlist'] = yt_id
                qs = ('?' + urllib.parse.urlencode(params)) if params else ''
                html_parts.append(
                    f'<iframe width="{width}" height="315"'
                    f' src="https://www.youtube.com/embed/{yt_id}{qs}"'
                    f' title="YouTube video player" frameborder="0"'
                    f' allow="accelerometer; autoplay; clipboard-write;'
                    f' encrypted-media; gyroscope; picture-in-picture; web-share"'
                    f' referrerpolicy="strict-origin-when-cross-origin"'
                    f' allowfullscreen></iframe>'
                )
            else:
                t = ""
                if s.endswith(".mp4"):
                    t = " type=\"video/mp4\""
                elif s.endswith(".ogg"):
                    t = " type=\"video/ogg\""
                video_sources += f'<source src="{_safe_attr_url(s)}"{t}>\n'

        if video_sources:
            html_parts.append(
                f'<video width="{width}" {" ".join(flags)}>\n'
                f'{video_sources}\n'
                f'Your browser does not support the video tag.\n'
                f'</video>'
            )

        return "\n".join(html_parts)


class InfoBoxEmbedding:
    @hookimpl
    def info(self):
        return (
            "InfoBox",
            "Render structured information next to the main content in a standardized way",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "infobox":
            return None

        return """
<div class="row mb-10">
An element for displaying structured data in a document.
<div class="col-md-8 col-sm-12">

````
{{InfoBox
|caption=Some Caption
|position=right/left
|float=right/left
|width=35%
|text-align=justify
|style=additional inline css
|Random Key=Value
|Answer=42
|Homepage=[otterwiki.com](https://otterwiki.com)
Lorem _ipsum_ dolor sit **amet**, consectetur
adipiscing elit.
```python
#!/usr/bin/env python
markdown=True
```
}}
````

Note: On small screens the box automatically expands to full width regardless of the `width` option.
The optional `|style=` allows additional inline CSS overrides.

</div><div class="col-md-4 col-sm-12" style="padding-top:5px;">

{{InfoBox
|caption=Some Caption
|Random Key=Value
|Answer=42
|width=80%
|text-align=justify
|Homepage=[otterwiki.com](https://otterwiki.com)
Lorem _ipsum_ dolor sit **amet**, consectetur
adipiscing elit.
```python
#!/usr/bin/env python
markdown=True
```
}}
</div></div>
"""

    @hookimpl
    def static_css(self):
        return """
div.infobox {
    border: 1px solid rgba(128, 128, 128, 0.3);
    padding: .5rem;
    background-color: rgba(0, 0, 0, 0.2);
    min-width: 200px;
    max-width: 100%;
}
div.infobox.infobox-float-right {
    float: right;
    clear: right;
    margin: .5rem 0 .5rem .5rem;
}
div.infobox.infobox-float-left {
    float: left;
    clear: left;
    margin: .5rem .5rem 0 .5rem;
}
div.infobox-caption {
    text-align: center;
    width: 100%;
    font-weight: bold;
}
table.infobox {
    width: 100%;
    border: none;
    background: none;
}
table.infobox tr {
    border: none;
}
table.infobox td {
    border: none;
    padding: .5rem;
    overflow-wrap: anywhere;
}
@media (max-width: 768px) {
    div.infobox.infobox-float-right,
    div.infobox.infobox-float-left {
        float: none;
        clear: both;
        margin: .5rem 0;
        width: 100% !important;
    }
}
"""

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() != "infobox" and embedding.lower() != "info box":
            return None

        content = "\n".join(args.args)
        caption = args.options.get("caption", "")
        text_align = args.options.get("text-align", None) or args.options.get(
            "align", ""
        )
        width = args.options.get("width", "35%")

        position = args.options.get("position", None) or args.options.get(
            "pos", "right"
        )
        floating = args.options.get("float", position)
        if floating.lower() != "left":
            floating = "right"

        userstyle = args.options_raw.get("style", "")

        # dynamic per-instance styles only; fixed styles live in static_css()
        inline_styles = []
        if width:
            inline_styles.append(f"width:{width}")
        if userstyle:
            inline_styles.append(userstyle)
        style_attr = _style_attr(inline_styles)

        caption_html = (
            f'<div class="infobox-caption">{caption}</div>' if caption else ""
        )

        table_html = '<table class="infobox">'
        if content:
            align_attr = (
                _style_attr([f"text-align:{text_align}"]) if text_align else ""
            )
            table_html += f'<tr class="infobox-args"><td{align_attr} colspan="2">{content}</td></tr>'
        skip_keys = {
            "caption",
            "width",
            "float",
            "position",
            "pos",
            "text-align",
            "align",
            "style",
        }
        for key, value in args.options.items():
            if key in skip_keys:
                continue
            if key.startswith("_"):
                key = key[1:]
            table_html += f'<tr class="infobox-key-value"><td><strong>{mistune.escape(key)}</strong></td><td>{value}</td></tr>'
        table_html += "</table>"

        return f'<div class="infobox infobox-float-{floating}"{style_attr}>{caption_html}{table_html}</div>'


class AttachmentListEmbedding:
    @hookimpl
    def info(self):
        return (
            "AttachmentList",
            "Render the attachments to the current page as table.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def page_render_context(
        self,
        page,
        preview: bool,
    ):
        self.page = page
        self.attachments = page._attachments_list()
        self.preview = preview

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() not in (
            'attachmentlist',
            'attachment list',
            'attachments',
        ):
            return None

        attachments = getattr(self, 'attachments', [])
        filter_pattern = args.options.get('filter', '*')
        fmt = args.options.get(
            'fmt', args.options.get('format', 'full')
        ).lower()
        show_icons = args.get_flag(
            'icons', False if fmt == "minimal" else True
        )

        if filter_pattern and filter_pattern != '*':
            attachments = [
                f
                for f in attachments
                if fnmatch.fnmatch(f['filename'], filter_pattern)
            ]

        caption = mistune.escape(args.options.get('caption', ''))
        caption_html = f'<caption>{caption}</caption>' if caption else ''

        if not attachments:
            return (
                f'<div class="attachmentlist-embedding">'
                f'<table class="table">{caption_html}</table>'
                f'</div>'
            )

        # build header and rows depending on format
        if fmt == 'minimal':
            header = f'<th>Attachment</th>'
        elif fmt == 'details':
            header = f'<th>Filename</th><th>Size</th><th>Date</th>'
        else:  # full
            header = (
                f'<th>Attachment</th>'
                f'<th>Size</th>'
                f'<th>Date</th>'
                f'<th>Author</th>'
                f'<th>Comment</th>'
            )

        if show_icons:
            header = f'<th></th>' + header

        rows = ''
        for f in attachments:
            filename = mistune.escape(f['filename'])
            url = f['url'] or ''

            if show_icons:
                thumb = (
                    f'<img src="{f["thumbnail_url"]}"/>'
                    if f.get('thumbnail_url')
                    else f.get('thumbnail_icon', '')
                )
                icon_cell = f'<td width="1"><a href="{url}">{thumb}</a></td>'
            else:
                icon_cell = ''

            if fmt == 'minimal':
                cells = f'<td><a href="{url}">{filename}</a></td>'
            elif fmt == 'details':
                dt = f['datetime']
                dt_str = (
                    dt.strftime('%Y-%m-%d %H:%M')
                    if hasattr(dt, 'strftime')
                    else mistune.escape(str(dt))
                )
                filesize = mistune.escape(f['filesize'])
                cells = (
                    f'<td><a href="{url}">{filename}</a></td>'
                    f'<td>{filesize}</td>'
                    f'<td>{dt_str}</td>'
                )
            else:  # full
                dt = f['datetime']
                dt_str = (
                    dt.strftime('%Y-%m-%d %H:%M')
                    if hasattr(dt, 'strftime')
                    else mistune.escape(str(dt))
                )
                filesize = mistune.escape(f['filesize'])
                author = mistune.escape(f['author_name'] or '')
                message = mistune.escape(f['message'] or '')
                cells = (
                    f'<td><a href="{url}">{filename}</a></td>'
                    f'<td>{filesize}</td>'
                    f'<td>{dt_str}</td>'
                    f'<td>{author}</td>'
                    f'<td class="text-wrap">{message}</td>'
                )

            rows += f'<tr>{icon_cell}{cells}</tr>\n'

        return (
            f'<div class="attachmentlist-embedding">'
            f'<table class="table">'
            f'{caption_html}'
            f'<thead><tr>{header}</tr></thead>'
            f'<tbody>{rows}</tbody>'
            f'</table>'
            f'</div>'
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "attachmentlist":
            return None

        return """
<div class="row mb-10">
Display attachments to the current page as list.
</div><div class="row mb-10">
<div class="col">

```
{{AttachmentList
|caption=Attachments
|filter=*
|format=full/details/minimal
|icons=true/false
}}
```

With format you can decide what is displayed in the table: `minimal` shows only the filenames, `details` shows filename, date and size, `full` shows all information.
</div>

</div><div class="row mb-10">

<table class="table"><thead><tr><th></th><th>Attachment</th><th>Size</th><th>Date</th><th>Author</th><th>Comment</th></tr></thead><tbody><tr><td width="1"><a href="#"><i class="far fa-file-pdf" style="font-size:48px;"></i></a></td><td><a href="#">example.pdf</a></td><td>110.0KiB</td><td>2026-03-08 11:26</td><td>Anonymous</td><td class="text-wrap">Added AttachmentList documentation.</td></tr>
</tbody></table>

</div>
"""


class PageIndexEmbedding:
    @hookimpl
    def info(self):
        return (
            "PageIndex",
            "Render a page index listing all pages below the" " current page.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def page_render_context(self, page, preview: bool):
        self.page = page

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "pageindex":
            return None

        return """
<div class="row mb-10">
Display a page index listing pages below the current page,
optionally filtered by a glob pattern.
<div class="col-md-8 col-sm-12">

```
{{PageIndex
|src=*
|style=pageindex/list
|toc=true/false
|toggle=true/false
}}
```

Options:
- `src`: glob pattern to filter pages by title (default `*`, matches all pages)
- `style`: `pageindex` for the default letter-grouped layout, `list` for a plain unordered list (default `pageindex`)
- `toc`: show page headings (default `false`; for `style=list` headings are rendered as nested sublists)
- `toggle`: show the toggle for the page headings (default `true`, ignored for `style=list`)

</div>
<div class="col-md-4 col-sm-12">

<div class="pageindex-letterblock" style="width:80%; float: right;"><h2 class="content-title font-weight-bolder pageindex-header">E</h2>
<div class="pageindex-pageblock pageindex-depth-0" style="padding-left:0.0rem;">
<a class="global-toc-link pageindex-page pageindex-depth-0" href="$">Example 1</a><br/>
<a class="global-toc-link pageindex-page pageindex-depth-0" href="$">Example 2</a>
</div>
</div>

</div>
</div>
"""

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() not in ('pageindex', 'page index'):
            return None

        from flask import render_template
        from otterwiki.pageindex import PageIndex

        src = args.options_raw.get('src', '*')
        style = args.options_raw.get('style', 'pageindex').lower()
        show_toc = args.get_flag('toc', False)
        heading_toggle = args.get_flag('toggle', True)

        page = getattr(self, 'page', None)
        path = page.pagepath if page else None
        page_index = PageIndex(path=path, display_page_path=style == 'list')

        pages = page_index.toc
        if src != '*':
            pages = {}
            for letter, entries in page_index.toc.items():
                filtered = [
                    e
                    for e in entries
                    if fnmatch.fnmatch(e.title.rstrip('/'), src)
                ]
                if filtered:
                    pages[letter] = filtered

        if style == 'list':
            items = []
            for letter in sorted(pages.keys()):
                for entry in pages[letter]:
                    item = f'<li><a href="{mistune.escape(entry.url)}">{mistune.escape(entry.title)}</a>'
                    if show_toc and entry.toc:
                        sub = ''.join(
                            f'<li><a href="{mistune.escape(url)}">{mistune.escape(header)}</a></li>'
                            for _, header, url in entry.toc
                        )
                        item += f'<ul>{sub}</ul>'
                    item += '</li>'
                    items.append(item)
            return (
                '<div class="pageindex-embedding"><ul>'
                + ''.join(items)
                + '</ul></div>'
            )

        togglediv = f"""<div class="d-inline-block custom-switch font-size-12 mb-10">
    <input type="checkbox" id="switch-headings" {"checked" if show_toc else ""} value="" onchange="otterwiki.toggleClass(event.target.checked,'pagetoc')"><label for="switch-headings">Toggle page headings</label>
</div>"""

        return (
            (togglediv if heading_toggle else '')
            + '<div class="pageindex-embedding">'
            + render_template(
                'snippets/pageindex.html',
                pages=pages,
                hide_toc=not show_toc,
            )
            + '</div>'
        )


class FigureEmbedding:
    @hookimpl
    def info(self):
        return (
            "Figure",
            "Wrap content in a figure with an optional caption.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "figure":
            return None

        return """
<div class="row mb-10">
A container for emphasizing content blocks (code, tables, images, etc.)
with an optional caption — similar to a LaTeX figure.
<div class="col">

````
{{Figure
|caption=Figure 1: Example Python code
|align=center/left/right
|width=100%
|height=300px
|style=additional inline css
```python
#!/usr/bin/env python
print("Hello, World!")
```
}}
````
</div></div>
<div class="row mb-10">
<div class="col">

{{Figure
|caption=Figure 1: Example Python code
|width=100%
```python
#!/usr/bin/env python
print("Hello, World!")
```
}}

</div></div>
"""

    @hookimpl
    def static_css(self):
        return """
div.figure-embedding {
    border: 1px solid rgba(128, 128, 128, 0.3);
    padding: .5rem;
    margin: 1rem auto;
}
div.figure-embedding-content {
    width: 100%;
}
div.figure-embedding-content > :last-child {
    margin-bottom: 0;
}
div.figure-embedding-caption {
    text-align: center;
    font-style: italic;
}
"""

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() != "figure":
            return None

        content = "\n".join(args.args)
        caption = args.options.get("caption", "")
        align = args.options.get("align", "center")
        width = args.options.get("width", "100%")
        height = args.options.get("height", "")
        userstyle = args.options_raw.get("style", "")

        # dynamic per-instance styles only; fixed styles live in static_css()
        inline_styles = []
        if width:
            inline_styles.append(f"width:{width}")
        if align == "left":
            inline_styles.append("margin-left:0")
            inline_styles.append("margin-right:auto")
        elif align == "center":
            inline_styles.append("margin-left:auto")
            inline_styles.append("margin-right:auto")
        elif align == "right":
            inline_styles.append("margin-left:auto")
            inline_styles.append("margin-right:0")
        if userstyle:
            inline_styles.append(userstyle)
        style_attr = _style_attr(inline_styles)

        content_styles = []
        if height:
            content_styles.append(f"max-height:{height}")
            content_styles.append("overflow-y:auto")
        content_style_attr = _style_attr(content_styles)

        caption_html = (
            f'<div class="figure-embedding-caption">' f'{caption}</div>'
            if caption
            else ""
        )

        return (
            f'<div class="figure-embedding"{style_attr}>'
            f'<div class="figure-embedding-content"{content_style_attr}>{content}</div>'
            f'{caption_html}'
            f'</div>'
        )


def _include_flag(args: EmbeddingArgs, key: str, default: bool) -> bool:
    """Read a boolean option from the raw (lowercased) option dict."""
    value = args.options_raw.get(key)
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "on", "yes")


class IncludeEmbedding:
    """Transclude another page, or one of its sections, into the current page.

    Syntax::

        {{include|src=PagePath}}                  # the whole page
        {{include|src=PagePath|section=animals}}  # a single section

    ``section`` is the heading anchor slug, matched the same way heading
    anchors and ``[[Page#anchor]]`` fragments are generated, independent of
    the heading level. ``src`` is resolved relative to the current page unless
    it starts with ``/`` (absolute from the wiki root).
    """

    #: hard limit that stops runaway recursion even without a direct cycle
    MAX_DEPTH = 8
    #: hard limit on the includes of one render. MAX_DEPTH alone allows
    #: exponential fan-out: n includes per page expand to n**MAX_DEPTH renders
    MAX_INCLUDES = 100

    def __init__(self):
        # per-thread stack of "pagepath#section" keys currently being included,
        # used to detect cycles under a threaded wsgi server
        self._local = threading.local()

    @hookimpl
    def info(self):
        return (
            "Include",
            "Transclude another page or one of its sections.",
            "Syntax/Embeddings",
        )

    @hookimpl
    def help(self, plugin):
        if plugin.lower() != "include":
            return None
        return """
<div class="row mb-10">
Include (transclude) the content of another page, or a single section of it,
into the current page. The included content is rendered inline, seamlessly.
<div class="col">

```
{{include|src=Some/Page}}
{{include|src=Some/Page|section=installation}}
{{include|src=/Absolute/Page|section=installation|children=false|heading=false}}
```

Options:
- `src`: path of the page to include. Relative to the current page unless it
  starts with `/` (absolute from the wiki root).
- `section`: the anchor slug of the heading to include, matched the same way
  heading links (`[[Page#anchor]]`) are generated, independent of the heading
  level. If omitted the whole page is included.
- `children`: include sub-sections of the section (default `true`). With
  `children=false` only the content directly under the heading is included.
- `heading`: include the section's own heading line (default `true`).

**Limitations:**
- Relative links and attachments (e.g. `![](image.png)`) in the included
  content resolve against the *including* page, not the source page, so they
  may break. Use absolute paths (`/Source/Page/image.png`) in content that is
  meant to be included.
- Headings from included content do not appear in the including page's table
  of contents.
- Combining a stateful embedding such as `DataTable` with an `include` on the
  same page may leave the page's own DataTable uninitialised. Put such
  embeddings on separate pages.
- Includes are limited to a nesting depth of 8 and to 100 includes per
  rendered page, nested includes count too. Include cycles (a page including
  itself, directly or indirectly) are detected and reported instead of being
  expanded.

</div>
</div>
"""

    @hookimpl
    def page_render_context(self, page, preview: bool):
        self.page = page
        self.preview = preview

    @hookimpl
    def renderer_markdown_preprocess(self, md: str) -> str:
        # the nested render of an included page has a non-empty stack, so it
        # uses up the limit of the render that started it
        if not self._stack:
            self._local.count = 0
        return md

    @property
    def _stack(self) -> "list[str]":
        if not hasattr(self._local, "stack"):
            self._local.stack = []
        return self._local.stack

    def _resolve_pagepath(self, src: str) -> str:
        """Resolve ``src`` to a wiki page path.

        Absolute (``/Foo/Bar``) paths are taken from the wiki root, relative
        paths are resolved against the current page's directory. ``..``
        components are rejected, mirroring the other embeddings.
        """
        if ".." in src.replace("\\", "/").split("/"):
            raise ValueError(
                f'include: invalid src "{src}", path traversal is not allowed.'
            )
        if src.startswith("/"):
            return src.lstrip("/")
        page = getattr(self, "page", None)
        if page is not None and "/" in page.pagepath:
            parent = page.pagepath.rsplit("/", 1)[0]
            return f"{parent}/{src}"
        return src

    def _render_markdown(self, markdown: str, page) -> str:
        """Render *markdown* on a dedicated renderer.

        A fresh renderer instance is used so the host page's table of contents,
        anchor de-duplication and library-requirement flags are never clobbered
        by this nested render.
        """
        from otterwiki.renderer import OtterwikiRenderer
        from otterwiki.server import app

        renderer = OtterwikiRenderer(config=app.config)
        html, _toc, _requirements = renderer.markdown(
            markdown, page_url=page.page_view_url
        )
        return html

    @hookimpl
    def embedding_render(
        self,
        embedding: str,
        args: EmbeddingArgs,
    ):
        if embedding.lower() != "include":
            return None

        src = args.options_raw.get("src")
        if not src:
            raise ValueError("include: |src= is required.")

        self._local.count = getattr(self._local, "count", 0) + 1
        if self._local.count > self.MAX_INCLUDES:
            raise ValueError(
                f"include: maximum number of includes ({self.MAX_INCLUDES})"
                " exceeded."
            )

        section = args.options_raw.get("section")
        include_children = _include_flag(args, "children", True)
        include_heading = _include_flag(args, "heading", True)

        pagepath = self._resolve_pagepath(src)

        from otterwiki.wiki import Page

        page = Page(pagepath=pagepath)
        if not page.exists or page.content is None:
            raise ValueError(f'include: page "{src}" not found.')

        markdown = page.content
        if section:
            from otterwiki.mdutils import (
                default_anchor,
                extract_section,
                list_anchors,
            )

            # normalise the section the same way anchors are generated, so
            # section=Installation or section="My Section" match the anchor
            # (installation / my-section) regardless of case or spacing
            anchor = default_anchor(section)
            extracted = extract_section(
                markdown,
                anchor,
                include_children=include_children,
                include_heading=include_heading,
            )
            if extracted is None:
                available = ", ".join(list_anchors(markdown)) or "none"
                raise ValueError(
                    f'include: section "{section}" not found in "{src}"'
                    f' (available: {available}).'
                )
            markdown = extracted

        # cycle / depth protection
        key = f"{page.pagepath}#{section or ''}"
        stack = self._stack
        if key in stack:
            raise ValueError(f'include: cycle detected including "{src}".')
        if len(stack) >= self.MAX_DEPTH:
            raise ValueError(
                f"include: maximum include depth ({self.MAX_DEPTH}) exceeded."
            )

        host_page = getattr(self, "page", None)
        host_preview = getattr(self, "preview", False)
        stack.append(key)
        try:
            # switch the plugin render context to the source page so nested
            # embeddings (attachments, relative csv/image src, ...) resolve
            # against the included page while it is rendered
            call_hook("page_render_context", page=page, preview=host_preview)
            html = self._render_markdown(markdown, page)
        finally:
            stack.pop()
            # restore the host page context for the rest of the host render
            if host_page is not None:
                call_hook(
                    "page_render_context",
                    page=host_page,
                    preview=host_preview,
                )

        return f'<div class="include-embedding">{html}</div>'


plugin_manager.register(FigureEmbedding())
plugin_manager.register(ImageFrameEmbedding())
plugin_manager.register(InfoBoxEmbedding())
plugin_manager.register(VideoEmbedding())
plugin_manager.register(DatatableEmbedding())
plugin_manager.register(AttachmentListEmbedding())
plugin_manager.register(PageIndexEmbedding())
plugin_manager.register(IncludeEmbedding())
