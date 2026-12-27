#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import pathlib
import re
import threading
from datetime import datetime
from typing import List, cast

import git
import git.exc

from otterwiki.util import split_path, ttl_lru_cache
from otterwiki.repomgmt import get_repo_manager
from otterwiki.plugins import plugin_manager

# default of notify_repository_changed_from_external()
LAST_COMMIT = object()


class StorageError(Exception):
    pass


class StorageErrorEncoding(StorageError):
    pass


class StorageNotFound(StorageError):
    pass


class StorageUnsafePath(StorageNotFound):
    """
    Raised when a path resolves (e.g. via a symlink pushed into the
    repository) to a location outside the repository or into .git. It
    subclasses StorageNotFound, so reads of such a path are handled like
    a missing file.
    """

    pass


try:
    FileNotFoundError
except NameError:
    FileNotFoundError = IOError


# a revision otterwiki itself produces: a hex commit SHA (prefix or full,
# sha1 = 40 / sha256 = 64), or the literal HEAD used as the blame default.
_REVISION_RE = re.compile(r"\A(?:HEAD|[0-9a-fA-F]{4,64})\Z")


def _actor(author):
    """
    Return a git.Actor for the (name, email) tuple `author`.

    GitPython refuses to commit an identity that contains "<", ">" or a
    line feed. The commit is the last step of a change, so the change would
    stay staged and end up in the next commit of another user. Drop these
    characters, like git does.
    """
    name, email = (re.sub(r"[<>\n]", "", v or "") for v in author)
    return git.Actor(name, email)


class GitStorage(object):
    def __init__(self, path, initialize=False, allow_external_symlinks=False):
        # make path absolute
        self.path = str(pathlib.Path(path).absolute())
        # allow symlinks in the working tree that point outside the
        # repository, see _abspath()
        self.allow_external_symlinks = allow_external_symlinks
        # the renamed pages, their former names and the HEAD they were read
        # at, see get_renamed_filename()
        self._renames = (None, {}, {})
        self._renames_lock = threading.Lock()
        if initialize:
            self.repo = git.Repo.init(self.path)
        self.repo = self._read_repo()

    def _read_repo(self):
        try:
            return git.Repo(self.path)
        except git.InvalidGitRepositoryError:
            raise StorageError(
                "No valid git repository in '{}'. Did you run 'git init'?".format(
                    self.path
                )
            )

    def _check_reload(self):
        if os.path.exists(os.path.join(self.path, ".git/RELOAD_GIT")):
            os.remove(os.path.join(self.path, ".git/RELOAD_GIT"))
            self.repo = self._read_repo()

    def _abspath(self, filename):
        """
        Join filename with the repository path and make sure the resolved
        path, after following any symlinks, stays inside the repository.

        Symlinks can be pushed into the working tree via the git http
        server (or a pull). Opening them blindly would allow reading and
        writing arbitrary files the wiki process has access to. A path
        resolving into .git is always rejected, since writing e.g.
        .git/config allows code execution. Paths outside the repository
        can be allowed via allow_external_symlinks. A nested .git, e.g. an
        attachment named .git, is rejected too, since git would treat its
        directory as a separate repository.
        """
        # lowercase, on a case-insensitive filesystem .GIT is .git
        if ".git" in filename.lower().replace("\\", "/").split("/"):
            raise StorageUnsafePath(
                "{} contains a .git path component.".format(filename)
            )
        abspath = os.path.join(self.path, filename)
        root = os.path.realpath(self.path)
        resolved = os.path.realpath(abspath)
        # lowercase, on a case-insensitive filesystem .GIT is .git
        gitdir = os.path.join(root, ".git").lower()
        if os.path.commonpath([gitdir, resolved.lower()]) == gitdir or (
            not self.allow_external_symlinks
            and os.path.commonpath([root, resolved]) != root
        ):
            raise StorageUnsafePath(
                "{} resolves to a path outside the repository.".format(
                    filename
                )
            )
        return abspath

    def canonical_filename(self, filename):
        """
        Return the repository-relative canonical path of an internal path.

        Symlinks are resolved using the same safety checks as _abspath().
        Paths outside the repository are left unchanged when external
        symlinks are explicitly allowed.
        """
        abspath = self._abspath(filename)
        root = os.path.realpath(self.path)
        resolved = os.path.realpath(abspath)

        if os.path.commonpath([root, resolved]) != root:
            return filename

        return os.path.relpath(resolved, root).replace(os.sep, "/")

    def _validate_revision(self, revision):
        """
        Accept only the revision forms otterwiki generates: a hex commit
        SHA (prefix or full) or the literal HEAD. This is an allowlist, so
        it rejects the leading '-' that enables git argument injection
        (CWE-88) *and* anything else that is not a plausible commit-ish,
        rather than trying to model git's full revision grammar.

        Raise StorageNotFound (not just StorageError) so callers treat an
        invalid revision exactly like a revision that does not exist: a
        uniform 404, with no oracle that distinguishes a blocked payload
        from an unknown commit.
        """
        if revision is None or not _REVISION_RE.match(str(revision)):
            raise StorageNotFound("Invalid revision: {!r}".format(revision))

    def head_hexsha(self):
        """
        Return the commit id of HEAD, or None if the repository has no
        commits yet.
        """
        try:
            return self.repo.git.rev_parse("--verify", "HEAD").strip()
        except git.exc.GitCommandError:
            return None

    def notify_repository_changed_from_external(self, since=LAST_COMMIT):
        """
        Notify plugins about repository changes from external sources
        (git web server, automatic pulls, etc.).

        since is the HEAD commit id before the change, as head_hexsha()
        returns it. All files that changed between it and HEAD are sent.
        None means that the repository had no commits, so all files are
        sent. Without since, only the files of the last commit are sent.
        """
        try:
            if since is LAST_COMMIT:
                last_commit = self.repo.head.commit
                changed_files = list(last_commit.stats.files.keys())
            elif since is None:
                changed_files = self.repo.git.ls_tree(
                    "-r", "--name-only", "-z", "HEAD"
                ).split("\0")
            else:
                changed_files = self.repo.git.diff(
                    "--name-only", "-z", "--no-renames", since, "HEAD"
                ).split("\0")
            changed_files = [f for f in changed_files if f]
            if changed_files:
                plugin_manager.hook.repository_changed(
                    changed_files=changed_files
                )
        except Exception as e:
            try:
                from otterwiki.server import app

                app.logger.error(
                    f"Failed to notify plugins of repository change: {e}"
                )
            except ImportError:
                pass

    def exists(self, filename):
        try:
            return os.path.exists(self._abspath(filename))
        except StorageUnsafePath:
            return False

    def islink(self, filename):
        try:
            return os.path.islink(self._abspath(filename))
        except StorageUnsafePath:
            return False

    def mtime(self, filename):
        return datetime.fromtimestamp(
            os.path.getmtime(self._abspath(filename))
        )

    def size(self, filename: str) -> int:
        """
        Get the filesize in bytes
        """
        return os.path.getsize(self._abspath(filename))

    def isdir(self, dirname):
        return os.path.isdir(os.path.join(self.path, dirname))

    def isemptydir(self, dirname):
        return len(os.listdir(os.path.join(self.path, dirname))) == 0

    def load(self, filename, mode="r", revision=None, size=-1):
        self._check_reload()
        if revision is not None:
            self._validate_revision(revision)
            try:
                content = self.repo.git.show(
                    "{}:{}".format(revision, filename)
                )
                if mode == "rb":
                    content = content.encode("utf8", "surrogateescape")
                else:
                    # git show uses surrogateescape for non-UTF-8 bytes,
                    # which produces surrogate characters that cannot be
                    # encoded back to UTF-8. Detect this early.
                    content.encode("utf8")
            except git.exc.GitCommandError:
                raise StorageNotFound
            except (UnicodeDecodeError, UnicodeEncodeError):
                raise StorageErrorEncoding(
                    "{} could not be decoded as text.".format(filename)
                )
            return content
        abspath = self._abspath(filename)
        try:
            with open(abspath, mode=mode) as f:
                content = f.read(size)
        except (IOError, FileNotFoundError):
            raise StorageNotFound("{} not found.".format(filename))
        except UnicodeDecodeError:
            raise StorageErrorEncoding(
                "{} could not be decoded as text.".format(filename)
            )
        return content

    @ttl_lru_cache(maxsize=128, ttl=60)
    def _get_metadata_of_commit(self, commit):
        metadata = {
            "revision-full": commit.hexsha,
            "revision": commit.hexsha[
                0:6
            ],  # FIXME: Too slow, self.repo.git.rev_parse(commit.hexsha, short=6),
            "datetime": commit.authored_datetime,
            "author_name": commit.author.name,
            "author_email": commit.author.email,
            #            'author' : '{} {}'.format(commit.author.name, commit.author.email),
            "message": commit.message,
            "files": commit.stats.files,  # This is slow
        }
        # this is a workaround
        if commit.author.email is None:
            metadata["author_name"] = (
                metadata["author_name"].replace("<>", "").strip()
            )
        return metadata

    def _get_commit(self, filename, revision):
        self._check_reload()
        commit = None
        if revision is None:
            try:
                commit = list(
                    self.repo.iter_commits(paths=filename, max_count=1)
                )[0]
            except (ValueError, IndexError, git.exc.GitCommandError):
                raise StorageNotFound
        else:
            try:
                all_commits = list(self.repo.iter_commits(paths=filename))
            except (git.exc.GitCommandError, ValueError):
                raise StorageNotFound
            for c in all_commits:
                if c.hexsha.startswith(revision):
                    # found
                    commit = c
                    break
        # not found :(
        if commit is None:
            raise StorageNotFound

        return commit

    def blame(self, filename, revision=None):
        if revision is None:
            revision = "HEAD"
        self._validate_revision(revision)
        try:
            commits = list(self.repo.blame(revision, filename) or [])
        except (ValueError, IndexError, git.exc.GitCommandError):
            raise StorageNotFound
        # initialize data and helper
        blamedata = []
        metadata_cache = {}
        n = 1
        # blame can return an iterable blame if incremental=True
        # casting to keep it obvious we aren't doing that
        # can be removed if gitpython adds an overload on incremental
        for commit, lines in cast(
            List[List[git.Commit | List[str | bytes] | None]], commits
        ):
            try:
                metadata = metadata_cache[commit]
            except KeyError:
                metadata = self._get_metadata_of_commit(commit)
                metadata_cache[commit] = metadata
            for line in cast(List[str | bytes], lines) or []:
                blamedata.append(
                    (
                        metadata["revision"],
                        metadata["author_name"],
                        metadata["datetime"],
                        n,
                        line,
                        metadata["message"],
                    )
                )
                # increase linenumber
                n += 1
        return blamedata

    def metadata(self, filename, revision=None):
        # sha = repo.head.object.hexsha
        # short_sha = repo.git.rev_parse(sha, short=6)
        commit = self._get_commit(filename, revision)

        return self._get_metadata_of_commit(commit)

    def _get_metadata_of_log(self, logentry: str):
        logentry_lines = logentry.split("\n")
        # Get revision
        revision = re.findall(r"commit ([a-z0-9]*)", logentry_lines[0])[0]
        # Check if a offset for entries is necessary
        offset = 0
        if logentry_lines[1].startswith("Merge:"):
            offset = 1
        # Find author data
        author_info = re.findall(
            r"Author: ([^\<]*) <([^\>]*)>", logentry_lines[offset + 1]
        )[0]
        author_name = author_info[0]
        author_email = author_info[1]
        # Get and convert Datetime
        datetime_str = re.findall("Date: (.*)", logentry_lines[offset + 2])[
            0
        ].strip()
        datetime_obj = datetime.strptime(
            datetime_str, "%a %b %d %H:%M:%S %Y %z"
        )
        # The message lines are indented, the optional list of files
        # follows after an empty line. Merge commits come without files.
        body = logentry_lines[offset + 3 :]
        files = []
        if len(body) > 1 and body[-2] == "" and not body[-1].startswith(" "):
            files = body[-1].split("\x00")
            body = body[:-2]
        # Get commit msg, skipping the empty line after the header
        message = "\n".join([x.strip() for x in body[1:]])

        # TODO: make an object?
        metadata = {
            "revision-full": revision,
            "revision": revision[0:6],
            "author_name": author_name,
            "author_email": author_email,
            "datetime": datetime_obj,
            "files": files,
            "message": message,
        }

        return metadata

    def log(self, filename=None, fail_on_git_error=False, max_count=None):
        if filename is None:
            try:
                if max_count:
                    rawlog = self.repo.git.log(
                        "--name-only", "-z", f"--max-count={max_count}"
                    )
                else:
                    rawlog = self.repo.git.log("--name-only", "-z")
            except git.exc.GitCommandError as e:
                if fail_on_git_error:
                    raise StorageNotFound(str(e))
                return []
        else:
            try:
                if max_count:
                    rawlog = self.repo.git.log(
                        "--name-only",
                        "-z",
                        "--follow",
                        f"--max-count={max_count}",
                        "--",
                        filename,
                    )
                else:
                    rawlog = self.repo.git.log(
                        "--name-only", "-z", "--follow", "--", filename
                    )
            except git.exc.GitCommandError as e:
                raise StorageNotFound(str(e))

        # clean up artifacts
        rawlog = [
            entry
            for entry in re.split(r'\x00\x00|\n\x00', rawlog.strip("\x00"))
            if len(entry) > 0
        ]
        # raise Exception of no log entry has been found
        if len(rawlog) < 1:
            raise StorageNotFound

        return [self._get_metadata_of_log(entry) for entry in rawlog]

    def log_slow(self, filename=None):
        if filename is None:
            try:
                commits = list(self.repo.iter_commits())
            except (IndexError, ValueError):
                return []
        else:
            try:
                commits = list(self.repo.iter_commits(paths=filename))
            except (IndexError, ValueError):
                raise StorageNotFound
            if len(commits) == 0:
                raise StorageNotFound
        # build and return logfile
        return [self._get_metadata_of_commit(commit) for commit in commits]

    def update(
        self,
        filename,
        content,
        mode="w",
    ):
        # check before creating any directory, a symlinked parent
        # directory would otherwise be followed by makedirs
        abspath = self._abspath(filename)
        dirname = os.path.dirname(filename)
        if dirname != "":
            os.makedirs(
                os.path.join(self.path, dirname), mode=0o775, exist_ok=True
            )
        # store file on filesystem
        with open(abspath, mode) as f:
            f.write(content)
        # check if file has changed
        diff = self.repo.index.diff(None, paths=filename)
        if len(diff) == 0 and filename not in self.repo.untracked_files:
            return False

        # add to git
        index = self.repo.index
        index.add([filename])

        return True

    def store(
        self,
        filename,
        content,
        message: str | None = "",
        author=("", ""),
        mode="w",
    ):
        # write the file and stage the change in git
        if not self.update(filename, content, mode):
            return False

        if message is None:
            message = ""

        # commit to git
        index = self.repo.index
        actor = _actor(author)
        index.commit(message, author=actor)

        plugin_manager.hook.repository_changed(changed_files=[filename])

        # auto-push after storing file
        repo_manager = get_repo_manager()
        if repo_manager:
            repo_manager.auto_push_if_enabled()

        return True

    def commit(self, filenames, message="", author=("", ""), no_add=False):
        index = self.repo.index
        # add and commit to git
        if no_add == False:
            try:
                index.add(filenames)
            except Exception:
                raise StorageError(
                    "index.add {} in commit failed.".format(filenames)
                )
        actor = _actor(author)
        index.commit(message, author=actor)

        changed_list = (
            filenames if isinstance(filenames, list) else [filenames]
        )
        plugin_manager.hook.repository_changed(changed_files=changed_list)

        # auto-push after commit
        repo_manager = get_repo_manager()
        if repo_manager:
            repo_manager.auto_push_if_enabled()

    def _known_paths(self, paths, revision):
        """Filter `paths` down to what git knows about, either in the index
        or in `revision`.

        `git restore` fails on a pathspec that matches neither, which happens
        when an operation is rolled back before anything was staged. Both
        commands below are used with `-z` so that paths are reported
        verbatim, without the quoting `core.quotePath` applies to non-ASCII
        page names.
        """
        paths = [p for p in paths if p]
        if not paths:
            return set()
        known = set()
        # paths currently in the index
        known.update(self.repo.git.ls_files("-z", "--", *paths).split("\0"))
        # paths present in the revision. A staged rename drops the old path
        # from the index, so the index alone is not enough.
        known.update(
            self.repo.git.ls_tree(
                "-r", "-z", "--name-only", revision, "--", *paths
            ).split("\0")
        )
        return {p for p in known if p}

    def restore(self, paths, revision="HEAD"):
        """Discard staged and working-tree changes below `paths`, restoring
        them to `revision` (HEAD by default). Used to roll back a partially
        applied, uncommitted operation so the repository is never left with
        dangling changes.

        Only the given paths are touched: uncommitted changes elsewhere in
        the repository - a concurrent pull, for instance - are left alone.
        """
        self._validate_revision(revision)
        known = self._known_paths(paths, revision)
        if not known:
            return
        try:
            self.repo.git.restore(
                "--source",
                revision,
                "--staged",
                "--worktree",
                "--",
                *sorted(known),
            )
        except git.exc.GitCommandError as e:
            raise StorageError(
                "Restoring {} to {} failed: {}.".format(
                    ", ".join(sorted(known)), revision, e
                )
            )

    def revert(self, revision, message="", author=("", "")):
        self._validate_revision(revision)
        actor = _actor(author)
        try:
            self.repo.git.revert(revision, "--no-commit")
        except git.exc.GitCommandError:
            try:
                self.repo.git.revert("--abort")
            except git.exc.GitCommandError:
                pass
            raise StorageError("Revert failed.")

        actor = _actor(author)
        commit = self.repo.index.commit(message, author=actor)

        changed_files = list(commit.stats.files.keys())
        plugin_manager.hook.repository_changed(changed_files=changed_files)

        # auto-push after revert
        repo_manager = get_repo_manager()
        if repo_manager:
            repo_manager.auto_push_if_enabled()

    def diff(self, rev_a, rev_b):
        # https://docs.python.org/2/library/difflib.html
        self._validate_revision(rev_a)
        self._validate_revision(rev_b)
        return self.repo.git.diff(rev_a, rev_b)

    def delete(self, filename, message=None, author=("", "")):
        if not type(filename) == list:
            filename = [filename]
        # make sure we only try to delete what exists
        filename_remove = [
            f for f in filename if self.exists(f) and not self.isdir(f)
        ]
        filename_remove += [
            d
            for d in filename
            if self.exists(d) and self.isdir(d) and not self.isemptydir(d)
        ]
        # remove empty directories via os
        empty_dirs = [
            d
            for d in filename
            if self.exists(d) and self.isdir(d) and self.isemptydir(d)
        ]
        for dirname in empty_dirs:
            os.rmdir(os.path.join(self.path, dirname))

        # or this will raise an exception
        self.repo.index.remove(filename_remove, working_tree=True, r=True)
        actor = _actor(author)
        if message is None:
            message = "Deleted {}.".format(filename_remove)
        self.repo.index.commit(message, author=actor)

        plugin_manager.hook.repository_changed(changed_files=filename_remove)

        # auto-push after delete
        repo_manager = get_repo_manager()
        if repo_manager:
            repo_manager.auto_push_if_enabled()

    def rename(
        self,
        old_filename,
        new_filename,
        message=None,
        author=None,
        no_commit=False,
        files_updated=None,
        preserve_symlink_target=False,
    ):
        # check before creating any directory or moving anything, a
        # symlinked parent directory would otherwise be followed by
        # makedirs and git mv. exists() hides unsafe paths.
        self._abspath(new_filename)
        if self.exists(new_filename):
            raise StorageError(
                f'The filename "{new_filename}" already exist. Please choose a new filename.'
            )
        # make sure the target directory exists
        dirname = os.path.dirname(new_filename)
        if dirname != "":
            os.makedirs(
                os.path.join(self.path, dirname), mode=0o775, exist_ok=True
            )

        # git mv preserves the link text, which breaks relative symlinks
        # moved to another directory. Recalculate only when requested.
        new_link_target = None
        if (
            preserve_symlink_target
            and os.path.dirname(old_filename) != dirname
        ):
            old_path = os.path.join(self.path, old_filename)
            if os.path.islink(old_path):
                old_link_target = os.readlink(old_path)
                if not os.path.isabs(old_link_target):
                    new_link_target = os.path.relpath(
                        os.path.join(
                            os.path.dirname(old_path), old_link_target
                        ),
                        os.path.join(self.path, dirname),
                    )
        try:
            self.repo.git.mv(old_filename, new_filename)
        except Exception as e:
            raise StorageError(
                "Renaming {} to {} failed: {}.".format(
                    old_filename, new_filename, e
                )
            )
        if new_link_target is not None:
            new_path = os.path.join(self.path, new_filename)
            os.unlink(new_path)
            os.symlink(new_link_target, new_path)
            # git mv staged the old link text; stage the corrected one too.
            self.repo.git.add("--", new_filename)
        if message is None:
            message = "{} renamed to {}.".format(old_filename, new_filename)
        if not no_commit:
            files_updated = (files_updated or []) + [new_filename]
            self.commit(files_updated, message, author, no_add=True)

    def list(self, p=None, depth=None, exclude=[]):
        excludes = [".git"] + exclude
        # full path to search
        if p is not None:
            if os.path.isabs(p):
                raise ValueError("p must not be an absolute path")
            # That would break os.path.join():
            # If a component is an absolute path, all previous components are
            # thrown away and joining continues from the absolute path component.
            try:
                # do not walk a directory symlink that resolves outside
                # the repository or into .git
                self._abspath(p)
            except StorageUnsafePath:
                return [], []
            fullpath = os.path.normpath(os.path.join(self.path, p))
        else:
            fullpath = self.path
        # regexp to strip the root path from any path
        striproot = re.compile(r"^{}\/?".format(re.escape(fullpath)))
        # initialize empty results
        result_files, result_directories = [], []
        # walk the path
        for root, dirs, files in os.walk(fullpath):
            root = striproot.sub("", root)
            # check the depth
            if depth is not None:
                d = len(split_path(root))
                if d > depth:
                    continue
            # filter directories
            dirs[:] = [d for d in dirs if d not in excludes]
            # collect files
            for file in files:
                # add the root and all subdirectories
                fn = os.path.join(root, file)
                result_files.append(fn)
            # collect directories
            for dir in dirs:
                dn = os.path.join(root, dir)
                result_directories.append(dn)

        return sorted(result_files), sorted(result_directories)

    def show_commit(self, revision):
        self._validate_revision(revision)
        try:
            commit = self.repo.commit(revision)
        except git.exc.BadName as e:
            raise StorageError(f"No commit found for ref {revision}")
        # fetch metadata
        metadata = self._get_metadata_of_commit(commit)
        # get diff via 'git show'
        diff = self.repo.git.show(revision, format="%b")
        return metadata, diff

    def count_objects(self):
        """
        Return the output of 'git count-objects -vH'.
        """
        try:
            return self.repo.git.count_objects("-vH")
        except git.exc.GitCommandError as e:
            raise StorageError(str(e))

    def gc(self):
        """
        Run 'git gc'. GitPython commits never trigger git's automatic
        housekeeping, so loose objects pile up.
        """
        try:
            return self.repo.git.gc()
        except git.exc.GitCommandError as e:
            raise StorageError(str(e))

    def get_parent_revision(self, filename, revision):
        """
        Walk the log for the given file to find the revision of the commit before the given one.
        """
        log = self.log(filename)
        for i, entry in enumerate(log):
            if entry['revision'] == revision:
                try:
                    return log[i + 1]['revision']
                except IndexError:
                    raise StorageNotFound
        raise StorageNotFound

    def get_filename_at_revision(self, current_filename, revision):
        """
        Get the filename that was used at a specific revision.
        """
        try:
            # get the full log with --follow to understand the rename chain
            full_log = self.repo.git.log(
                "--follow",
                "--name-only",
                "-z",
                "--format=format:%H",
                "--",
                current_filename,
            )

            if not full_log.strip():
                return current_filename

            entries = [
                entry
                for entry in full_log.strip('\x00').split('\x00\x00')
                if entry
            ]

            for entry in entries:
                # format: "commit_hash\nfilename"
                lines = entry.strip('\x00').split('\n')
                if len(lines) >= 2:
                    entry_revision = lines[0]
                    entry_filename = lines[1]

                    if entry_revision.startswith(
                        revision
                    ) or revision.startswith(entry_revision[:6]):
                        return entry_filename

            return current_filename

        except git.exc.GitCommandError as e:
            return current_filename

    def _is_first_parent_ancestor(self, old_revision, revision):
        """
        Return True if old_revision is on the first-parent chain of revision.
        """
        try:
            commits = self.repo.git.rev_list(
                "--first-parent",
                "--parents",
                "--reverse",
                "{}..{}".format(old_revision, revision),
            )
        except git.exc.GitCommandError:
            return False
        # the oldest of the new commits has to sit on old_revision
        return commits.split("\n")[0].split()[1:2] == [old_revision]

    def _read_renames(self, revision, since=None, renames=None, former=None):
        """
        Return (renames, former) of all pages that have been renamed in the
        history of revision. renames is a dict {former filename: latest
        filename}, former its inverse {latest filename: {former filenames}}.

        Git has to walk all commits to find a single filename, too. All
        renames are read at once, so that this is not necessary for every
        page that is not found. With since, continue the state passed in
        renames and former with the commits in since..revision.
        """
        log_revision = (
            revision if since is None else "{}..{}".format(since, revision)
        )
        rawlog = self.repo.git.log(
            "--reverse",
            "-m",
            "--first-parent",
            "--find-renames",
            # two empty files are not the same page
            "--no-rename-empty",
            "--diff-filter=ADR",
            "--name-status",
            "--format=",
            "-z",
            log_revision,
            "--",
            "*.md",
        )
        renames = dict(renames or {})
        # the inverse of renames: {latest filename: {former filenames}}
        former = {
            filename: set(filenames)
            for filename, filenames in (former or {}).items()
        }
        # either "A" or "D", filename or "R<similarity>", old filename, new
        # filename
        entries = iter([entry for entry in rawlog.split("\0") if entry])
        for status in entries:
            old = next(entries) if status.startswith("R") else None
            new = next(entries)
            if status == "D":
                # a page that is added later with that name is another page
                for filename in former.pop(new, set()):
                    renames.pop(filename, None)
                continue
            # new is (again) the name of a page and not a former name
            if new in renames:
                former[renames.pop(new)].discard(new)
            if old is None:
                continue
            # everything that has been renamed to old follows to new
            filenames = former.pop(old, set()) | {old}
            renames.update(dict.fromkeys(filenames, new))
            former.setdefault(new, set()).update(filenames)
        return renames, former

    def get_renamed_filename(self, filename):
        """
        Return the latest filename of a page that has been renamed, or None
        if the last thing that happened to filename was not a rename. There
        might be no file with the latest filename, e.g. if it was deleted.

        The renames are read from the git history, so they include changes
        that have been pushed or pulled. They are updated incrementally when
        the previous HEAD is on the first-parent chain of the new HEAD.
        """
        self._check_reload()
        head = self.head_hexsha()
        if head is None:
            return None
        revision, renames, former = self._renames
        if revision == head:
            return renames.get(filename)
        with self._renames_lock:
            # another request might have read the history while this one
            # waited for the lock, and HEAD might have moved on
            head = self.head_hexsha()
            if head is None:
                return None
            revision, renames, former = self._renames
            if revision == head:
                return renames.get(filename)
            try:
                if revision is not None and self._is_first_parent_ancestor(
                    revision, head
                ):
                    renames, former = self._read_renames(
                        head,
                        since=revision,
                        renames=renames,
                        former=former,
                    )
                else:
                    renames, former = self._read_renames(head)
            except git.exc.GitCommandError:
                return None
            self._renames = (head, renames, former)
        return renames.get(filename)


storage = None
