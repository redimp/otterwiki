# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](http://semver.org/spec/v2.0.0.html).

<!-- insertion marker -->

## [v2.29.0](https://github.com/redimp/otterwiki/releases/tag/v2.29.0) - 2026-12-31

<small>[Compare with v2.28.2](https://github.com/redimp/otterwiki/compare/v2.28.2...v2.29.0)</small>

### Security Fixes

- Escape html blocks with markup that html.parser leaves unparsed
  ([61cc439](https://github.com/redimp/otterwiki/commit/61cc439)).
  Thanks to @tt3p9 for reaching out and reporting this issue.
- Bind login sessions to the user account, not only the id
  ([2cfd218](https://github.com/redimp/otterwiki/commit/2cfd218)).
  Thanks to @karamkhalil08 for reaching out and reporting this issue.
- Place the preview cursor only in text or in front of a tag
  ([7bcfc26](https://github.com/redimp/otterwiki/commit/7bcfc26)).
  Thanks to @karamkhalil08 for reaching out and reporting this issue.
- Accept only POST requests to save a draft
  ([6157531](https://github.com/redimp/otterwiki/commit/6157531)).
  Thanks to @adityasunny06 for reaching out and reporting this issue.
- Drop invalid characters from the commit author
  ([569b502](https://github.com/redimp/otterwiki/commit/569b502)).
  Thanks to @Cosmess for reaching out and reporting this issue.
- Limit the nesting depth of blocks and the depth of page paths, and prevent
  backtracking in the WikiLink regex
  ([d965844](https://github.com/redimp/otterwiki/commit/d965844),
  [beca719](https://github.com/redimp/otterwiki/commit/beca719),
  [d0303c5](https://github.com/redimp/otterwiki/commit/d0303c5)).
  Thanks to @amir-benamor for reaching out and reporting this issue.

### Features

- Detect the text direction of pages (right-to-left scripts), see #364,
  [#640](https://github.com/redimp/otterwiki/pull/640) by @EngAbdalrhman
  ([ffb3183](https://github.com/redimp/otterwiki/commit/ffb3183),
  [e199d96](https://github.com/redimp/otterwiki/commit/e199d96),
  [95144eb](https://github.com/redimp/otterwiki/commit/95144eb)).

### Bug Fixes

- Show the frontmatter title when only code contains a #,
  [#651](https://github.com/redimp/otterwiki/pull/651) by @otavioturatti
  ([5adb6e2](https://github.com/redimp/otterwiki/commit/5adb6e2)).
- Give the frontmatter title an anchor and a toc entry
  ([93989e8](https://github.com/redimp/otterwiki/commit/93989e8)).
- Remove a debug print from the empty pages check
  ([e83f435](https://github.com/redimp/otterwiki/commit/e83f435)).
- Accept names written with combining marks,
  [#650](https://github.com/redimp/otterwiki/pull/650) by @otavioturatti
  ([2861ad5](https://github.com/redimp/otterwiki/commit/2861ad5)).
- Keep wider rows in headerless CSV datatables,
  [#649](https://github.com/redimp/otterwiki/pull/649) by @guobingke
  ([8409c93](https://github.com/redimp/otterwiki/commit/8409c93)).
- Read CSV datatables with CR-only row endings,
  [#648](https://github.com/redimp/otterwiki/pull/648) by @guobingke
  ([bcea4e9](https://github.com/redimp/otterwiki/commit/bcea4e9)).
- Keep a relative SITE_LOGO in changelog feeds,
  [#643](https://github.com/redimp/otterwiki/pull/643) by @luxiaoyu070
  ([17a1641](https://github.com/redimp/otterwiki/commit/17a1641),
  [5c210c7](https://github.com/redimp/otterwiki/commit/5c210c7)).
- Remove the stray quote from the copy to clipboard button
  ([d212eaf](https://github.com/redimp/otterwiki/commit/d212eaf)).
- Follow links with characters that page names drop, and check only
  directories inside the repository when renaming,
  [#644](https://github.com/redimp/otterwiki/pull/644) by @tm-droid
  ([15a46ee](https://github.com/redimp/otterwiki/commit/15a46ee),
  [1083b01](https://github.com/redimp/otterwiki/commit/1083b01)).
- Keep the first named CSV column when an attachment starts with a UTF-8 BOM,
  [#642](https://github.com/redimp/otterwiki/pull/642) by @draarivpatel-ui
  ([f2ec047](https://github.com/redimp/otterwiki/commit/f2ec047)).
- Update links with parentheses or a title when renaming a page,
  [#641](https://github.com/redimp/otterwiki/pull/641) by @tm-droid
  ([3045ad1](https://github.com/redimp/otterwiki/commit/3045ad1)).
- Respect the EXIF orientation of photos in thumbnails and decode large
  photos at a reduced size,
  [#639](https://github.com/redimp/otterwiki/pull/639) by @draarivpatel-ui
  ([5c1ea44](https://github.com/redimp/otterwiki/commit/5c1ea44),
  [af0463c](https://github.com/redimp/otterwiki/commit/af0463c)).

### Refactoring

- Skip the frontmatter title without an otterwiki renderer
  ([c0c8014](https://github.com/redimp/otterwiki/commit/c0c8014)).

## [v2.28.2](https://github.com/redimp/otterwiki/releases/tag/v2.28.2) - 2026-12-23

<small>[Compare with v2.28.1](https://github.com/redimp/otterwiki/compare/v2.28.1...v2.28.2)</small>

### Security Fixes

- Escape html blocks that end in an unterminated tag
  ([ee54cff](https://github.com/redimp/otterwiki/commit/ee54cff)).
  Thanks to @carfeii for reaching out and reporting this issue.
- Reject page paths that sanitize to the repository root
  ([74209ef](https://github.com/redimp/otterwiki/commit/74209ef),
  [c7ea231](https://github.com/redimp/otterwiki/commit/c7ea231)).
  Thanks to @nobugpal for reaching out and reporting this issue.
- Escape page name prefixes in the create and rename buttons
  ([f1f9e90](https://github.com/redimp/otterwiki/commit/f1f9e90)).
  Thanks to @ucsurf for reaching out and reporting this issue.
- Do not list directory symlinks outside the repository
  ([6be4bb4](https://github.com/redimp/otterwiki/commit/6be4bb4)).

### Bug Fixes

- Reject force pushes and branch deletes via the git http server. Set
  GIT_WEB_SERVER_ALLOW_FORCE_PUSH=True to allow them
  ([4a451f4](https://github.com/redimp/otterwiki/commit/4a451f4)).
- Avoid duplicate heading anchors for numbered titles,
  [#636](https://github.com/redimp/otterwiki/pull/636) by @leo-chen-ai
  ([0c92ec2](https://github.com/redimp/otterwiki/commit/0c92ec2),
  [ff465e9](https://github.com/redimp/otterwiki/commit/ff465e9)).
- Update links below a renamed page with special characters,
  [#638](https://github.com/redimp/otterwiki/pull/638) by @draarivpatel-ui
  ([8b00dc4](https://github.com/redimp/otterwiki/commit/8b00dc4)).
- Split diff and blame lines only at newlines,
  [#635](https://github.com/redimp/otterwiki/pull/635) by @imeerkhurram
  ([9f93066](https://github.com/redimp/otterwiki/commit/9f93066)).
- Highlight search matches in the text, not in its escaped form,
  [#634](https://github.com/redimp/otterwiki/pull/634) by @vinilpolepalli
  ([ac15d99](https://github.com/redimp/otterwiki/commit/ac15d99)).
- Keep search result snippets in page order,
  [#633](https://github.com/redimp/otterwiki/pull/633) by @draarivpatel-ui
  ([f060247](https://github.com/redimp/otterwiki/commit/f060247)).

### Refactoring

- Run git subcommands in the git http server consistently
  ([190b41d](https://github.com/redimp/otterwiki/commit/190b41d)).

### Misc

- Fix some typos in the documentation,
  [#632](https://github.com/redimp/otterwiki/pull/632) by @jeis4wpi
  ([0c4afb0](https://github.com/redimp/otterwiki/commit/0c4afb0),
  [88cf649](https://github.com/redimp/otterwiki/commit/88cf649)).

## [v2.28.1](https://github.com/redimp/otterwiki/releases/tag/v2.28.1) - 2026-12-15

<small>[Compare with v2.28.0](https://github.com/redimp/otterwiki/compare/v2.28.0...v2.28.1)</small>

### Security Fixes

- Limit attachment resize to the original image size
  ([2fb0766](https://github.com/redimp/otterwiki/commit/2fb0766)).
  Thanks to @draarivpatel-ui and @0mar089 for reaching out and reporting this issue.
- Always force-download .xhtml attachments, also on systems without
  /etc/mime.types,
  [#628](https://github.com/redimp/otterwiki/pull/628) by @Bouni
  ([db6177a](https://github.com/redimp/otterwiki/commit/db6177a)).

### Features

- Allow a list of addresses in REAL_IP_FROM, see #620
  ([91585fd](https://github.com/redimp/otterwiki/commit/91585fd)).

### Bug Fixes

- Don't overwrite changes saved while the editor was open, see #621,
  [#622](https://github.com/redimp/otterwiki/pull/622) by @jayhemnani9910
  ([05e943d](https://github.com/redimp/otterwiki/commit/05e943d),
  [3b8145d](https://github.com/redimp/otterwiki/commit/3b8145d)).
- Merge on pull when the wiki and the remote have both changed,
  [#623](https://github.com/redimp/otterwiki/pull/623) by @jayhemnani9910
  ([444db99](https://github.com/redimp/otterwiki/commit/444db99),
  [702f7a4](https://github.com/redimp/otterwiki/commit/702f7a4),
  [3704718](https://github.com/redimp/otterwiki/commit/3704718)).
- Pull into an empty wiki, show readable conflict names and a clear message
  when the wiki changes during a pull, see #623. The pull merge needs git 2.38
  or newer ([218da6e](https://github.com/redimp/otterwiki/commit/218da6e)).
- Notify plugins about all files changed by a pull, reset or push, see #623
  ([dae5584](https://github.com/redimp/otterwiki/commit/dae5584)).

### Misc

- Upgrade the docker image to Debian 13 (trixie),
  [#626](https://github.com/redimp/otterwiki/pull/626) by @Bouni
  ([df4315b](https://github.com/redimp/otterwiki/commit/df4315b)).
- Update the slim docker image to Alpine 3.25,
  [#627](https://github.com/redimp/otterwiki/pull/627) by @Bouni
  ([0dd35b5](https://github.com/redimp/otterwiki/commit/0dd35b5)).

## [v2.28.0](https://github.com/redimp/otterwiki/releases/tag/v2.28.0) - 2026-11-29

<small>[Compare with v2.27.0](https://github.com/redimp/otterwiki/compare/v2.27.0...v2.28.0)</small>

### Security Fixes

- Prevent CSRF on the git http server
  ([e164969](https://github.com/redimp/otterwiki/commit/e164969)).
  Thanks to @boy00720 for reaching out and reporting this issue.
- Do not leak registered emails via the confirmation link
  ([4c19527](https://github.com/redimp/otterwiki/commit/4c19527)).
  Thanks to @boy00720 for reaching out and reporting this issue.

### Features

- Add a natural sort option for the sidebar and page indexes,
  [#618](https://github.com/redimp/otterwiki/pull/618) by @SunsetOrange
  ([5a740a6](https://github.com/redimp/otterwiki/commit/5a740a6),
  [eb24032](https://github.com/redimp/otterwiki/commit/eb24032),
  [6bc51d2](https://github.com/redimp/otterwiki/commit/6bc51d2),
  [8780c79](https://github.com/redimp/otterwiki/commit/8780c79),
  [b7a856e](https://github.com/redimp/otterwiki/commit/b7a856e)).
- Use the first header as page name when the letters match
  ([0ecb1db](https://github.com/redimp/otterwiki/commit/0ecb1db)).
- Add TREAT_HYPHEN_AS_SPACE_FOR_TITLES option, see #610
  ([f7d61c2](https://github.com/redimp/otterwiki/commit/f7d61c2)).

### Bug Fixes

- Fix magic word in preview of code blocks with language, see #607
  ([a8de424](https://github.com/redimp/otterwiki/commit/a8de424)).
- Send admin notification only once on email confirmation, see #608
  ([32c0175](https://github.com/redimp/otterwiki/commit/32c0175)).
- Update WikiLinks to subpages when renaming with backlinks,
  [#605](https://github.com/redimp/otterwiki/pull/605) by @jayhemnani9910
  ([edcff73](https://github.com/redimp/otterwiki/commit/edcff73)).
- Reach pages with dots in the filename via the .md suffix, also in
  housekeeping, diff and hooks, see #612
  ([3903fe2](https://github.com/redimp/otterwiki/commit/3903fe2),
  [b76a41f](https://github.com/redimp/otterwiki/commit/b76a41f)).
- Align h2 with h1 and set h1 apart in the ToC, see #611
  ([fdd9ee2](https://github.com/redimp/otterwiki/commit/fdd9ee2)).
- Wrap long inline code instead of overflowing, see #615
  ([24835d8](https://github.com/redimp/otterwiki/commit/24835d8)).
- Catch the builtin TimeoutError in the regex search
  ([f2000bf](https://github.com/redimp/otterwiki/commit/f2000bf)).
  Thanks to @adityasunny06help-coder for reaching out and reporting this issue.
- Unify the sidebar arrows and tighten the page index spacing
  ([f2cc1f9](https://github.com/redimp/otterwiki/commit/f2cc1f9)).
- Avoid empty paragraph after frontmatter,
  [#614](https://github.com/redimp/otterwiki/pull/614) by @draarivpatel-ui
  ([593b51e](https://github.com/redimp/otterwiki/commit/593b51e),
  [ff54df9](https://github.com/redimp/otterwiki/commit/ff54df9)).

### Refactoring

- Simplify the dotted pagepath helpers
  ([c8b16dc](https://github.com/redimp/otterwiki/commit/c8b16dc)).

### Dependencies

- Bump mistune from 3.3.3 to 3.3.4, see #616
  ([90b39af](https://github.com/redimp/otterwiki/commit/90b39af) by @dependabot).
- Bump regex from 2026.2.28 to 2026.11.24
  ([2b3b5fc](https://github.com/redimp/otterwiki/commit/2b3b5fc)).

## [v2.27.0](https://github.com/redimp/otterwiki/releases/tag/v2.27.0) - 2026-11-15

<small>[Compare with v2.26.3](https://github.com/redimp/otterwiki/compare/v2.26.3...v2.27.0)</small>

### Security Fixes

- Reject attachment uploads that resolve into .git
  ([08046c1](https://github.com/redimp/otterwiki/commit/08046c1)).
  Thanks to @mega-wave-inc for reaching out and reporting this issue.
- Require a confirmed email for git http access
  ([99c8ee9](https://github.com/redimp/otterwiki/commit/99c8ee9)).
  Thanks to @mega-wave-inc for reaching out and reporting this issue.
- Reject nested .git path components
  ([0086b3b](https://github.com/redimp/otterwiki/commit/0086b3b)).

### Plugins

- Add navbar and admin menu plugin hooks
  ([e9d077f](https://github.com/redimp/otterwiki/commit/e9d077f)).
- Add template_folders plugin hook
  ([4dbc987](https://github.com/redimp/otterwiki/commit/4dbc987)).
- Add the userinfo example plugin in docs/plugin_examples/plugin_userinfo,
  it shows the logged-in user in the navbar, see #574
  ([5e94ce6](https://github.com/redimp/otterwiki/commit/5e94ce6),
  [7ba386c](https://github.com/redimp/otterwiki/commit/7ba386c)).

### Bug Fixes

- Encode filename in inline attachment links
  ([36569f6](https://github.com/redimp/otterwiki/commit/36569f6)).

## [v2.26.3](https://github.com/redimp/otterwiki/releases/tag/v2.26.3) - 2026-11-05

<small>[Compare with v2.26.2](https://github.com/redimp/otterwiki/compare/v2.26.2...v2.26.3)</small>

### Security Fixes

- Validate YouTube video id in Video embedding
  ([0f5de69](https://github.com/redimp/otterwiki/commit/0f5de69)).
  Thanks to @nrbxyz for reaching out and reporting this issue.

### Bug Fixes

- Do not crash on line separators in embedding option keys
  ([f5d1059](https://github.com/redimp/otterwiki/commit/f5d1059)).
- Block html entity bypass of the url filter in embeddings
  ([3986670](https://github.com/redimp/otterwiki/commit/3986670)).
- Apply the dangerous style check to embedding styles
  ([3af9836](https://github.com/redimp/otterwiki/commit/3af9836)).
- Limit the number of includes per render
  ([ac1230d](https://github.com/redimp/otterwiki/commit/ac1230d)).
- Do not show the repository path in datatable errors
  ([c9e7978](https://github.com/redimp/otterwiki/commit/c9e7978)).
- Skip attachments that resolve outside the repository
  ([d48236b](https://github.com/redimp/otterwiki/commit/d48236b)).

## [v2.26.2](https://github.com/redimp/otterwiki/releases/tag/v2.26.2) - 2026-11-01

<small>[Compare with v2.26.1](https://github.com/redimp/otterwiki/compare/v2.26.1...v2.26.2)</small>

### Security Fixes

- Do not expose .git files as attachments
  ([263cac4](https://github.com/redimp/otterwiki/commit/263cac4)).
  Thanks to Zachariah Mithani (AploSec) for reaching out and reporting this
  issue.
- Escape the content of math code blocks
  ([b2e91d2](https://github.com/redimp/otterwiki/commit/b2e91d2)).
  Thanks to Zachariah Mithani (AploSec) for reaching out and reporting this
  issue.
- Block unsafe urls in MathJax links
  ([28f9ae3](https://github.com/redimp/otterwiki/commit/28f9ae3)).

### Bug Fixes

- Use package discovery and SPDX license in pyproject
  ([d8f065b](https://github.com/redimp/otterwiki/commit/d8f065b)).

## [v2.26.1](https://github.com/redimp/otterwiki/releases/tag/v2.26.1) - 2026-10-25

<small>[Compare with v2.26.0](https://github.com/redimp/otterwiki/compare/v2.26.0...v2.26.1)</small>

### Security Fixes

- Escape pagenames in search results, filenames in the storage error alert,
  embedding errors and PageIndex list entries
  ([060df89](https://github.com/redimp/otterwiki/commit/060df89),
  [d5ae6de](https://github.com/redimp/otterwiki/commit/d5ae6de),
  [6ff9ac3](https://github.com/redimp/otterwiki/commit/6ff9ac3)).
  Thanks to @mab2500 for responsibly disclosing these issues and bringing them
  to our attention.
- Refuse renames through symlinks outside the repository
  ([fca6299](https://github.com/redimp/otterwiki/commit/fca6299)).

### Features

- Support internal directory symlink shortcuts and redirect them to canonical
  paths, [#592](https://github.com/redimp/otterwiki/pull/592) by @cross7de
  ([4a468cf](https://github.com/redimp/otterwiki/commit/4a468cf),
  [a9562a9](https://github.com/redimp/otterwiki/commit/a9562a9)).

### Bug Fixes

- Redirect internal page symlinks to canonical paths,
  [#591](https://github.com/redimp/otterwiki/pull/591) by @cross7de
  ([8f3e859](https://github.com/redimp/otterwiki/commit/8f3e859),
  [1de6620](https://github.com/redimp/otterwiki/commit/1de6620),
  [099978e](https://github.com/redimp/otterwiki/commit/099978e),
  [c5c8f85](https://github.com/redimp/otterwiki/commit/c5c8f85)).
- Define internal page symlink route semantics and preserve relative symlink
  targets when moving page aliases,
  [#593](https://github.com/redimp/otterwiki/pull/593) by @cross7de
  ([b17d58e](https://github.com/redimp/otterwiki/commit/b17d58e),
  [de5f388](https://github.com/redimp/otterwiki/commit/de5f388)).
- Keep closing tags when placing preview cursor in autolinks, see #595
  ([48121e5](https://github.com/redimp/otterwiki/commit/48121e5)).

### Dependencies

- Upgrade mermaid 11.14.0 to 12.2.0, see #164
  ([68f1057](https://github.com/redimp/otterwiki/commit/68f1057)).
- Bump pillow from 12.3.0 to 13.0.0, see #596
  ([2c33075](https://github.com/redimp/otterwiki/commit/2c33075) by @dependabot).
- Bump gitpython from 3.1.62 to 3.2.1, see #597
  ([7326bb6](https://github.com/redimp/otterwiki/commit/7326bb6) by @dependabot).

### Misc

- Helm chart: add Gateway API HTTPRoute support with sane default rules and a
  check for the required CRD, add options for additional pod labels and
  persistence.subPath, reorder and regroup the default values, fix the
  fullName typo and a stray empty dict for unset pod labels, protect selector
  labels, improve NOTES, exclude packaged charts from the chart package and
  document missing values in the readme
  ([#546](https://github.com/redimp/otterwiki/pull/546) by @nerothank).

## [v2.26.0](https://github.com/redimp/otterwiki/releases/tag/v2.26.0) - 2026-10-18

<small>[Compare with v2.25.2](https://github.com/redimp/otterwiki/compare/v2.25.2...v2.26.0)</small>

### Security Fixes

- Prevent clean_html bypass via comments and CDATA
  ([1a934ad](https://github.com/redimp/otterwiki/commit/1a934ad)).
- Sandbox attachment responses and force download of active content
  ([16d5dbf](https://github.com/redimp/otterwiki/commit/16d5dbf)).
- Generate SECRET_KEY with a secure random source in the docker entrypoints
  ([7d99d41](https://github.com/redimp/otterwiki/commit/7d99d41)).

Thanks to @redhotchilihacker1 for responsibly disclosing these issues and
bringing them to our attention.

### Features

- Add an editor mode with live preview side by side, show the attachments
  sidebar in split mode on wide screens, and leave split mode on narrow
  screens ([11b2f90](https://github.com/redimp/otterwiki/commit/11b2f90),
  [4e5b1ef](https://github.com/redimp/otterwiki/commit/4e5b1ef),
  [9cbcb85](https://github.com/redimp/otterwiki/commit/9cbcb85)).
- Add Git Garbage Collection to housekeeping
  ([27e3023](https://github.com/redimp/otterwiki/commit/27e3023)).

## [v2.25.2](https://github.com/redimp/otterwiki/releases/tag/v2.25.2) - 2026-10-11

<small>[Compare with v2.25.1](https://github.com/redimp/otterwiki/compare/v2.25.1...v2.25.2)</small>

### Security Fixes

- Prevent reading and writing files via symlinks outside the repository, add
  GIT_ALLOW_EXTERNAL_SYMLINKS to allow external symlinks if needed
  ([0c2e44a](https://github.com/redimp/otterwiki/commit/0c2e44a)).
  Thanks to @Artur12555 for responsibly disclosing this issue and bringing it
  to our attention.

### Bug Fixes

- Highlight only changed words in partially changed diff lines, see #567
  ([643f597](https://github.com/redimp/otterwiki/commit/643f597)).

## [v2.25.1](https://github.com/redimp/otterwiki/releases/tag/v2.25.1) - 2026-10-09

<small>[Compare with v2.25.0](https://github.com/redimp/otterwiki/compare/v2.25.0...v2.25.1)</small>

### Features

- Add a configurable minimum password length via PASSWORD_MIN_LENGTH, see #579
  #584 ([6f385fb](https://github.com/redimp/otterwiki/commit/6f385fb) by @jclxx).
- Convert settings overridden by environment variables to int and boolean, and
  keep the default with a warning if an int value is invalid, see #584
  ([434bc79](https://github.com/redimp/otterwiki/commit/434bc79) by @jclxx,
  [5472a65](https://github.com/redimp/otterwiki/commit/5472a65)).
- Highlight the current page in the help sidebar, see #583
  ([8a27001](https://github.com/redimp/otterwiki/commit/8a27001)).

### Bug Fixes

- Restore per-level indentation of the right-hand table of contents, see #589
  ([1daa6a0](https://github.com/redimp/otterwiki/commit/1daa6a0) by
  @iociveteres).
- Strip indentation and surrounding data from SSH private keys, see #577
  ([23456ec](https://github.com/redimp/otterwiki/commit/23456ec)).
- Rename Documentation to Help, move it below the dropdown divider and add a
  link back to the wiki that shows the site name, see #583
  ([ceadb5f](https://github.com/redimp/otterwiki/commit/ceadb5f),
  [c16af95](https://github.com/redimp/otterwiki/commit/c16af95)).

### Misc

- Add the org.opencontainers.image.version label to the docker images, see #586
  ([394a1f0](https://github.com/redimp/otterwiki/commit/394a1f0)).

### Dependencies

- Bump werkzeug from 3.1.6 to 3.1.9, see #587
  ([a5d25f1](https://github.com/redimp/otterwiki/commit/a5d25f1) by @dependabot).
- Bump gitpython from 3.1.59 to 3.1.62, see #585
  ([b26f670](https://github.com/redimp/otterwiki/commit/b26f670) by @dependabot).

## [v2.25.0](https://github.com/redimp/otterwiki/releases/tag/v2.25.0) - 2026-10-03

<small>[Compare with v2.24.1](https://github.com/redimp/otterwiki/compare/v2.24.1...v2.25.0)</small>

### Features

- Show date, author and commit message of both compared revisions on the diff
  page in a compact table, and color changed lines by their commit, see #571
  ([8336860](https://github.com/redimp/otterwiki/commit/8336860),
  [4f5c7a9](https://github.com/redimp/otterwiki/commit/4f5c7a9)).
- Add previous and next edit buttons to the diff page to navigate between
  neighbouring revisions, including the changes of a former filename when
  diffing across a rename, see #571
  ([3782a08](https://github.com/redimp/otterwiki/commit/3782a08),
  [23231be](https://github.com/redimp/otterwiki/commit/23231be)).
- Add a side by side view to the diff page, toggled by a switch and remembered
  in the session, see #571
  ([9633efd](https://github.com/redimp/otterwiki/commit/9633efd),
  [24e6c95](https://github.com/redimp/otterwiki/commit/24e6c95)).
- Validate the revision selection on the history page, see #571
  ([13d9665](https://github.com/redimp/otterwiki/commit/13d9665)).
- Diff a draft against the version it was based on and warn about newer
  changes, shown side by side with markdown highlighting, changed words
  highlighted and unchanged lines shortened. The discard and continue buttons
  are placed above the side they keep, see #567
  ([7d89503](https://github.com/redimp/otterwiki/commit/7d89503),
  [3657a04](https://github.com/redimp/otterwiki/commit/3657a04),
  [531666f](https://github.com/redimp/otterwiki/commit/531666f),
  [d869153](https://github.com/redimp/otterwiki/commit/d869153)).
- Ask in a modal whether to keep the draft, discard it or keep editing when
  leaving the editor with unsaved changes
  ([586ea41](https://github.com/redimp/otterwiki/commit/586ea41)).
- Read ssh private keys for remote push and pull from files, see #573
  ([19616f7](https://github.com/redimp/otterwiki/commit/19616f7)).
- Add a configurable custom 404 page via NOT_FOUND_PAGE, see #197 #570
  ([9254b97](https://github.com/redimp/otterwiki/commit/9254b97) by @yukidevv,
  [79de1a6](https://github.com/redimp/otterwiki/commit/79de1a6),
  [995693b](https://github.com/redimp/otterwiki/commit/995693b),
  [cbb380f](https://github.com/redimp/otterwiki/commit/cbb380f)).

### Bug Fixes

- Save drafts reliably when leaving the editor, stop saving drafts once the page
  is saved and discard drafts identical to the page
  ([cbef8a4](https://github.com/redimp/otterwiki/commit/cbef8a4)).
- Pass values to the url_admin_request plugin hook, which failed with a
  TypeError due to a misspelled keyword, see #582
  ([ea7bb44](https://github.com/redimp/otterwiki/commit/ea7bb44) by @noakky).
- Pass the request method to the url_request and url_admin_request plugin hooks
  ([8831c20](https://github.com/redimp/otterwiki/commit/8831c20)).
- Handle merge commits without files in the /-/changelog
  ([5148a97](https://github.com/redimp/otterwiki/commit/5148a97)).
- Use an even, tighter per-level indentation for the sidebar table of contents
  ([0038142](https://github.com/redimp/otterwiki/commit/0038142)).

### Dependencies

- Bump gitpython from 3.1.58 to 3.1.59, see #568
  ([1413209](https://github.com/redimp/otterwiki/commit/1413209)).

## [v2.24.1](https://github.com/redimp/otterwiki/releases/tag/v2.24.1) - 2026-09-08

<small>[Compare with v2.24.0](https://github.com/redimp/otterwiki/compare/v2.24.0...v2.24.1)</small>

### Security Fixes

- Check style attributes for dangerous CSS in clean_html: url() targets are held
  to the same protocol allowlist as href and src, and expression(), behavior:,
  -moz-binding: and @import are rejected, decoding entities, CSS escapes and
  comments first
  ([488a8e7](https://github.com/redimp/otterwiki/commit/488a8e7)).

### Bug Fixes

- Render HTML entities like &middot; in text again by passing entities through
  while html tags stay guarded by clean_html
  ([e8a390b](https://github.com/redimp/otterwiki/commit/e8a390b)).
- Fall back to a hidden textarea and document.execCommand("copy") when copying a
  code block over plain HTTP, where navigator.clipboard is unavailable, see #562
  ([5c75701](https://github.com/redimp/otterwiki/commit/5c75701)).
- Preserve unicode in uploaded filenames with a NFKC-normalized
  sanitize_filename(), aligning filename handling for pages and attachments, see
  #560
  ([b937bf2](https://github.com/redimp/otterwiki/commit/b937bf2)).
- Don't indent empty lines when tab-indenting a selection in the editor, see #566
  ([b92df95](https://github.com/redimp/otterwiki/commit/b92df95)).
- Preserve blank lines inside indented code blocks, see #566
  ([d09b635](https://github.com/redimp/otterwiki/commit/d09b635)).
- Prevent MathJax from typesetting the editor source, see #564
  ([131a72e](https://github.com/redimp/otterwiki/commit/131a72e)).

## [v2.24.0](https://github.com/redimp/otterwiki/releases/tag/v2.24.0) - 2026-08-29

<small>[Compare with v2.23.0](https://github.com/redimp/otterwiki/compare/v2.23.0...v2.24.0)</small>

### Security Fixes

- Sanitize custom menu icons through clean_html() with the renderer's HTML
  allowlist, so allowlisted tags are no longer stripped from the sidebar icons,
  see #557
  ([a2a09bf](https://github.com/redimp/otterwiki/commit/a2a09bf),
  [96bd485](https://github.com/redimp/otterwiki/commit/96bd485) by @deseven).
- Block entity-encoded protocols in clean_html() by normalizing attribute values
  (unescape, drop control characters and whitespace, lowercase) before the
  protocol check, and extend the checked attributes to action, formaction, data,
  background and xlink:href. Thanks to @sywinksvg for reaching out
  ([d6e25dd](https://github.com/redimp/otterwiki/commit/d6e25dd)).

### Features

- Add the {{include}} transclusion embedding to include a whole page or a single
  section into another page, with section lookup by heading anchor (independent
  of case, spacing or heading level) and guards against include cycles, see #547
  ([ff4f205](https://github.com/redimp/otterwiki/commit/ff4f205),
  [d067695](https://github.com/redimp/otterwiki/commit/d067695),
  [0ffadc5](https://github.com/redimp/otterwiki/commit/0ffadc5)).

### Bug Fixes

- Fix broken WikiLink false positives in the housekeeping scan for Mermaid
  diagram nodes, fenced code blocks and inline code spans, see #550 #556 #561
  ([4e58077](https://github.com/redimp/otterwiki/commit/4e58077) by @agu2347,
  [2472cb6](https://github.com/redimp/otterwiki/commit/2472cb6) by @agu2347,
  [4062eb8](https://github.com/redimp/otterwiki/commit/4062eb8)).
- Allow single-line embeddings whose options contain a pipe (e.g.
  {{PageIndex|src=*}}) to render, by ordering the embedding block rule ahead of
  the table rules
  ([9d97bd4](https://github.com/redimp/otterwiki/commit/9d97bd4)).
- Serve the editor via an ?edit query flag, see #555
  ([19dc33e](https://github.com/redimp/otterwiki/commit/19dc33e)).
- Prevent blockquotes, fancy blocks, alerts, folded blocks and spoilers from
  rendering behind a floated infobox, see #559
  ([e04968d](https://github.com/redimp/otterwiki/commit/e04968d)).

### Dependencies

- Bump gitpython from 3.1.57 to 3.1.58, see #551
  ([88760ba](https://github.com/redimp/otterwiki/commit/88760ba) by @dependabot).
- Pin the lxml version explicitly, as a transitive dependency of feedgen, for
  armv7l wheel support in the docker images
  ([4c714e2](https://github.com/redimp/otterwiki/commit/4c714e2)).

## [v2.23.0](https://github.com/redimp/otterwiki/releases/tag/v2.23.0) - 2026-08-05

<small>[Compare with v2.22.2](https://github.com/redimp/otterwiki/compare/v2.22.2...v2.23.0)</small>

### Security Fixes

- Escape user-controlled URLs in the ImageFrame and Video embeddings, which
  allowed stored XSS via attribute breakout. Thanks to @Jellexer for responsibly
  disclosing this issue
  ([c8eb5cc](https://github.com/redimp/otterwiki/commit/c8eb5cc)).
- Escape user-controlled input in renderer plugins and embeddings to prevent
  stored XSS in FancyBlocks, Fold, Math, Frontmatter and InfoBox
  ([84b911e](https://github.com/redimp/otterwiki/commit/84b911e)).

### Features

- Update backlinks when a page is renamed, covering WikiLinks, Markdown links
  and links to attachments. Controlled by a new **Update backlinks** checkbox on
  the rename page. Implemented by @ribbal, picking up the example plugin
  @skirmess contributed in #508, see #228 #508 #530
  (by @ribbal:
  [e4e2a31](https://github.com/redimp/otterwiki/commit/e4e2a31),
  [0be30e8](https://github.com/redimp/otterwiki/commit/0be30e8),
  [3027e8d](https://github.com/redimp/otterwiki/commit/3027e8d),
  [a964573](https://github.com/redimp/otterwiki/commit/a964573);
  follow-ups:
  [7203218](https://github.com/redimp/otterwiki/commit/7203218),
  [4c8bf54](https://github.com/redimp/otterwiki/commit/4c8bf54),
  [5b347bd](https://github.com/redimp/otterwiki/commit/5b347bd),
  [edd146e](https://github.com/redimp/otterwiki/commit/edd146e),
  [6290ec9](https://github.com/redimp/otterwiki/commit/6290ec9),
  [d35edc3](https://github.com/redimp/otterwiki/commit/d35edc3)).

### Bug Fixes

- Isolate DataTable initialization so one broken table does not break the others
  on the page ([a758b3e](https://github.com/redimp/otterwiki/commit/a758b3e)).

### Dependencies

- Bump gitpython from 3.1.55 to 3.1.57, see #548
  ([b83138c](https://github.com/redimp/otterwiki/commit/b83138c) by
  @dependabot).

## [v2.22.2](https://github.com/redimp/otterwiki/releases/tag/v2.22.2) - 2026-08-02

<small>[Compare with v2.22.1](https://github.com/redimp/otterwiki/compare/v2.22.1...v2.22.2)</small>

### Security Fixes

- Prevent path traversal via attachment paths and the DataTable embedding `src`
  option, which allowed reading files outside the wiki repository. Thanks to
  @NomanProdhan for responsibly disclosing this issue
  ([62a5336](https://github.com/redimp/otterwiki/commit/62a5336)).

### Dependencies

- Bump gitpython from 3.1.54 to 3.1.55 ([78d6ba6](https://github.com/redimp/otterwiki/commit/78d6ba6)).

## [v2.22.1](https://github.com/redimp/otterwiki/releases/tag/v2.22.1) - 2026-07-30

<small>[Compare with v2.22.0](https://github.com/redimp/otterwiki/compare/v2.22.0...v2.22.1)</small>

### Features

- Add a reset to remote function, see #532 ([f9c34e9](https://github.com/redimp/otterwiki/commit/f9c34e9) by @Getslow6, [fbd088f](https://github.com/redimp/otterwiki/commit/fbd088f) by @Getslow6, [f4ebcf7](https://github.com/redimp/otterwiki/commit/f4ebcf7) by @Getslow6).
- Parse space and/or comma separated roles for the permission overrides, see #541 ([1b0eff6](https://github.com/redimp/otterwiki/commit/1b0eff6) by @Getslow6).

### Bug Fixes

- Escape URLs reused as link text and href to prevent HTML entity rendering, see #545 ([d7fb717](https://github.com/redimp/otterwiki/commit/d7fb717), [11e01be](https://github.com/redimp/otterwiki/commit/11e01be)).

### Plugins

- Match leading-slash and anchored WikiLinks in the referencing pages example, see #509 #527 ([be4795c](https://github.com/redimp/otterwiki/commit/be4795c)).

### Refactoring

- Tidy up page index alignment and styling, see #539 ([d795dfb](https://github.com/redimp/otterwiki/commit/d795dfb) by @ribbal, [cffc6fa](https://github.com/redimp/otterwiki/commit/cffc6fa) by @ribbal, [e251215](https://github.com/redimp/otterwiki/commit/e251215)).

### Tests

- Isolate storage, database and config per test to stop state leaking across the suite, at the cost of a slower test run ([1c80969](https://github.com/redimp/otterwiki/commit/1c80969), [2514eb2](https://github.com/redimp/otterwiki/commit/2514eb2)).

### Dependencies

- Bump gitpython from 3.1.50 to 3.1.54, see #542 ([70f4846](https://github.com/redimp/otterwiki/commit/70f4846) by @dependabot).

## [v2.22.0](https://github.com/redimp/otterwiki/releases/tag/v2.22.0) - 2026-07-22

<small>[Compare with v2.21.1](https://github.com/redimp/otterwiki/compare/v2.21.1...v2.22.0)</small>

**Security Update**

This release addresses a critical security vulnerability. We strongly recommend
updating to this version as soon as possible. User-supplied revision parameters
were passed to git without validation, allowing a revision beginning with `-` to
be interpreted as a git command-line option. This could be abused to overwrite
pages or disclose files at the repository root (CWE-88). Thanks to @tonghuaroot
for responsibly disclosing this issue and bringing it to our attention.

### Security Fixes

- Reject invalid git revisions to prevent argument injection ([799aff4](https://github.com/redimp/otterwiki/commit/799aff4)).

### Features

- Add the possibility to override the roles for the read/write/upload/admin permissions, see #525 ([e4a59e8](https://github.com/redimp/otterwiki/commit/e4a59e8) by @Getslow6, [e132d52](https://github.com/redimp/otterwiki/commit/e132d52) by @Getslow6).
- Rework the page index: display the full page path for the list-style index, extend the page index title and align the heading toggle, see #534 #538 ([6e52a89](https://github.com/redimp/otterwiki/commit/6e52a89) by @ribbal, [1c71047](https://github.com/redimp/otterwiki/commit/1c71047) by @ribbal, [7b26aeb](https://github.com/redimp/otterwiki/commit/7b26aeb) by @ribbal, [3dfb593](https://github.com/redimp/otterwiki/commit/3dfb593) by @ribbal, [ca36eff](https://github.com/redimp/otterwiki/commit/ca36eff), [d131be2](https://github.com/redimp/otterwiki/commit/d131be2)).
- Enhance the referencing pages plugin, see #527 ([cad752b](https://github.com/redimp/otterwiki/commit/cad752b) by @ribbal).

### Bug Fixes

- Fix page index alignment, see #531 ([f1a6fd4](https://github.com/redimp/otterwiki/commit/f1a6fd4) by @Getslow6, [cf76708](https://github.com/redimp/otterwiki/commit/cf76708)).

### Dependencies

- Bump pillow from 12.2.0 to 12.3.0, see #536 ([d7e26aa](https://github.com/redimp/otterwiki/commit/d7e26aa) by @dependabot).

## [v2.21.1](https://github.com/redimp/otterwiki/releases/tag/v2.21.1) - 2026-07-12

<small>[Compare with v2.21.0](https://github.com/redimp/otterwiki/compare/v2.21.0...v2.21.1)</small>

### Bug Fixes

- Unescape pipes in table cells like GFM, see #500 ([1af90ef](https://github.com/redimp/otterwiki/commit/1af90ef)).
- Allow repository management configuration via environment variables, see #522 ([3e3a8df](https://github.com/redimp/otterwiki/commit/3e3a8df)).
- Fix alignment on the figure embedding, see #523 ([860f0a7](https://github.com/redimp/otterwiki/commit/860f0a7) by @ribbal).
- Do not create preferences that shadow the environment configuration ([0fd5373](https://github.com/redimp/otterwiki/commit/0fd5373)).

### Dependencies

- Update mistune to 3.3.3 ([dd6909a](https://github.com/redimp/otterwiki/commit/dd6909a)).

## [v2.21.0](https://github.com/redimp/otterwiki/releases/tag/v2.21.0) - 2026-07-04

<small>[Compare with v2.20.8](https://github.com/redimp/otterwiki/compare/v2.20.8...v2.21.0)</small>

### Features: CodeMirror 6

Finally CodeMirror 6 is here. The majority of work has been done by @onovy in #464.

- Migrate the editor from CodeMirror 5 to CodeMirror 6: the vendored CM5 files are replaced
  by a single bundle built from source with esbuild, all editor features (markdown formatting
  helpers, table editing, list continuation and indentation, link handling, search dialog,
  inline attachment upload and preview toggle) have been ported, and GFM support (task lists,
  strikethrough, tables) is enabled, see #464 #520
  ([1c76bd9](https://github.com/redimp/otterwiki/commit/1c76bd9), [cd08166](https://github.com/redimp/otterwiki/commit/cd08166), [b8492a4](https://github.com/redimp/otterwiki/commit/b8492a4), [cea3dab](https://github.com/redimp/otterwiki/commit/cea3dab), [aa87116](https://github.com/redimp/otterwiki/commit/aa87116), [13d75bb](https://github.com/redimp/otterwiki/commit/13d75bb), [d1283db](https://github.com/redimp/otterwiki/commit/d1283db) by @onovy).
- Add syntax highlighting for wikilinks and embeddings in the editor, see #520 ([e1fbc03](https://github.com/redimp/otterwiki/commit/e1fbc03), [403cfce](https://github.com/redimp/otterwiki/commit/403cfce), [c6011e6](https://github.com/redimp/otterwiki/commit/c6011e6)).
- Highlight trailing whitespace in the editor, see #520 ([2d53b93](https://github.com/redimp/otterwiki/commit/2d53b93)).
- Use a 4-space indent unit in the editor to match the wiki's markdown conventions, see #520 ([2825582](https://github.com/redimp/otterwiki/commit/2825582)).
- Enable autocorrect and autocapitalize in the editor on mobile, see #520 ([f852d2d](https://github.com/redimp/otterwiki/commit/f852d2d)).

### Bug Fixes

- Restore visual parity with the CM5 editor in both light and dark themes: nested list depth
  coloring, grey inline and fenced code, and the checkbox color, see #520
  ([3b7c05f](https://github.com/redimp/otterwiki/commit/3b7c05f), [c26a8c4](https://github.com/redimp/otterwiki/commit/c26a8c4), [6e8419a](https://github.com/redimp/otterwiki/commit/6e8419a), [0a01cac](https://github.com/redimp/otterwiki/commit/0a01cac), [28a515f](https://github.com/redimp/otterwiki/commit/28a515f), [ff0d7aa](https://github.com/redimp/otterwiki/commit/ff0d7aa), [a422d02](https://github.com/redimp/otterwiki/commit/a422d02) by @onovy).
- Fix the invisible editor selection in dark mode caused by a CSS specificity issue, see #520 ([8d6d144](https://github.com/redimp/otterwiki/commit/8d6d144) by @onovy).
- Prevent content duplication when pasting an image in the editor, see #520 ([b0a8acd](https://github.com/redimp/otterwiki/commit/b0a8acd)).
- Preserve the cursor position when an inline attachment upload completes, see #520 ([764514a](https://github.com/redimp/otterwiki/commit/764514a)).
- Fix dark mode colors of the DataTable selector dropdown, see #519 ([484211a](https://github.com/redimp/otterwiki/commit/484211a)).
- Remove accidental globals in otterwiki.js ([5786c57](https://github.com/redimp/otterwiki/commit/5786c57)).
- Match article headings for the sidebar table of contents highlight ([8629caa](https://github.com/redimp/otterwiki/commit/8629caa)).
- Use per-platform pip caches in docker builds ([bfc5e73](https://github.com/redimp/otterwiki/commit/bfc5e73)).

### Refactoring

- Move the frontend sources and npm tooling into `frontend/`, see #520 ([483ccdf](https://github.com/redimp/otterwiki/commit/483ccdf)).

### Dependencies

- Bump esbuild from 0.19.12 to 0.28.1 and rebuild the editor bundle, see #521 ([33b5313](https://github.com/redimp/otterwiki/commit/33b5313) by @dependabot, [5fa9962](https://github.com/redimp/otterwiki/commit/5fa9962)).

## [v2.20.8](https://github.com/redimp/otterwiki/releases/tag/v2.20.8) - 2026-07-01

<small>[Compare with v2.20.7](https://github.com/redimp/otterwiki/compare/v2.20.7...v2.20.8)</small>

### Security Fixes

- Reject backslash open-redirect bypass in the login redirect ([7681e4f](https://github.com/redimp/otterwiki/commit/7681e4f)).

### Features

- Add column0 option for 0-based CSV column selection, see #519 ([da90ae8](https://github.com/redimp/otterwiki/commit/da90ae8)).

### Bug Fixes

- Prevent InfoBox overflow on narrow viewports, see #515 ([17ba350](https://github.com/redimp/otterwiki/commit/17ba350)).
- Use page header capitalization in breadcrumbs, see #516 ([8e36f83](https://github.com/redimp/otterwiki/commit/8e36f83)).
- Keep post-login redirect relative, see #517 ([f871fef](https://github.com/redimp/otterwiki/commit/f871fef)).
- Fix saving the page index session state in Safari, see #514 ([9537cf9](https://github.com/redimp/otterwiki/commit/9537cf9) by @ribbal).

### Refactoring

- Limit breadcrumb header read to 512 bytes ([eebf9d2](https://github.com/redimp/otterwiki/commit/eebf9d2)).

## [v2.20.7](https://github.com/redimp/otterwiki/releases/tag/v2.20.7) - 2026-06-20

<small>[Compare with v2.20.6](https://github.com/redimp/otterwiki/compare/v2.20.6...v2.20.7)</small>

### Security Fixes

- Use HMAC with `SECRET_KEY` for the webhook hash, generate the webhook URL server-side,
  and add `GIT_REMOTE_PULL_URL_SECURE` for backward-compatible hashes, see #443 ([bc77b7d](https://github.com/redimp/otterwiki/commit/bc77b7d) by @onovy).
- Prevent style attribute XSS in InfoBox, ImageFrame and Figure embeddings ([8c5d311](https://github.com/redimp/otterwiki/commit/8c5d311)).
- Deny any possibility for malicious redirects, see #504 ([15f5a86](https://github.com/redimp/otterwiki/commit/15f5a86) by @deseven).
  Thanks to @Fushuling for reaching out and bringing this potential security risk to our attention.

### Features

- Open external links in a new tab with an icon, see #215 #507 ([e18304f](https://github.com/redimp/otterwiki/commit/e18304f) by @ribbal).
- Allow multiple sub-tree items to be unfolded in the page index, see #512 ([df49a45](https://github.com/redimp/otterwiki/commit/df49a45) by @ribbal).

### Bug Fixes

- Add a TOP focus option and unfold all folders when focus is OFF, see #506 ([0bc25d8](https://github.com/redimp/otterwiki/commit/0bc25d8)).
- Safely encode DataTable caption using `json.dumps`, see #502 ([8911f1a](https://github.com/redimp/otterwiki/commit/8911f1a) by @turfin-logic).
- Lowercase crumb paths for `isdir` checks on case-sensitive filesystems ([d5b1bdc](https://github.com/redimp/otterwiki/commit/d5b1bdc)).
- Fix referencing pages plugin, see #498 ([473ec48](https://github.com/redimp/otterwiki/commit/473ec48) by @ribbal).

## [v2.20.6](https://github.com/redimp/otterwiki/releases/tag/v2.20.6) - 2026-05-31

<small>[Compare with v2.20.5](https://github.com/redimp/otterwiki/compare/v2.20.5...v2.20.6)</small>

### Features

- Use a dedicated og:image meta image ([0f40bfe](https://github.com/redimp/otterwiki/commit/0f40bfe)).
- Add `style` option to `PageIndexEmbedding` ([1c0b51a](https://github.com/redimp/otterwiki/commit/1c0b51a)).

### Bug Fixes

- Add apple-touch-icon and web manifest for Safari/iOS, see #501 ([08f509e](https://github.com/redimp/otterwiki/commit/08f509e), [2d07352](https://github.com/redimp/otterwiki/commit/2d07352)).
- Filter non-existing prefixes in create page form, see #491 ([09fffb7](https://github.com/redimp/otterwiki/commit/09fffb7)).
- Keep Tools menu and Edit button on Rename/Delete forms, see #494 ([02a1d77](https://github.com/redimp/otterwiki/commit/02a1d77)).
- Show Custom Menu and Page Index consistently in sidebar, see #493 ([4fc19b4](https://github.com/redimp/otterwiki/commit/4fc19b4)).
- Focus preview so it can be scrolled with page up/down ([7c2e68e](https://github.com/redimp/otterwiki/commit/7c2e68e)).
- Place preview cursor on lines ending with images or links ([c7c69fa](https://github.com/redimp/otterwiki/commit/c7c69fa)).

### Dependencies

- Upgrade Debian in Docker, see #488 ([7747a8c](https://github.com/redimp/otterwiki/commit/7747a8c) by @onovy).

## [v2.20.5](https://github.com/redimp/otterwiki/releases/tag/v2.20.5) - 2026-05-17

<small>[Compare with v2.20.4](https://github.com/redimp/otterwiki/compare/v2.20.4...v2.20.5)</small>

### Features

- Wrap page content in `<article>` for browser reader mode ([c3ec872](https://github.com/redimp/otterwiki/commit/c3ec872)).
- Add housekeeping security check, restricted to admins, see #476 ([1109a5a](https://github.com/redimp/otterwiki/commit/1109a5a) by @deseven, [30be0d2](https://github.com/redimp/otterwiki/commit/30be0d2)).
- Report passed security checks alongside issues, see #476 ([0e4c76e](https://github.com/redimp/otterwiki/commit/0e4c76e)).

### Bug Fixes

- Set autofocus on the main content wrapper ([d6928e0](https://github.com/redimp/otterwiki/commit/d6928e0)).
- Correct blame link to historic revision, see #484 ([bc38ec3](https://github.com/redimp/otterwiki/commit/bc38ec3)).
- Set `<title>` for blame, about, syntax, help, draft, 404, and edit pages, see #485 ([e15dbef](https://github.com/redimp/otterwiki/commit/e15dbef), [dc7dc4a](https://github.com/redimp/otterwiki/commit/dc7dc4a) by @civviGH).
- Render repeated footnote references with same number ([4179fe1](https://github.com/redimp/otterwiki/commit/4179fe1)).
- Log mermaid parse errors to the browser console ([f81c4a4](https://github.com/redimp/otterwiki/commit/f81c4a4)).
- Serve SVG attachments without PIL thumbnailing ([2c4a4b1](https://github.com/redimp/otterwiki/commit/2c4a4b1)).
- Forward to original page after login from all permission gates, see #483 ([3734d93](https://github.com/redimp/otterwiki/commit/3734d93) by @Harriotskelli, [01327dd](https://github.com/redimp/otterwiki/commit/01327dd), [faa85d5](https://github.com/redimp/otterwiki/commit/faa85d5)).

### Dependencies

- Bump gitpython from 3.1.47 to 3.1.50, see #482 ([f9b72f4](https://github.com/redimp/otterwiki/commit/f9b72f4), [d3418e4](https://github.com/redimp/otterwiki/commit/d3418e4) by @dependabot).
- Bump mistune from 3.2.0 to 3.2.1, see #479 ([8db1217](https://github.com/redimp/otterwiki/commit/8db1217) by @dependabot).

## [v2.20.4](https://github.com/redimp/otterwiki/releases/tag/v2.20.4) - 2026-05-01

<small>[Compare with v2.20.3](https://github.com/redimp/otterwiki/compare/v2.20.3...v2.20.4)</small>

### Bug Fixes

- Fix improper text wrapping in sidebar ([e2fa225](https://github.com/redimp/otterwiki/commit/e2fa225) by @jr-krandino).
- Keep sidebar tree indicator inline with long pagenames ([125cb86](https://github.com/redimp/otterwiki/commit/125cb86)).
- Load MathJax for plain `$...$` and `$$...$$` math, see #474 ([76898f6](https://github.com/redimp/otterwiki/commit/76898f6)).
- `titleSs()` handles apostrophes correctly, see #453 ([257fbc9](https://github.com/redimp/otterwiki/commit/257fbc9)).

## [v2.20.3](https://github.com/redimp/otterwiki/releases/tag/v2.20.3) - 2026-04-26

<small>[Compare with v2.20.2](https://github.com/redimp/otterwiki/compare/v2.20.2...v2.20.3)</small>

### Features

- Add `/.well-known/change-password` redirect to settings, implementing the W3C well-known change password URL spec ([591ea25](https://github.com/redimp/otterwiki/commit/591ea25) by @onovy).

### Bug Fixes

- Render fold and spoiler blocks correctly after lists, related to #450 ([be08160](https://github.com/redimp/otterwiki/commit/be08160)).
- Make spoiler example functional in help/syntax page, see #463 ([87e1282](https://github.com/redimp/otterwiki/commit/87e1282)).
- Preserve indentation in commit diff view ([e8dbab9](https://github.com/redimp/otterwiki/commit/e8dbab9) by @onovy).

### Dependencies

- Bump gitpython from 3.1.44 to 3.1.47 ([fbb5cf2](https://github.com/redimp/otterwiki/commit/fbb5cf2) by @dependabot).
- Bump pillow from 12.1.1 to 12.2.0 ([3869aa6](https://github.com/redimp/otterwiki/commit/3869aa6) by @dependabot).
- Upgrade mermaid 11.12.3 to 11.14.0 ([57b72f9](https://github.com/redimp/otterwiki/commit/57b72f9) by @fidergo-stephane-gourichon).
- Upgrade MathJax 3.2.0 to 4.1.1 ([34f8e18](https://github.com/redimp/otterwiki/commit/34f8e18) by @fidergo-stephane-gourichon).
- Upgrade sortablejs 1.15.3 to 1.15.7 ([2b74c6c](https://github.com/redimp/otterwiki/commit/2b74c6c) by @fidergo-stephane-gourichon).
- Upgrade htmx 2.0.6 to 2.0.8 ([49a4309](https://github.com/redimp/otterwiki/commit/49a4309) by @fidergo-stephane-gourichon).

### Misc

- Helm chart: use `Recreate` as deployment strategy ([ac4d351](https://github.com/redimp/otterwiki/commit/ac4d351)).

## [v2.20.2](https://github.com/redimp/otterwiki/releases/tag/v2.20.2) - 2026-04-09

<small>[Compare with v2.20.1](https://github.com/redimp/otterwiki/compare/v2.20.1...v2.20.2)</small>

### Bug Fixes

- Render alerts correctly after lists, see #450 ([6b02637](https://github.com/redimp/otterwiki/commit/6b02637)).
- Redirect to `/` with toast when path sanitizes to empty pagename ([357deb8](https://github.com/redimp/otterwiki/commit/357deb8)).

## [v2.20.1](https://github.com/redimp/otterwiki/releases/tag/v2.20.1) - 2026-04-04

<small>[Compare with v2.20.0](https://github.com/redimp/otterwiki/compare/v2.20.0...v2.20.1)</small>

### Features

- New `{{Figure}}` embedding for wrapping content blocks ([7e72dc1](https://github.com/redimp/otterwiki/commit/7e72dc1)).
- Added YouTube support to `{{Video}}` embedding ([b3bd208](https://github.com/redimp/otterwiki/commit/b3bd208a036280b17745a1a6dcdd8e2e84be9551), [89459a5](https://github.com/redimp/otterwiki/commit/89459a5c6e179318290e2830e8a2584621d3ac1b)).
- Added `src=` option to `{{ImageFrame}}` for embedding image attachments ([f0dbe4c](https://github.com/redimp/otterwiki/commit/f0dbe4c952d212690c344d0dc86ee4148145d189)).
- Support absolute `src=` paths in `{{DataTable}}` ([881c1f0](https://github.com/redimp/otterwiki/commit/881c1f093c486364d2ba0dcd37e68be928edc3b3)).

### Bug Fixes

- Fix inline markdown rendering in embeddings help ([c89ac59](https://github.com/redimp/otterwiki/commit/c89ac5969f5f82476527280779e070e868518d44)).
- Anchor fold/spoiler blocks to line start ([a015195](https://github.com/redimp/otterwiki/commit/a015195602de26b1db941472b6ae83cffb50db81)).
- Support parenthesis-delimited titles in link reference definitions ([1facd98](https://github.com/redimp/otterwiki/commit/1facd98af78bda78f3a48aa4703bb47a1d8c3c78)).

### Refactoring

- Move `{{InfoBox}}` and `{{ImageFrame}}` inline styles to `static_css()` classes ([5f71637](https://github.com/redimp/otterwiki/commit/5f71637d9d7a3414e49fc1369dbd6523cbe4f8cf))
  and ([22ceb2e](https://github.com/redimp/otterwiki/commit/22ceb2e3ee3ab0b1b66efb1ed14f914dbbd9e562)).

## [v2.20.0](https://github.com/redimp/otterwiki/releases/tag/v2.20.0) - 2026-04-01

<small>[Compare with v2.19.0](https://github.com/redimp/otterwiki/compare/v2.19.0...v2.20.0)</small>

### Security Fixes

- Add CSRF protection via `SameSite=Lax` cookies and `Flask-WTF` tokens ([5bea252](https://github.com/redimp/otterwiki/commit/5bea25261d726415b45c54f0fa48dbb73378ad98) by @onovy).
  This is controlled by `WTF_CSRF_ENABLED` which defaults to `True` and
  `WTF_CSRF_TIME_LIMIT` which defaults to `86400`.
- Make password reset tokens single-use, disable remember-me on reset ([75152f6](https://github.com/redimp/otterwiki/commit/75152f6ca4292b9c4209fefb24b5f7b7053545a5) by @onovy).
- Escape mermaid code block content to prevent XSS ([1747d89](https://github.com/redimp/otterwiki/commit/1747d89013105773c8ac23db5d032a65049e55b4) by @onovy).
- Add security response headers ([3682750](https://github.com/redimp/otterwiki/commit/3682750feff8d22dfbc76ecb04f4c04f1c7a3ec7) by @onovy).
- Remove ambiguous `|safe` from commit message rendering in templates ([c60420f](https://github.com/redimp/otterwiki/commit/c60420f6862f2d89093d6aba484620faf9e43f15) by @onovy).
- Prevent account enumeration via generic recovery messages ([7ded053](https://github.com/redimp/otterwiki/commit/7ded05380a3abde3118196f21e9c890d446d0403) by @onovy).

### Features

- Add configuration options for CSRF protection ([73e5516](https://github.com/redimp/otterwiki/commit/73e5516cec93a43c52da358dea2892adab968653)).
- Make security response headers configurable ([62cebe6](https://github.com/redimp/otterwiki/commit/62cebe63724d121132005315e88a9fdf21acd885)).

### Bug Fixes

- Store `HOME_PAGE` in preferences on update, see #439 ([ccd1a54](https://github.com/redimp/otterwiki/commit/ccd1a54266fa13423f14738e4919ad9c2573c0a6)).
- Fix font-size for `<pre>` and `<code>` elements ([c0086dd](https://github.com/redimp/otterwiki/commit/c0086dd6a1b67b5c2ff23e91dfdc328601b03ed4)).
- Ensure empty `SERVER_NAME` is set to None ([2e2c793](https://github.com/redimp/otterwiki/commit/2e2c79324ed3aa10bf836c83353b259c14e1b890)).

### Dependencies

- Bump pygments from 2.18.0 to 2.20.0 ([f744ed8](https://github.com/redimp/otterwiki/commit/f744ed82a68a7e6751abb492b96287f315199bf7) by @onovy).
- Bump pygments from 2.19.2 to 2.20.0 ([4ac8e38](https://github.com/redimp/otterwiki/commit/4ac8e382d3827529d637fe7dd5242b23a5a37d4a) by @dependabot).

## [v2.19.0](https://github.com/redimp/otterwiki/releases/tag/v2.19.0) - 2026-03-28

<small>[Compare with v2.18.2](https://github.com/redimp/otterwiki/compare/v2.18.2...v2.19.0)</small>

### Security Fixes

- Prevent XSS via flash message toast ([f0f4da9](https://github.com/redimp/otterwiki/commit/f0f4da92f98f37c35ce37c13214f267d80af1d04) by @onovy).
- Prevent ReDoS via user-supplied regex with timeout in search ([0c84d58](https://github.com/redimp/otterwiki/commit/0c84d582d065922d6b9d9ea30307eecf5c78880f) by @onovy).

### Bug Fixes

- Handle non-UTF-8 files gracefully instead of crashing ([f81a173](https://github.com/redimp/otterwiki/commit/f81a1732cd6fa3fe862be5c42e1c60902de34d29)).
- Correct math block parsing in code spans, lists and inline contexts ([0ef7138](https://github.com/redimp/otterwiki/commit/0ef7138374e25ad015eeba4705ca7b753f1f49e8)).
- Inline math blocks must be more than `$` or `$$` ([593aba4](https://github.com/redimp/otterwiki/commit/593aba41fb5608f41d59ce34c1cf2362ad0a9227)).
- Fix multi-paragraph fancy blocks by replacing `$` with `\Z` in scanner pattern ([3a49e3c](https://github.com/redimp/otterwiki/commit/3a49e3cacc6a4a02f7a8f70f449bbfe83d3eac70) by @onovy).
- Swap footnote ref id/href so multi-reference footnotes produce valid anchors ([04feafa](https://github.com/redimp/otterwiki/commit/04feafa72fa4ae3d417f70b926802cd03c3be78d) by @onovy).
- Correct `[A-z]` regex typo to `[A-Za-z]` in embedding name pattern ([2422d91](https://github.com/redimp/otterwiki/commit/2422d91eb912e0e31bb243ee629ef3484162a8f0) by @onovy).
- Fix `_findTable` function name ([4ea9bff](https://github.com/redimp/otterwiki/commit/4ea9bff9109767cfcd0ea1054ddf5c4bb589da8c) by @onovy).
- Remove dead code in mermaid `block_code` branch ([581310c](https://github.com/redimp/otterwiki/commit/581310c5d82bb865f97b7c995591c5458c3f6efc) by @onovy).

### Dependencies

- Upgrade mistune from 2.0.5 to 3.2.0 ([abf3d61](https://github.com/redimp/otterwiki/commit/abf3d615690d8016f684607f6bf49d88e0691e0b) by @onovy).

### Misc

- Helm chart: fix `storageClassName`, update version ([04d308f](https://github.com/redimp/otterwiki/commit/04d308ff7d31700e20baea657d43a784f88dc548)).
- Clean up template newlines ([392e58c](https://github.com/redimp/otterwiki/commit/392e58cc77319210633d4cf9a73c4d2309a4e07c)).

## [v2.18.2](https://github.com/redimp/otterwiki/releases/tag/v2.18.2) - 2026-03-22

<small>[Compare with v2.18.1](https://github.com/redimp/otterwiki/compare/v2.18.1...v2.18.2)</small>

### Features

- New `{{PageIndex}}` embedding that renders the page index of subpages ([ed6d1df](https://github.com/redimp/otterwiki/commit/ed6d1df8aa053eaf6a5f733ed6244c101a8cc89b)).
- New `sidebarPageIndex` plugin hook for sidebar page index filter and sort ([f98af59](https://github.com/redimp/otterwiki/commit/f98af593cd36f57cf70676812fe60b34203a30f7) by @Rengyr).

### Bug Fixes

- `clean_html` fix, additional permission checks, fixed login redirects ([4c92ebc](https://github.com/redimp/otterwiki/commit/4c92ebcd21dae6a9f0682925442ac51b7ad2099c) by @deseven).
- Typos in help, allow more tags and attributes in `clean_html` ([a942327](https://github.com/redimp/otterwiki/commit/a94232776ea306111ff0cd8cfc3a3ed903005815)).
- Prepend preview cursor if found in a fancy block, see #377 ([2b8c44c](https://github.com/redimp/otterwiki/commit/2b8c44cc0dd1f239820765ee2a274a2472bf1826)).
- Embedding key value parsing, see #413 ([4edba9c](https://github.com/redimp/otterwiki/commit/4edba9c97876c88b0ca1c1d298fdfb308718e7b6)).

### Documentation

- Added documentation for general use of embeddings ([3dc9cfa](https://github.com/redimp/otterwiki/commit/3dc9cfa6fd9bd4fb92f9400db96c9451d2671817)).
- Add example for sidebar page index plugin ([65c60e2](https://github.com/redimp/otterwiki/commit/65c60e221e67b8fb8f7fd737cb51e3a43f74c30b) by @Rengyr).
- Added note that the hooks has to modify `sidebarPageIndexEntries` in-place ([1cf1a45](https://github.com/redimp/otterwiki/commit/1cf1a45b277dc1dbafd0b79852c1d52859801e8c)).

## [v2.18.1](https://github.com/redimp/otterwiki/releases/tag/v2.18.1) - 2026-03-17

<small>[Compare with v2.18.0](https://github.com/redimp/otterwiki/compare/v2.18.0...v2.18.1)</small>

**Security Update**

This release addresses a critical security vulnerability. We strongly recommend
updating to this version as soon as possible. The vulnerability allowed users
who were logged in but did not have administrator privileges to modify application
preferences, potentially leading to unauthorized changes and unauthorized access.

### Security Fix

- added missing guards (and tests) in preferences ([#415](https://github.com/redimp/otterwiki/pull/415) by Schuyler Erle/@schuyler and [711f344](https://github.com/redimp/otterwiki/commit/711f344ac7b4a279bdac97b80f2098d5ab62fb1f) by @redimp).

### Bug Fixes

- support Unicode and escaped equals in option keys ([af52da9](https://github.com/redimp/otterwiki/commit/af52da96679641003ce3083b759d2029d09dfaea) by Ralph Thesen).
- add docker labels to production stage and not compile-stage ([bacc848](https://github.com/redimp/otterwiki/commit/bacc8483ce68f6fd1cb289a56c4620f1eb587967) by Maksymilian Wrzesień/@m-wrzesien).
- typo in AttachmentList documentation ([dad590e](https://github.com/redimp/otterwiki/commit/dad590e5e44c05a83809ce1c4abe872244ad99fe) by Ralph Thesen).

## [v2.18.0](https://github.com/redimp/otterwiki/releases/tag/v2.18.0) - 2026-03-14

<small>[Compare with v2.17.3](https://github.com/redimp/otterwiki/compare/v2.17.3...v2.18.0)</small>

### Features

- **Experimental!** New embedding system: `{{embedding ...}}` blocks in pages ([d1cf80d](https://github.com/redimp/otterwiki/commit/d1cf80d9e915fb6ef845830c167e7456ad18ebc8)),
  with built-in embeddings:
  - `{{InfoBox}}` display structured information next to the main content, see #334
  - `{{ImageFrame}}` display a image in a framed box next to the main content, see #178
  - `{{DataTable}}` turn any markdown table in a page-, sort- and searchable data table, see #391.
    - `{{DataTable|src=...}}` supports importing CSV attachments as datatable ([c2415db](https://github.com/redimp/otterwiki/commit/c2415db96ac9880a7dc7d119d823e19eed0d42de)).
  - `{{Video}}` embed a video from an url or an attachment into a wiki page
  - `{{AttachmentList}}` display the attachments to the page in various styles, this was discussed in #391.
- New Flask CLI for user management, including password removal/generation, see #401 #402 ([9112672](https://github.com/redimp/otterwiki/commit/91126722a0462cbaf68eb343e8e4cdba8c01639a) by @deseven).
- New `ADMIN_USER_EMAIL` setting for controlled admin registration, see #353 ([0178ab6](https://github.com/redimp/otterwiki/commit/0178ab6f30762faa41955eb854d347e03c106c22)).
- New `DEFAULT_COMMIT_MESSAGE` setting, see #379 ([c979385](https://github.com/redimp/otterwiki/commit/c979385cb3d29ee396acd653a34f7ecf3940453f)).
- Inline attachment improvements, see #407 ([e951fed](https://github.com/redimp/otterwiki/commit/e951fed28bf35323b249b6cf097322c5f242d63e) by @deseven).
- Added `SERVER_NAME` to Application Preferences, ([75977a2](https://github.com/redimp/otterwiki/commit/75977a269e048897f71ccee7393ebb48a89f39e5)).
  Thanks to @LeaveerWang and @BrookeYangRui for reaching out and bringing potential security
  risks when running the app without `SERVER_NAME` and not behind a reverse proxy to our
  attention, see [otterwiki.com](https://otterwiki.com/-/commit/7eb36f).
- `clean_html` rewrite with custom allow list support ([35b9bcd](https://github.com/redimp/otterwiki/commit/35b9bcd1abe18b41e00307bece883cf8ab6f0e5e) by @deseven).
- Added more icons for additional attachment mime-types ([5aa6eb1](https://github.com/redimp/otterwiki/commit/5aa6eb1ffdd4fb7f61bb85e9d1a787852afb7386)).
- Updates in the plugin system:
  - page life cycle hooks `page_saved`, `page_deleted`, `page_renamed` ([5c6a833](https://github.com/redimp/otterwiki/commit/5c6a833a34de5d4d09ed603fc163f73e99c676cc) by Schuyler Erle/@schuyler).
  - `page_render_context` hook ([686859c](https://github.com/redimp/otterwiki/commit/686859c8be24d420feedc13c3682b5b38af699d5))
  - `static_css` hook for adding css used by a plugin ([1d16d94](https://github.com/redimp/otterwiki/commit/1d16d94ff0a2b70e1ea6b8bf4a75e583be4f1130) by @redimp).
  - `renderer_javascript` hook for plugins to inject JavaScript into rendered pages ([1d16d94](https://github.com/redimp/otterwiki/commit/1d16d94ff0a2b70e1ea6b8bf4a75e583be4f1130)).
  - `embedding_parse` and `embedding_render` hooks for custom `{{embedding ...}}` blocks ([d1aa50e](https://github.com/redimp/otterwiki/commit/d1aa50ea09aacb6f6c67fc510d7ec28909c1382c)).
  - `info` and `help` hooks for plugin self-documentation and grouping by category.
  - `url_request` and `url_admin_request` hooks for handling requests to `/-/plugin/<name>/` and `/-/admin/plugin/<name>/`.

### Bug Fixes

- Added a light mode sidebar CSS rule ([da31071](https://github.com/redimp/otterwiki/commit/da310711f8eef439bd5cdb63607beb8727ef1fc8) by @ryanwhowe).
- Vertical jumps in sidebar when changing pages ([d4b558e](https://github.com/redimp/otterwiki/commit/d4b558e5511a54d51741ea7c2c6a69e69ba1599f) by @tvanas) with additional input from @ryanwhowe in #410.
- Replace preview watermark with a lighter version ([cfee9d3](https://github.com/redimp/otterwiki/commit/cfee9d3b62db68b115e13f6136570eb6e5402a3e) by Gabriele Bartoli/@Prodeguerriero).
- Editor table reformat not affecting other blocks ([bcfe326](https://github.com/redimp/otterwiki/commit/bcfe326fec022330b09c200ec5aa5bb7e839a25d)).
- Don't escape text in links, markdown in link text is allowed ([70a5911](https://github.com/redimp/otterwiki/commit/70a59118028186c4ae9580324efcd1326824f0dc)).
- Prevent zoom into forms on iOS ([169669f](https://github.com/redimp/otterwiki/pull/398/changes/169669ff2bac9ae58959c6b0125e8bbb762b5f43) by @gokomer)

### Dependencies

- Updated mermaid to 11.12.3 ([fbd44f9](https://github.com/redimp/otterwiki/commit/fbd44f91aea3b1d51005a8b3f6fb2d1594a5c3f7)).
- Added simple-datatables for DataTable embedding ([1b950a5](https://github.com/redimp/otterwiki/commit/1b950a56cf8eaa72095410340822457d5ae21279)).

## [v2.17.3](https://github.com/redimp/otterwiki/releases/tag/v2.17.3) - 2026-02-22

<small>[Compare with v2.17.2](https://github.com/redimp/otterwiki/compare/v2.17.2...v2.17.3)</small>

### Features

- Docker images now got the labels added required for `renovate` to deploy the changelog, see #387 ([73a24a2](https://github.com/redimp/otterwiki/commit/73a24a2b79edae35298a00fa5de80bf19e34eb0d) by @m-wrzesien).
- Housekeeping now provides a checker for broken WikiLinks, see #388 ([35576bd](https://github.com/redimp/otterwiki/commit/35576bd38124d78c48ff3f0fc30384120d94d800) by @deseven).
- current page is highlighted in the sidebar, see #393 ([9c8b35a](https://github.com/redimp/otterwiki/pull/393/changes/9c8b35ac7a41503400b3f5a538ffc5238049f919) by @ryanwhowe)
- Plugin system got new hooks, fixed default values for hooks, see #386 by @deseven.

### Bug Fixes

- links and images rendered from markdown were not escaped, this bug was introduced in 2.16.0
  ([1722ab9](https://github.com/redimp/otterwiki/commit/1722ab93ab2aa0d60026f05ce4cd0a6471677a30) by @redimp).

## [v2.17.2](https://github.com/redimp/otterwiki/releases/tag/v2.17.2) - 2026-02-11

<small>[Compare with v2.17.1](https://github.com/redimp/otterwiki/compare/v2.17.1...v2.17.2)</small>

### Bug Fixes

- Enable `/` hotkey for keyboard layouts needing shift to type '/', see #383 ([6ee5592](https://github.com/redimp/otterwiki/commit/6ee55922ca68f8c9d47e5d8fba31f57bad23a8b8) by @redimp).
- preserve (and display) multiple spaces in codespans, see #382 ([0f669d8](https://github.com/redimp/otterwiki/commit/0f669d8f6033b74b4d0e6d60e73815a99ca4998d) by @redimp).
- confusing editor behaviour on URL pasting, see #380 ([2f73bdf](https://github.com/redimp/otterwiki/commit/2f73bdfa45df4b18d72dac59c241f6332f90f499) by @deseven).

### Plugins

- `plugin_redlinks`: fixed page lowercase logic, see #376 ([0d4b80c](https://github.com/redimp/otterwiki/commit/0d4b80cf46a004307b53eb926fc65f7e12b36f89) by @freddyheppell)

## [v2.17.1](https://github.com/redimp/otterwiki/releases/tag/v2.17.1) - 2026-02-02

### Bug Fixes

- fixed broken syntax page ([bc2da8b](https://github.com/redimp/otterwiki/commit/bc2da8bd03d4b03da04298f0982a201396f0ddbf) by @deseven)
- redirect not logged in users to the login page where applicable ([8b9289d](https://github.com/redimp/otterwiki/commit/8b9289d8939b6f0ae206ec2e6ea76d58f9e23bf6) by @deseven)

<small>[Compare with v2.17.0](https://github.com/redimp/otterwiki/compare/v2.17.0...v2.17.1)</small>

## [v2.17.0](https://github.com/redimp/otterwiki/releases/tag/v2.17.0) - 2026-02-01

<small>[Compare with v2.16.0](https://github.com/redimp/otterwiki/compare/v2.16.0...v2.17.0)</small>

### Features

- custom home page, see #354 ([16e1a94](https://github.com/redimp/otterwiki/commit/16e1a94212e1cf0981d20e898c242ce0e598afbc) by @deseven).
- Editor: Add Wikilinks with Title, see #357 and #358 ([466c338](https://github.com/redimp/otterwiki/pull/358/changes/466c338fc2827a55253d7bd24c286cda917c4c45) by @ryanwhowe)
- plugin hook for Wikilinks rendering and example plugin, see #363 ([6d20a5a](https://github.com/redimp/otterwiki/commit/6d20a5adede14ddfd9d445139b9e65d6e1fc3d5a) by @deseven).
- added hotkey `]` to toggle the right extra sidebar, see #366 ([4ec484e](https://github.com/redimp/otterwiki/commit/4ec484e5542801676a782bdf9e3dcade622a0764)).
- page blame: add the commit message for a better blame view, see #367 ([f51965e](https://github.com/redimp/otterwiki/commit/f51965e6d4ae8507bc1fcf9809a2c0ab8e3961a6)).

### Bug Fixes

- title-bar `SITE_NAME` title changed to `SITE_DESCRIPTION`, see #356 ([85a110d](https://github.com/redimp/otterwiki/commit/85a110dd0362fbf1b96aa466e2fc90679fd5dbe4)).
- icon alignments in sidebar, see #362 ([db70758](https://github.com/redimp/otterwiki/pull/362/changes/db707580274bddbf224612bbee5a098f9831f810) by @tvanas)
- lowercase GitHub-style alerts, see #360 ([1c6876d](https://github.com/redimp/otterwiki/pull/360/changes/1c6876dafb7718180d5ef3cf33da76ccfd7fcda2) by @aimileus)

## [v2.16.0](https://github.com/redimp/otterwiki/releases/tag/v2.16.0) - 2026-01-18

<small>[Compare with v2.15.2](https://github.com/redimp/otterwiki/compare/v2.15.2...v2.16.0)</small>

### Features

- Syncing with remote repositories, see `Settings > Repository Management`.
  - automatic pulling from from the defined git remote ([111c5c1](https://github.com/redimp/otterwiki/commit/111c5c1043c12b7dfd11de31954583e3cf8193a6) by @deseven).
  - automatic pushing to the defined git remote ([8d10cc6](https://github.com/redimp/otterwiki/commit/8d10cc6d299c6d64a71f31d64a9b0acba54aefe9) by @deseven).
  - repository management manual actions ([6c89261](https://github.com/redimp/otterwiki/commit/6c892612ac8442bf4231ec213afcacd26fc9563a) by @deseven).
- More options to customize the wiki using custom css
  - added classes with levels to the pageindex items ([91d797e](https://github.com/redimp/otterwiki/commit/91d797eebc5f25621f138f323608eddd8d82fb5b)).
  - support custom fancy block styles, see #345 and #343 ([fde2bf6](https://github.com/redimp/otterwiki/pull/345/commits/fde2bf68bf05011d35a9fa4e4967db79ca636f30) by @freddyheppell).
  - make pages customizable via css based on their pathname ([PR#349](https://github.com/redimp/otterwiki/pull/349) by @freddyheppell).
- Improving the plugin environment
  - added more plugin hooks for html injection & processing ([7f0fcbc](https://github.com/redimp/otterwiki/pull/336/commits/7f0fcbc7feb2260f4800df382309804d1f5120ff) by @deseven).

### Bug Fixes

- better preview cursor placement, see #330 ([0797796](https://github.com/redimp/otterwiki/commit/079779671934e53c294875c2f4ac45d257f3f457)).
- scrollbar styling for `width<=768px`, see #332 ([562edac](https://github.com/redimp/otterwiki/commit/562edac8d25d7baadea5c001f155765588a73ea7)).
- `sanitize_pagename(.., handle_md=True)` regexp fixed, see #344 ([bed5cc5](https://github.com/redimp/otterwiki/commit/bed5cc551920cf8eef14dc82c10704eb5cc80863)).

## [v2.15.2](https://github.com/redimp/otterwiki/releases/tag/v2.15.2) - 2026-01-07

<small>[Compare with v2.15.1](https://github.com/redimp/otterwiki/compare/v2.15.1...v2.15.2)</small>

### Bug Fixes

- edit/preview switching while resizing the window works ([508b8fa](https://github.com/redimp/otterwiki/commit/508b8fa6150e650b7769dc2055098fb3ffa40f31)).
- slim-image: Configure uWSGI with environment variables ([3e3f6f2](https://github.com/redimp/otterwiki/commit/3e3f6f274a7b5424f7df3745e9d4364561b920af)).

## [v2.15.1](https://github.com/redimp/otterwiki/releases/tag/v2.15.1) - 2026-01-02

<small>[Compare with v2.15.0](https://github.com/redimp/otterwiki/compare/v2.15.0...v2.15.1)</small>

### Bug Fixes

- `load_custom_html` respects `USE_STATIC_PATH`, see #329 ([9da7cb4](https://github.com/redimp/otterwiki/pull/331/commits/9da7cb459c40a341ef86d9a82bac5b0120b0e21d))

## [v2.15.0](https://github.com/redimp/otterwiki/releases/tag/v2.15.0) - 2025-12-18

<small>[Compare with v2.14.4](https://github.com/redimp/otterwiki/compare/v2.14.4...v2.15.0)</small>

### Features

- Better Customization: custom head and body html from files ([e7b4aef](https://github.com/redimp/otterwiki/commit/e7b4aef0336befafba6975b0ba334ca953c6c53b) by deseven).
- The sidebar menu can now display icons and separators  ([128af8f](https://github.com/redimp/otterwiki/commit/128af8fcb2babd9e934cfc31c0cb58ca759c9b7c) by deseven).
- Improved head and meta data: canonical urls, meta description ([0754fe2](https://github.com/redimp/otterwiki/commit/0754fe2246d660834d166c87b66a0d4221fc80f7) by deseven).
- Improved Page loading: load mermaid and mathjax only when needed ([fa93a42](https://github.com/redimp/otterwiki/commit/fa93a421e3a0ae38cb91a88287a8491a892eae26) by deseven).

### Bug Fixes

- Renamed pages can now handle history and revisions, no more broken links after page rename ([1a8d890](https://github.com/redimp/otterwiki/commit/1a8d890f94e6226d5395e854f5afc3b7de988eb2) by deseven).

## [v2.14.4](https://github.com/redimp/otterwiki/releases/tag/v2.14.4) - 2025-12-06

<small>[Compare with v2.14.3](https://github.com/redimp/otterwiki/compare/v2.14.3...v2.14.4)</small>

### Bug Fixes

- custom jinja filter "urlquote" to handle quotes in page names ([954d02a](https://github.com/redimp/otterwiki/commit/954d02a010dd7a32cd08b22b3c7388ead39ac2e4) by Ralph Thesen).
- don't apply underscore replacement when renaming, allow only positive numbers for thumbnail size field ([9c6e3e8](https://github.com/redimp/otterwiki/commit/9c6e3e8ea4015cb5987eb173d3e7eeda381c68e4) by deseven).

## [v2.14.3](https://github.com/redimp/otterwiki/releases/tag/v2.14.3) - 2025-11-28

<small>[Compare with v2.14.2](https://github.com/redimp/otterwiki/compare/v2.14.2...v2.14.3)</small>

### Features

- added `sitemap.xml` [PR#314](https://github.com/redimp/otterwiki/pull/314) by [Ivan Novokhatski](https://github.com/deseven).
- add robots: `noindex, nofollow` to diff, source and commits, see #313 ([2ada269](https://github.com/redimp/otterwiki/commit/2ada269960cebac1489525a537a5219763715ecd)).
- added markdown abbreviation support, see #310 ([6b0df15](https://github.com/redimp/otterwiki/commit/6b0df155ce8cecef835fe8631f834ebbe88a5b88)), with documentation by [Wdavery](https://github.com/Wdavery), see [PR#312](https://github.com/redimp/otterwiki/pull/312).
- added support for using pagenames with _ instead of spaces, see [PR#316](https://github.com/redimp/otterwiki/pull/316) by  [Ivan Novokhatski](https://github.com/deseven).

### Bug Fixes

- single quotes in page names cause POSTs to fail, see #307 ([9e3d0de](https://github.com/redimp/otterwiki/commit/9e3d0dea04707452dd90d95bfe21f8238113a573)).

## [v2.14.2](https://github.com/redimp/otterwiki/releases/tag/v2.14.2) - 2025-11-09

<small>[Compare with v2.14.1](https://github.com/redimp/otterwiki/compare/v2.14.1...v2.14.2)</small>

### Features

- use the page header as html `<title>` ([947443d](https://github.com/redimp/otterwiki/commit/947443d279baed04c475f84994e017d5e256be41)).
- added button to editor to add a horizontal line to the document, see #299 ([b412d99](https://github.com/redimp/otterwiki/commit/b412d990765e2a8a5c619d6ada3376a4f41cbaa8)).

### Bug Fixes

- Make better use of the docker healthcheck, see #242 ([8bfb7a1](https://github.com/redimp/otterwiki/commit/8bfb7a17a39e1c148102aacf31d5c6ece8d65fac)).
- Fixed documentation about attachment handling, see #296.

## [v2.14.1](https://github.com/redimp/otterwiki/releases/tag/v2.14.1) - 2025-09-18

<small>[Compare with v2.14.0](https://github.com/redimp/otterwiki/compare/v2.14.0...v2.14.1)</small>

### Features

- auth headers can now be customized when using `AUTH_METHOD='PROXY_HEADER'`, see [PR#287](https://github.com/redimp/otterwiki/pull/287) by Kamil Essekkat @ekamil ([fb20d65](https://github.com/redimp/otterwiki/commit/fb20d65d14e37c7a894f9447c5d0c80d1c3ba8aa)).

### Bug Fixes

- `plugin_authorsignature` fixed: use git log for finding the page creation metadata, see #288 ([7bca4aa](https://github.com/redimp/otterwiki/commit/7bca4aa678bed4e5015ca7440c3f7604c8d41d35)).
- Changelog: log parsing for merge commits fixed ([28ea1f0](https://github.com/redimp/otterwiki/commit/28ea1f0f08fc6bad5f4b2448f5429aa26118beef)).

## [v2.14.0](https://github.com/redimp/otterwiki/releases/tag/v2.14.0) - 2025-08-31

<small>[Compare with v2.13.0](https://github.com/redimp/otterwiki/compare/v2.13.0...v2.14.0)</small>

### Features

- Adding wikilinks so that the editor sidebar now handles selected text,
  ([92489c7](https://github.com/redimp/otterwiki/pull/280/commits/92489c7f01cb7291ac5e0eaef15da2b291dcf731)), by @Harriotskelli, see [PR#280](https://github.com/redimp/otterwiki/pull/280)
- housekeeping: Drafts and empty pages, see #271 ([c8364d6](https://github.com/redimp/otterwiki/commit/c8364d637a370c5b1ddbe9cb195db6196cad0681)).
- image attachments can now be resized using `?size=` `?width=` and `?height=`, see #278 ([4fc77b5](https://github.com/redimp/otterwiki/commit/4fc77b592a2f117369df40c9f412c70b3ab60544)).
- added Docker HEALTHCHECKs ([dfe314d](https://github.com/redimp/otterwiki/commit/dfe314d2c8dc14cd2e1dd042d7cc7790f05f5998)).

### Plugins

- OtterWikiPluginSpec got the setup() hook ([18cd6af](https://github.com/redimp/otterwiki/commit/18cd6afbb50ffaef12109806f55eb358470944e6)).
- [docs/plugin_examples/plugin_authorsignature](https://github.com/redimp/otterwiki/tree/main/docs/plugin_examples/plugin_authorsignature)
  was improved by Benjamin Esquivel @tarxf, see [PR#282](https://github.com/redimp/otterwiki/pull/282).

### Code Refactoring

- PageIndex uses PageIndexEntry dataclass ([b57a5b6](https://github.com/redimp/otterwiki/commit/b57a5b63b1591a47b82c66ed60b67f6e7948295e)).
- PageIndex moved into pageindex.py ([94421e1](https://github.com/redimp/otterwiki/commit/94421e190c12d5c7e35e12bfa5c909b7860e59c0)).
- PageIndex.render() extracted meta_description() ([d4f858a](https://github.com/redimp/otterwiki/commit/d4f858a24255ea2eebe7de56cf03b99b299cbf5a)).

## [v2.13.0](https://github.com/redimp/otterwiki/releases/tag/v2.13.0) - 2025-08-02

<small>[Compare with v2.12.0](https://github.com/redimp/otterwiki/compare/v2.12.0...v2.13.0)</small>

### Features

- added editor shortcuts: bold, italic, link, insert/format table, mostly done
  by Dan Falcone @dafalcon, see [PR#251](https://github.com/redimp/otterwiki/pull/251)
- enabled spellchecking (via the browser) in the editor ([0a7e44a](https://github.com/redimp/otterwiki/commit/0a7e44a668e4c9fbda25f985c0c7b853ec85f1e7)).
- url pasting: When pasting an url on a selected word, the url is pasted
  as markdown link `[word](https://pasted.url)`. See #259.
- url button (and shortcut): If a text has been selected when the button
  is pressed, a markdown link is inserted. The selected text becomes the
  description and the cursor is placed so that the url can be entered.
  ([379799](https://github.com/redimp/otterwiki/commit/add643344a7cbf6401c6ef0d1ef4d745e2379799)).
  This was discussed in #251.

### Bug Fixes

- typo in PGID check ([a5bbeba](https://github.com/redimp/otterwiki/commit/a5bbeba1b666c804de81094c5c3181877553f160)).

## [v2.12.0](https://github.com/redimp/otterwiki/releases/tag/v2.12.0) - 2025-07-20

<small>[Compare with v2.11.1](https://github.com/redimp/otterwiki/compare/v2.11.1...v2.12.0)</small>

### Features

- handle `.md` suffix in URLs, pointing to Pages, see #267 ([a924afe](https://github.com/redimp/otterwiki/commit/a924afeafd6afbd7ff9a76cc16b7e7d4e333a20d)).
- improved the `<head> <meta og:...>` tags: site name and descriptions based upon the pages content ([d10eea8](https://github.com/redimp/otterwiki/commit/d10eea8289614fa731a521d54fa8ff57159dc00b)).
- added `SITE_LANG` to configure the lang attribute of the html element ([3d897a4](https://github.com/redimp/otterwiki/commit/3d897a42102f9efe183757d538e4010a423ff690)).

### Bug Fixes

- handle existing `PUID` and `PGIDs` so that containers can restart, see #257 ([ec9a3c6](https://github.com/redimp/otterwiki/commit/ec9a3c6ca9c123f34dce3b5abb5a2035ccba52ff)).
- set the `download_name` when an attachment is requested by revision, see #260 ([e20de72](https://github.com/redimp/otterwiki/commit/e20de72028a38784d75768c4e6f32b2093f19982)).
- default mimetype set to octet-stream, see #260 ([4eca70f](https://github.com/redimp/otterwiki/commit/4eca70ff3a6c2f12bd62121311233a816949487d)).
- increased proxy read/send timeout for nginx, see #254 ([5d35f4a](https://github.com/redimp/otterwiki/commit/5d35f4a9d221a0c6a40dd4fc38993210c5428ce8)).

## [v2.11.1](https://github.com/redimp/otterwiki/releases/tag/v2.11.1) - 2025-06-26

<small>[Compare with v2.11.0](https://github.com/redimp/otterwiki/compare/v2.11.0...v2.11.1)</small>

### Bug Fixes

- markdown files are no longer listed as attachments, see #254. ([514417a](https://github.com/redimp/otterwiki/commit/514417a09be37efc0eeace25a534398dbc61d761)).
- Dockerfile use ENV not ARG for PUID and PGID ([438b4ac](https://github.com/redimp/otterwiki/commit/438b4accd62c75ef9ddaf45295bcbf69b335acf4)).
- workaround for unraid templates with PGID=100, see #257 ([d27f993](https://github.com/redimp/otterwiki/commit/d27f993daf57134ac3e94b2deed8af1a8d51b91e)).

## [v2.11.0](https://github.com/redimp/otterwiki/releases/tag/v2.11.0) - 2025-06-22

<small>[Compare with v2.10.6](https://github.com/redimp/otterwiki/compare/v2.10.6...v2.11.0)</small>

### Features

- added `SIDEBAR_MENUTREE_FOCUS` setting that allows to always display all pages in the sidebar, see #169 ([495cca1](https://github.com/redimp/otterwiki/commit/495cca13432f2a9cc334be6fd0055e598857fbcd)).
- added rss/atom feeds of the changelog, see #255 ([8f53031](https://github.com/redimp/otterwiki/commit/8f5303168662c08fdc5c593958bfb75d147f2ba8)).
- enable fragments in wikilinks, e.g. `[[wikilinks#fragment]]`, see #246 ([f60f6e9](https://github.com/redimp/otterwiki/commit/f60f6e900c5af981a144a43375eef301ea9a8850)).
- the docker -slim image can handle --user to change the uid/gid, see #252 ([f32fd07](https://github.com/redimp/otterwiki/commit/f32fd07388eaf7cd81b3f1654eca38b6c22f1ba8)).
- docker image: www-data uid/gid is set to PUID/PGID, see #252 ([a46520a](https://github.com/redimp/otterwiki/commit/a46520a79e143445b17f9b25fba3eae40bad24dc)).

### Bug Fixes

- Unicode characters breaking page history, see #253 ([3640ccf](https://github.com/redimp/otterwiki/commit/3640ccfa23471b6428224c865efb69ab56fb664f)).

### Code Refactoring

- followed pyright suggestions, cleaned up ([e24f648](https://github.com/redimp/otterwiki/commit/e24f648045e5a0052be652dc2bbbfdf03be8c881)).

## [v2.10.6](https://github.com/redimp/otterwiki/releases/tag/v2.10.6) - 2025-04-28

<small>[Compare with v2.10.5](https://github.com/redimp/otterwiki/compare/v2.10.5...v2.10.6)</small>

### Deployment Features

- added curl to the Docker images for health checks, see #242 ([f311403](https://github.com/redimp/otterwiki/commit/f3114034cab94db1aa09e937d981dce607fcdbe8)).

### Bug Fixes

- titleSs() handles now ß at the end of the page correct, see #243 ([d71e8f1](https://github.com/redimp/otterwiki/commit/d71e8f125d8491d99ab6d1243098163fd2651e06)).
- commits and diffs of filenames with quotes can be rendered, see #244 ([fedfd48](https://github.com/redimp/otterwiki/commit/fedfd485b1a32f486d4cf00fa60017ae178ebe78)).

## [v2.10.5](https://github.com/redimp/otterwiki/releases/tag/v2.10.5) - 2025-04-16

<small>[Compare with v2.10.4](https://github.com/redimp/otterwiki/compare/v2.10.4...v2.10.5)</small>

### Chores

Usually chores are not part of the changelog, here an exception is made:

- with [PR233](https://github.com/redimp/otterwiki/pull/233) a pile pf type
  hints have been introduced into An Otter Wiki which increases the code quality
  and should help with further development.

### Features

- yaml frontmatter renderer plugin added see [PR#207](https://github.com/redimp/otterwiki/pull/207) by @ReessKennedy.
- check if registered name is looks sane, to prevent spam. See #235 ([778fc4f](https://github.com/redimp/otterwiki/commit/778fc4f2fd703509548a2097a14059d147779c9d)).

### Bug Fixes

- Fixed line spacing in the editor. Set `pre margin-bottom` only when viewing ([8a3a6ed](https://github.com/redimp/otterwiki/commit/8a3a6ed0590ffd08f481c7f3ee3ae0ea83844985)).
- `/<Pagename>/blame` links to the "view" endpoint which uses `?revision=`, see #230 ([40ee3bf](https://github.com/redimp/otterwiki/commit/40ee3bfae9f0c2543a4ec6c7d8761d281a8a6159)).
- correct date headers for attachments, see #231 and #232 ([5dbccf](https://github.com/redimp/otterwiki/pull/232/commits/5dbccfdf8e35b5037e974deda0b805168fc3face)).
- docker: bumped up the uwsgi buffer size, see #184 ([ae4d3aa](https://github.com/redimp/otterwiki/commit/ae4d3aad688a1cb04ff8d5c89983aad3d629bbb5)).
- Disable hotkeys <kbd>[</kbd> and <kbd>/</kbd> when modifiers are enabled by @dafalcon, see #236 ([1359032](https://github.com/redimp/otterwiki/commit/13590322e312a47094589f1bebecdba8e0c4d174)).

### Dependencies

- updated mermaid to 11.6.0 ([f3b38be](https://github.com/redimp/otterwiki/commit/f3b38be2c1775a8f8c3bd1672acbeb62a6be8f65)).

## [v2.10.4](https://github.com/redimp/otterwiki/releases/tag/v2.10.4) - 2025-03-28

<small>[Compare with v2.10.3](https://github.com/redimp/otterwiki/compare/v2.10.3...v2.10.4)</small>

### Bug Fixes

- Anther c hotkey related fix: disable hotkey on mobile browsers [PR#227](https://github.com/redimp/otterwiki/pull/227)

## [v2.10.3](https://github.com/redimp/otterwiki/releases/tag/v2.10.3) - 2025-03-26

<small>[Compare with v2.10.2](https://github.com/redimp/otterwiki/compare/v2.10.2...v2.10.3)</small>

### Bug Fixes

- the hotkey c (for create page) must not prevent Ctrl-C or CMD-C ([60d13fb](https://github.com/redimp/otterwiki/commit/60d13fb1dce4460628f491fcce5624e74a813a8c)).

## [v2.10.2](https://github.com/redimp/otterwiki/releases/tag/v2.10.2) - 2025-03-25

<small>[Compare with v2.10.1](https://github.com/redimp/otterwiki/compare/v2.10.1...v2.10.2)</small>

### Features

- keyboard shortcuts for edit, create, toggle sidebar, save and toggle preview
  by Dan Falcone @dafalcon, see [PR#224](https://github.com/redimp/otterwiki/pull/224)
- editor buttons reorganized, by Thierry Trafelet @ttrafelet([d8cc33a](https://github.com/redimp/otterwiki/commit/d8cc33a3d6e3ba3dc4f9c6d82a36bbfd6c8cd387))

## [v2.10.1](https://github.com/redimp/otterwiki/releases/tag/v2.10.1) - 2025-03-13

<small>[Compare with v2.10.0](https://github.com/redimp/otterwiki/compare/v2.10.0...v2.10.1)</small>

### Bug Fixes

- `<TAB>` now inserts softtabs (4 spaces) and indents when lines are selected, see #196. ([3d6d4d5](https://github.com/redimp/otterwiki/commit/3d6d4d54eece42a43a4540f40f3e415ab78deb69)).
- Handle empty fancy- or folded blocks correct. ([29a6b2d](https://github.com/redimp/otterwiki/commit/29a6b2df1f33968a5695c50d8359cd78d7636425)).

### Documentation

- Improved the Documentation of nested lists, see #196. ([cd47a41](https://github.com/redimp/otterwiki/commit/cd47a4113f2722984281c92c4bf93363c686b940))

## [v2.10.0](https://github.com/redimp/otterwiki/releases/tag/v2.10.0) - 2025-03-09

<small>[Compare with v2.9.4](https://github.com/redimp/otterwiki/compare/v2.9.4...v2.10.0)</small>

### Features

- Extend menu buttons with (some) missing functionality (alerts, panels, quote,
  spoiler, expand etc.), by Thierry Trafelet @ttrafelet see [#202](https://github.com/redimp/otterwiki/pull/202)

### Bug Fixes

- fix: rendering of lists (etc) in fancy-, alert-, spoiler- and folded blocks,
  see #214 ([11cdf82](https://github.com/redimp/otterwiki/commit/11cdf821c0a7dde9140d4e7b8102e0c96f2236ba)).
- tweaking the alert blocks, so that light and dark mode match, see #213 ([76ad321](https://github.com/redimp/otterwiki/commit/76ad321fc7d63c832e6067e744dcdc7fc5481e8b)).
- make sure no extra newlines are added to pre formatted blocks, see #212 ([518d9f0](https://github.com/redimp/otterwiki/commit/518d9f0be889cde90c0a88f6a7307fde3c4b7ae9)).
- remove the "copy-to-clipboard" block from syntax documentation, see #212 ([2316bc9](https://github.com/redimp/otterwiki/commit/2316bc9f560104beeb1392c82b973b2d72718598)).
- correct spacing in div.page-wrapper layout.html, see #212 ([0e8011b](https://github.com/redimp/otterwiki/commit/0e8011bb63227b8a75f29a3e80fc6e31f1304953)).
- Named footnotes not linking correctly, see #211 ([bdabb71](https://github.com/redimp/otterwiki/commit/bdabb712118cf5b49065c3a4bf819a9a361382b5)).
- use full path for pages when displaying single commits, see #209 ([5ade21c](https://github.com/redimp/otterwiki/commit/5ade21c26bc3e4b37b0d7258880e315390fda416)).
- handle `FileNotFoundError` on updating the ftoc cache ([6bfe892](https://github.com/redimp/otterwiki/commit/6bfe8923a7f17c94606dacefc66bbb818a49ed9a)).
- typo in the `MAX_FORM_MEMORY_SIZE variable`  ([0d5eab5](https://github.com/redimp/otterwiki/commit/0d5eab5ec2305a574c198bdb1b80220e66db6f11)).

### Docs

- added documentation about how to indent items in nested lists, see #196 ([131644d](https://github.com/redimp/otterwiki/commit/131644db87ecb16ca3a07ed37da14486e63e3f60))

## [v2.9.4](https://github.com/redimp/otterwiki/releases/tag/v2.9.4) - 2025-02-27

<small>[Compare with v2.9.3](https://github.com/redimp/otterwiki/compare/v2.9.3...v2.9.4)</small>

### Bug Fixes

- use full path for pages when displaying single commits, see #209 ([0bdd563](https://github.com/redimp/otterwiki/commit/0bdd5634491db2ef3fc17031c33b719c46e003d1)).
- handle FileNotFoundError on updating the ftoc cache ([2e6c502](https://github.com/redimp/otterwiki/commit/2e6c50287cc8f2105d332f08863caac3d3f413aa)).
- don't strip whitespace from code blocks #206 ([680f74a](https://github.com/redimp/otterwiki/commit/680f74a8ad30f02653f3dd473d3bc7c400e853aa)).

## [v2.9.3](https://github.com/redimp/otterwiki/releases/tag/v2.9.3) - 2025-02-12

<small>[Compare with v2.9.2](https://github.com/redimp/otterwiki/compare/v2.9.2...v2.9.3)</small>

### Bug Fixes

- Users with empty (or None) password hashes can try to login and recover their passwords, see #204 and #205 ([bd594fa](https://github.com/redimp/otterwiki/commit/bd594faa12c1ff2663697b58a4e8fe051dc4af2e)).
- Page blame for a page where the file has trailing new lines, see #200 ([ffefcad](https://github.com/redimp/otterwiki/commit/ffefcadadb199e979d5d4f06355dbc3526821eb6)).

## [v2.9.2](https://github.com/redimp/otterwiki/releases/tag/v2.9.2) - 2025-01-31

<small>[Compare with v2.9.1](https://github.com/redimp/otterwiki/compare/v2.9.1...v2.9.2)</small>

### Bug Fixes

- With `RETAIN_PAGE_NAME_CASE` enabled only the capitalization of the filename determines the captialization of the Page name, see #193 ([83dd439](https://github.com/redimp/otterwiki/commit/83dd4395d12802a773ffbe0f1d08e0fa1527b669)).
- cursormagicword back to just characters, see #167 ([f930d44](https://github.com/redimp/otterwiki/commit/f930d44cf4759f93820cdc79299a3b04cb3d058b)).
- saving application preferences does not change content and editing preferences anymore, see #192 ([5b76af3](https://github.com/redimp/otterwiki/commit/5b76af35d12dd7b4cc3b4e110ab765f4c3bc2cae)).

## [v2.9.1](https://github.com/redimp/otterwiki/releases/tag/v2.9.1) - 2025-01-26

<small>[Compare with v2.9.0](https://github.com/redimp/otterwiki/compare/v2.9.0...v2.9.1)</small>

### Bug Fixes

- added setting `MAX_FORM_MEMORY_SIZE`, see #179 ([95d661e](https://github.com/redimp/otterwiki/commit/95d661e5b34d0f104b27b3e08572c7e50ec58c7b)).
- in `pygments_render` replace [] with numeric codes, see #190 ([666cfd0](https://github.com/redimp/otterwiki/commit/666cfd004175023afd493c5c86a3a37d30786d6a)).

## [v2.9.0](https://github.com/redimp/otterwiki/releases/tag/v2.9.0) - 2025-01-23

<small>[Compare with v2.8.0](https://github.com/redimp/otterwiki/compare/v2.8.0...v2.9.0)</small>

### Features

- added optional caseless sorting of the sidebar ([47aefc0](https://github.com/redimp/otterwiki/commit/47aefc012d5cac58f63ac35c7726902bb1596ee6) and [#187](https://github.com/redimp/otterwiki/pull/187) by [rhartmann](https://github.com/rhartmann).
- added some responsiveness to the sidebar, see #185 ([a69f514](https://github.com/redimp/otterwiki/commit/a69f514d51ae84981f7537bc1111250c55c733e2)).
- PageIndex uses `get_ftoc` for cached ftocs to reduce load time, see #183 ([ea24cd0](https://github.com/redimp/otterwiki/commit/ea24cd07139bdddbf019a3e3aa9a457167143b4c)).
- added option to add line numbers to code blocks, see #176 ([76d13c2](https://github.com/redimp/otterwiki/commit/76d13c2a81994b18977a688f46d884d7c2e30a00)).
- print otterwiki, nginx and supervisord versions, see #188 ([0d49d1b](https://github.com/redimp/otterwiki/commit/0d49d1b41d19c80236c1e405d5c3b8cc8c487e0c)).

### Bug Fixes

- preview of a paragaph with `_italic_` markup, see #167 ([c364efb](https://github.com/redimp/otterwiki/commit/c364efb60518833a1236492c8b6634a94d2dec5e)).
- word-break n the sidebar optimized. Do not break the `::before` element, see #169 ([ecfe061](https://github.com/redimp/otterwiki/commit/ecfe061e46131fe7f0ae924621cdb40276188aac)).

### Code Refactoring

- anonoymous users drafts are now stored in the database ([091a9e7](https://github.com/redimp/otterwiki/commit/091a9e7c933ffa26f1b59e7e0e2ee3582b6c7bd9)).
- An `anonymous_user` has now a uid stored in the session ([1ebeb8d](https://github.com/redimp/otterwiki/commit/1ebeb8d3eae39c05b36f5929c10482480ce2bef5)).

## [v2.8.0](https://github.com/redimp/otterwiki/releases/tag/v2.8.0) - 2024-11-17

<small>[Compare with v2.7.0](https://github.com/redimp/otterwiki/compare/v2.7.0...v2.8.0)</small>

### Features

- added a convenient way to add attachments and wikilinks, this implements #128. ([fa34e02](https://github.com/redimp/otterwiki/commit/fa34e028a9a4c1f16536f3ca6bf46ab97c81d3d7))
- attachments can not be linked relative to the page, e.g. `![](./example.png)`,
  this implements #163. ([3170c64](https://github.com/redimp/otterwiki/commit/3170c64cd66c931380a82029ed6f0986521cf636))
- the editor makes use of this feature and adds pasted images using relative links. ([1945f2e](https://github.com/redimp/otterwiki/commit/1945f2e5ed537a9eb20e3e593bbf822b0e9b27c0))
- allow renaming of folders and to remove a page without removing the
  attachments and sub-pages, this implements #149 and $150. ([e7d92be](https://github.com/redimp/otterwiki/commit/e7d92bee553dc31f7fcd6a60f5523d90b4d040c5))
- new config option: `WIKILINK_STYLE` allows rendering Wikilinks in a compability mode.
  This implements #155. ([067668f](https://github.com/redimp/otterwiki/commit/067668fac9f9b255b0f2057926a477eabeeabc2a))

### Dependencies

- updated mermaid to 11.4.0 this fixes #164. ([d6c10d5](https://github.com/redimp/otterwiki/commit/d6c10d502278cc6f395b6359ca4a1dd8ea8570b4))
- updated python dependencies ([2207643](https://github.com/redimp/otterwiki/commit/2207643ae3090d73eed471544e08bd93848da408))
  - Werkzeug 3.1.3
  - Flask 3.1.0
  - Flask-Mail 0.10.0
  - cython 3.0.11

### Bug Fixes

- enable renaming of folders without markdown file ([bfd6615](https://github.com/redimp/otterwiki/commit/bfd6615880d3d1cc208fa939a7cf746ea0f59945)).

### Code Refactoring

- moved helper methods into `helpers.py` ([a921cb8](https://github.com/redimp/otterwiki/commit/a921cb895c0429b14212f4be7b9103070f0fc960)).
- User Model moved into `otterwiki.models` ([e9d6cbe](https://github.com/redimp/otterwiki/commit/e9d6cbe4e434e38a1d7021565ae3e365d5215558)).

## [v2.7.0](https://github.com/redimp/otterwiki/releases/tag/v2.7.0) - 2024-10-24

<small>[Compare with v2.6.2](https://github.com/redimp/otterwiki/compare/v2.6.2...v2.7.0)</small>

### Features

- added "Add User" functionality to user management, see #151. ([ca5360f](https://github.com/redimp/otterwiki/commit/ca5360fe45dbcae11b0deb1caef658f76a114cea)).
- added copy-to-clipboard button to code blocks, see #153. ([68f82f6](https://github.com/redimp/otterwiki/commit/68f82f682d3ad78235c1232b9c140b1146f0a84f)).
- option for disable commit added and respected in editor ([0da52ff](https://github.com/redimp/otterwiki/commit/0da52ffccd7ad45c11a497ab39f4b7c6f2625dd4)).

### Bug Fixes

- `has_permission` must use `self.has_permission` to work correct with git ([190a622](https://github.com/redimp/otterwiki/commit/190a622dcc2761a95a339a5add4f1239649b3509)), this fixes #154.

## [v2.6.2](https://github.com/redimp/otterwiki/releases/tag/v2.6.2) - 2024-10-10

<small>[Compare with v2.6.1](https://github.com/redimp/otterwiki/compare/v2.6.1...v2.6.2)</small>

### Bug Fixes

- wikilink re-implemented as inline parser not plugin, see #144 ([32299d0](https://github.com/redimp/otterwiki/commit/32299d0d59b7649da27e4093a1b9f4f829989f63)).
- better margins for tables and pre blocks ([f31e7ef](https://github.com/redimp/otterwiki/commit/f31e7ef856532e915f9bbf04fffb83d6b277a66b)).
- breadcrumbs in a /-/commit/ uses filepath not pagepath ([6726412](https://github.com/redimp/otterwiki/commit/67264121ab51b83b7e4164b49ba89cd380eae4c6)).
- diffs on files without a newline at the end are displayed correctly ([561ed88](https://github.com/redimp/otterwiki/commit/561ed88070fe520a0809863fb2c8dd380b80253d)).

### Code Refactoring

- `update_mermaid()` does exactly that. diagrams in documentation as svgs. ([12d3c00](https://github.com/redimp/otterwiki/commit/12d3c00fd71ef5019733d96bb9fadc3fa9042dfe)).

## [v2.6.1](https://github.com/redimp/otterwiki/releases/tag/v2.6.1) - 2024-09-29

<small>[Compare with v2.6.0](https://github.com/redimp/otterwiki/compare/v2.6.0...v2.6.1)</small>

### Design/Behaviour changes

- Disabled auto-scaling ([003975a](https://github.com/redimp/otterwiki/commit/003975a73f6bfabd55e24736f1be6e580ffd49d1)).

### Features

- In mermaid blocks replace `\n` with `<br/>` ([0d52932](https://github.com/redimp/otterwiki/commit/0d5293273472526742a5e61f4efb06972b3146a3)).

### Bug Fixes

- initialize mermaid after DOM being ready ([1b5187d](https://github.com/redimp/otterwiki/commit/1b5187dcc374283660d0f08d158d4d8c22b44a97)).
- typo, more visibility for fatal errors, no endless failure loop ([acf7b3b](https://github.com/redimp/otterwiki/commit/acf7b3b29e5c2d716e640933a9f327e46b9d40e1)).

## [v2.6.0](https://github.com/redimp/otterwiki/releases/tag/v2.6.0) - 2024-09-15

<small>[Compare with v2.5.2](https://github.com/redimp/otterwiki/compare/v2.5.2...v2.6.0)</small>

### Features

- Added Custom Sidebar Menu, see #125 ([be3c4a5](https://github.com/redimp/otterwiki/commit/be3c4a59ba0f5ae06d7ef1a02b3a7feb4b6f5207)).
- Sidebar shortcuts are configurable, see #125. ([d2a617e](https://github.com/redimp/otterwiki/commit/d2a617e2607d5657393d77fe10dab7e2ab279bc6)).
- Added support for Mermaid diagrams, see #138. ([ed0e06f](https://github.com/redimp/otterwiki/commit/ed0e06fe0b87034db4b1400138f87acbacef7779)).
- Alerts are now supported by the markdown renderer ([1a88ab8](https://github.com/redimp/otterwiki/commit/1a88ab89b2a235502bcb7d210dc80c1e1fb5f251)).
- Configure in the preferences whether robots are allowed to crawl the wiki, see #133. ([99862d](https://github.com/redimp/otterwiki/commit/99862da37c06225e321101b6a67748039e99b6b4)).
- Redesigned the admin interface. ([d2a617e](https://github.com/redimp/otterwiki/commit/d2a617e2607d5657393d77fe10dab7e2ab279bc6)).
- Page/history and Page/blame make better use of space. Improved blame display. ([20a33d2](https://github.com/redimp/otterwiki/commit/20a33d2dacbcdd69c91c67b89605d95820737881)).

### Bug Fixes

- removed obsolete `_db_migrate()` function from `SimpleAuth`. ([f89829d](https://github.com/redimp/otterwiki/commit/f89829d9af5dba339b437bc343cb02b36096dc6e)).
- edit/preview: remove misplaced cursormagicword from toc ([1a91c50](https://github.com/redimp/otterwiki/commit/1a91c5030ebaf715f9f4a3a8e742a241e039f31e)).
- inconsistent font size in special blocks, see #136 ([44a308b](https://github.com/redimp/otterwiki/commit/44a308bd6e5593cb268c26b284d9edc3523b9351)).
- QoL Changelog uses full column and displays the menutree. ([2e9927d](https://github.com/redimp/otterwiki/commit/2e9927d1a21baaee16f2a3a329bb6a7525142c61)).
- added meta robots: noindex, nofollow to changelog, forms and page revisions ([0f95755](https://github.com/redimp/otterwiki/commit/0f95755e488d15026c24819c5a609fc4c0397cc9)).

### Code Refactoring

- custom_menu list of dicts instead of list of lists ([3cb2021](https://github.com/redimp/otterwiki/commit/3cb20214db09dcc2cc3b46b53398166b466cc692)).

## [v2.5.2](https://github.com/redimp/otterwiki/releases/tag/v2.5.2) - 2024-08-15

<small>[Compare with v2.5.1](https://github.com/redimp/otterwiki/compare/v2.5.1...v2.5.2)</small>

### Features

- Quality of life improvements for Changelog, History and Diff views ([d73aefe](https://github.com/redimp/otterwiki/commit/d73aefe0f09aaf4a094c3711e19ffc8107796572) and [0f20d98](https://github.com/redimp/otterwiki/commit/0f20d98d99f798897742ca423eaa92dff18c8039)).

### Bug Fixes

- Removed the necessity that a page exists to get an attachment ([455497e](https://github.com/redimp/otterwiki/commit/455497e03cf8c805e9e27bbd3e4e77caefe57ca7)).
- Remove current page from list of prefixes when renaming ([af5bbd2](https://github.com/redimp/otterwiki/commit/af5bbd2943f03f55be35262e3e937069b04f00ef)).
- Hitting [ENTER] submits the form in create and rename. ([a6cde65](https://github.com/redimp/otterwiki/commit/a6cde65e808ab03eb2fda29530c6def1f89c75ce)).

### Code Refactoring

- menutree does not depend on pagepath being set ([0136a83](https://github.com/redimp/otterwiki/commit/0136a83bb9c1396f1249dc0876b2d4bf0f389656)).
- removed unused filename parameter from diff() ([008a562](https://github.com/redimp/otterwiki/commit/008a5625dbca8566b5f16408eba4aa97862a91a1)).

## [v2.5.1](https://github.com/redimp/otterwiki/releases/tag/v2.5.1) - 2024-08-06

<small>[Compare with v2.5.0](https://github.com/redimp/otterwiki/compare/v2.5.0...v2.5.1)</small>

### Features

- Feature: Added buttons to toggle pagename prefix to the rename page form.

### Bug Fixes

- Fix: Typo in the label of the hide the logo checkbox.

## [v2.5.0](https://github.com/redimp/otterwiki/tags/v2.5.0) - 2024-08-02

<small>[Compare with v2.4.4](https://github.com/redimp/otterwiki/compare/v2.4.4...v2.5.0)</small>

### Features

- Improved the Edit/Preview implementation, see [#67](https://github.com/redimp/otterwiki/issues/67).
- Warn user when navigating away from unsaved changes, see [#64](https://github.com/redimp/otterwiki/issues/64).
- Added auto save (as draft) feature to the editor, see [#66](https://github.com/redimp/otterwiki/issues/66).
- Added option to hide the logo of An Otter WIki from the Sidebar as discussed in [#127](https://github.com/redimp/otterwiki/discussions/127).
- Improve page view/toc: highlight current position in the toc.
- Display human friendly timedeltas like "17 minutes and 4 secs ago" in the `title=` of the history and changelog dates.

## [v2.4.4](https://github.com/redimp/otterwiki/tags/v2.4.4) - 2024-07-10

<small>[Compare with v2.4.3](https://github.com/redimp/otterwiki/compare/v2.4.3...v2.4.4)</small>

### Features

- Sidebar on small screen (mobile devices) will not expaned but overlay [#124](https://github.com/redimp/otterwiki/issues/124)
- Better CSS for media: print [#126](https://github.com/redimp/otterwiki/issues/126)
- Part of the release are slim images, built with only uWSGI, without nginx and supervisord based on alpine 3.20.1. Running as unprivileged user, listening on port 8080. docker image tags get -slim appended e.g. `redimp/otterwiki:2.4.4-slim` [#121](https://github.com/redimp/otterwiki/issues/121)

## [v2.4.3](https://github.com/redimp/otterwiki/tags/v2.4.3) - 2024-06-16

<small>[Compare with v2.4.2](https://github.com/redimp/otterwiki/compare/v2.4.2...v2.4.3)</small>

### Features

- Easier page structuring: In /-/create the most recent visited pages can be added to the pages path, as discussed in [#113](https://github.com/redimp/otterwiki/discussions/113).
- plugins can be loaded in the docker image via /plugins and /app-data/plugins.

### Bug Fixes

- Removed the revert icon/button for users without WRITE permission from history and changelog.
- Extended the plugin "documentation" in [docs/plugin_examples](https://github.com/redimp/otterwiki/tree/main/docs/plugin_examples), the lack of documentation was brought up in [#119](https://github.com/redimp/otterwiki/issues/119).

## [v2.4.2](https://github.com/redimp/otterwiki/tags/v2.4.2) - 2024-05-21

<small>[Compare with v2.4.1](https://github.com/redimp/otterwiki/compare/v2.4.1...v2.4.2)</small>

### Features

- Raise an error if no `SECRET_KEY` is set [#115](https://github.com/redimp/otterwiki/issues/115)

### Bug Fixes
- Fixed Page names capitalization in Sidebar [#117](https://github.com/redimp/otterwiki/issues/117)

### Dependencies

- Bump werkzeug from 3.0.1 to 3.0.3, jinja2 from 3.1.3 to 3.1.4 by [@dependabot](https://github.com/dependabot)

## [v2.4.1](https://github.com/redimp/otterwiki/tags/v2.4.1) - 2024-04-29

<small>[Compare with v2.4.0](https://github.com/redimp/otterwiki/compare/v2.4.0...v2.4.1)</small>

### Features

- Added a Helm chart for OtterWiki by [@baldy-cape](https://github.com/baldy-cape) in [#106](https://github.com/redimp/otterwiki/pull/106), see the charts [README](https://github.com/redimp/otterwiki/tree/main/helm) for instructions.

### Bug Fixes

- Fixed handling of bool values when configuring via environment variables
- Fixed log when renaming has failed

### Dependencies

- Bump pillow from 10.2.0 to 10.3.0 by [@dependabot](https://github.com/dependabot) in #104
- Bump pluggy from 1.4.0 to 1.5.0

## [v2.4.0](https://github.com/redimp/otterwiki/tags/v2.4.0) - 2024-03-23

<small>[Compare with v2.3.0](https://github.com/redimp/otterwiki/compare/v2.3.0...v2.4.0)</small>

### Features

- Proof of concept for reverse-proxy auth by @weaversam8 in [#95](https://github.com/redimp/otterwiki/pull/95) [#90](https://github.com/redimp/otterwiki/issues/90)
- Added CSS Tweaking/Custom Theming [#101](https://github.com/redimp/otterwiki/issues/101)
- editor: added highlighting in fenced code blocks for haskell, lua, jinja2 and ruby

### Bug Fixes

- editor: Fixed low contrast of comments in fenced code in dark-mode [#103](https://github.com/redimp/otterwiki/issues/103)

### Refactored

- Configuration via environment variables is on in otterwiki.server

## [v2.3.0](https://github.com/redimp/otterwiki/tags/v2.3.0) - 2024-03-13

<small>[Compare with v2.2.0](https://github.com/redimp/otterwiki/compare/v2.2.0...v2.3.0)</small>

### Features

- Proof of concept for plugins by [@weaversam8](https://github.com/weaversam8) in [#96](https://github.com/redimp/otterwiki/pull/96)
- Allow disabling of registration by [@Hellrespawn](https://github.com/Hellrespawn) in [#98](https://github.com/redimp/otterwiki/pull/98)
- The searchbar got a hotkey: / ( [#93](https://github.com/redimp/otterwiki/issues/93) )
- Editor has now built-in Find and Replace via hotkeys and toolbar ( [#63](https://github.com/redimp/otterwiki/issues/63) )

## [v2.2.0](https://github.com/redimp/otterwiki/tags/v2.2.0) - 2024-03-03

<small>[Compare with v2.1.0](https://github.com/redimp/otterwiki/compare/v2.1.0...v2.2.0)</small>

### Features

- added: support for case sensitive page names [#85](https://github.com/redimp/otterwiki/issues/85) by [@weaversam8](https://github.com/weaversam8)
- added: sync with git repositories via git http as discussed in [#87](https://github.com/redimp/otterwiki/discussions/87)

## [v2.1.0](https://github.com/redimp/otterwiki/tags/v2.1.0) - 2024-02-18

<small>[Compare with v2.0.5](https://github.com/redimp/otterwiki/compare/v2.0.5...v2.1.0)</small>

### Features

- added: Allow empty commit messages #81
- added: The Sidemenu can be configured to display the Page Index as tree, as requested in [#70](https://github.com/redimp/otterwiki/issues/70) and discussed in [#60](https://github.com/redimp/otterwiki/discussions/60) . @Ritzelprimpf is largely responsible for the design.
- added: Display the full path when renaming a page.
- added: Admins can now configure that users get a notification mail on approval, as requested in #7

### Misc

- Proofreading by @Ritzelprimpf

## [v2.0.5](https://github.com/redimp/otterwiki/tags/v2.0.5) - 2024-02-10

<small>[Compare with v2.0.4](https://github.com/redimp/otterwiki/compare/v2.0.4...v2.0.5)</small>

### Features

- redesigned the pageindex, adapts better to different screen widths (fixes [#80](https://github.com/redimp/otterwiki/issues/80)), ordered like a book now, vertical columns are filled first.

## [v2.0.4](https://github.com/redimp/otterwiki/tags/v2.0.4) - 2024-01-24

<small>[Compare with v2.0.3](https://github.com/redimp/otterwiki/compare/v2.0.3...v2.0.4)</small>

### Bug Fixes

- Fix broken urls in the links of headings on the pageindex. Fixes [#78](https://github.com/redimp/otterwiki/issues/78).

## [v2.0.3](https://github.com/redimp/otterwiki/tags/v2.0.3) - 2024-01-22

<small>[Compare with v2.0.2](https://github.com/redimp/otterwiki/compare/v2.0.2...v2.0.3)</small>

### Bug Fixes

- Renaming pages into subdirectories fixed
- Search results got better highlighting [#76](https://github.com/redimp/otterwiki/issues/76)

### Dependencies

- Bump jinja2 from 3.1.2 to 3.1.3 by [@dependabot](https://github.com/dependabot) in [#74](https://github.com/redimp/otterwiki/pull/74)
- Bump pillow from 10.0.1 to 10.2.0 by [@dependabot](https://github.com/dependabot) in [#77](https://github.com/redimp/otterwiki/pull/77)

## [v2.0.2](https://github.com/redimp/otterwiki/tags/v2.0.2) - 2024-01-10

<small>[Compare with v2.0.1](https://github.com/redimp/otterwiki/compare/v2.0.1...v2.0.2)</small>

### Dependencies

- Bump gitpython from 3.1.37 to 3.1.41 by @dependabot in [#73](https://github.com/redimp/otterwiki/pull/73)

## [v2.0.1](https://github.com/redimp/otterwiki/tags/v2.0.1) - 2023-12-30

<small>[Compare with v2.0.0](https://github.com/redimp/otterwiki/compare/v2.0.0...v2.0.1)</small>

### Features

- Page titles (upper and lowercase) are now derived from the first header. e.g. `Mathjax` vs [MathJax](https://otterwiki.com/Examples/MathJax)  This was brought up and discussed in [#61](https://github.com/redimp/otterwiki/issues/61)
- Toggling the sidebar stores the state and keeps it until toggled again (no more sidebar flashing on mobile and small screens)

### Bug Fixes

- Fixed http headers for attached files to improve attachment caching
- The `A-Z` page index has been tweaked to better display pages grouped in subdirectories

## [v2.0.0](https://github.com/redimp/otterwiki/tags/v2.0.0) - 2023-12-04

### Features

* Editor with markdown support
* Fine tuned the minimal design and the syntax highlighting
* Additions to the common markdown syntax like
  * footnotes
  * check lists
* Uncommon additions like
  * spoiler and folded blocks.

<!-- vim: set tw=0 nowrap: -->
