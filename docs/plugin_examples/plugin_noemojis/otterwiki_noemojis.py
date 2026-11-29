#!/usr/bin/env python3

"""
This is an example plugin for An Otter Wiki

The hook is inside a class named NoEmojiPlugin, to make the
plugin_manager find it, the class has to be registered.
"""

import re
from otterwiki.plugins import hookimpl, plugin_manager


class NoEmojiPlugin:
    # re from https://stackoverflow.com/a/58356570/212768
    emojis = re.compile(
        "["
        u"\U0001f600-\U0001f64f"  # emoticons
        u"\U0001f300-\U0001f5ff"  # symbols & pictographs
        u"\U0001f680-\U0001f6ff"  # transport & map symbols
        u"\U0001f1e0-\U0001f1ff"  # flags (iOS)
        u"\U00002500-\U00002bef"
        u"\U00002702-\U000027b0"
        u"\U000024c2-\U0001f251"
        u"\U0001f926-\U0001f937"
        u"\U00010000-\U0010ffff"
        u"\u2640-\u2642"
        u"\u2600-\u2b55"
        u"\u200d"
        u"\u23cf"
        u"\u23e9"
        u"\u231a"
        u"\ufe0f"  # dingbats
        u"\u3030"
        "]+",
        re.UNICODE,
    )

    @hookimpl
    def renderer_markdown_preprocess(self, md):
        return self.emojis.sub('', md)


# this is needed so that the plugin_manager finds the plugin
plugin_manager.register(NoEmojiPlugin())
