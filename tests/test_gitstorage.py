#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import pytest
import tempfile
from pprint import pprint

from otterwiki import gitstorage


@pytest.fixture
def storage(tmpdir):
    storage = gitstorage.GitStorage(path=str(tmpdir), initialize=True)
    yield storage


def test_store_and_load(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad\n"
    message = "Test commit"
    filename = "test.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    # check content
    assert storage.load(filename) == content
    # check metadata
    metadata = storage.metadata(filename)
    assert metadata["author_name"] == author[0]
    assert metadata["author_email"] == author[1]
    assert metadata["message"] == message
    # check if file is listed
    assert filename, _ in storage.list()
    # check if storing the same content changes nothing
    assert False == storage.store(filename, content=content, author=author)


def test_load_fail(storage):
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load("non-existent.md")
    with pytest.raises(gitstorage.StorageNotFound):
        storage.metadata("non-existent.md")
    with pytest.raises(gitstorage.StorageNotFound):
        storage.metadata("non-existent.md", revision="xxx")
    with pytest.raises(gitstorage.StorageNotFound):
        storage.log("non-existent.md")


def test_broken_author(storage):
    content = "This is test content.\n"
    message = "Test commit"
    filename = "test_broken_author.md"
    author = ("Example Author", "")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    metadata = storage.metadata(filename)
    assert metadata["author_name"] == author[0]


def test_broken_message(storage):
    content = "This is test content.\n"
    message = None
    filename = "test_broken_message.md"
    author = ("Example Author", "mail@example.org")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    metadata = storage.metadata(filename)
    assert metadata["message"] == ""


def test_log_empty(storage):
    assert [] == storage.log(fail_on_git_error=False)
    with pytest.raises(gitstorage.StorageNotFound):
        log = storage.log(fail_on_git_error=True)


def test_log(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad\n"
    message = "Test commit"
    filename = "test_log.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    # test log for filename
    log = storage.log(filename)
    msg = log[-1]
    assert msg["message"] == message
    # test global log
    log = storage.log()
    msg = log[-1]
    assert msg["message"] == message


def test_log_merge_commit(storage):
    author = ("Example Author", "mail@example.com")
    assert storage.store(
        "base.md", content="base", author=author, message="base"
    )
    main = storage.repo.active_branch.name
    storage.repo.git.checkout("-b", "feature")
    assert storage.store(
        "feature.md", content="feature", author=author, message="feature"
    )
    storage.repo.git.checkout(main)
    assert storage.store(
        "main.md", content="main", author=author, message="main"
    )
    # the merge commit needs an identity, don't rely on a global git config
    with storage.repo.git.custom_environment(
        GIT_AUTHOR_NAME=author[0],
        GIT_AUTHOR_EMAIL=author[1],
        GIT_COMMITTER_NAME=author[0],
        GIT_COMMITTER_EMAIL=author[1],
    ):
        storage.repo.git.merge(
            "feature", "--no-ff", "-m", "Merge branch 'feature'"
        )
    log = storage.log()
    assert len(log) == 4
    assert log[0]["message"] == "Merge branch 'feature'"
    assert log[0]["files"] == []
    assert log[1]["files"] in (["main.md"], ["feature.md"])


def test_revert(storage):
    author = ("Example Author", "mail@example.com")
    filename = "test_revert.md"
    content1 = "aaa"
    message1 = "added {}".format(content1)
    content2 = "bbb"
    message2 = "added {}".format(content2)
    assert True == storage.store(
        filename, content=content1, author=author, message=message1
    )
    # check content
    assert storage.load(filename) == content1
    # change content
    assert True == storage.store(
        filename, content=content2, author=author, message=message2
    )
    # check content
    assert storage.load(filename) == content2
    # get revision
    log = storage.log(filename)
    revision = log[0]["revision"]
    storage.revert(
        revision, message="reverted {}".format(revision), author=author
    )
    # check that the file is in the old state
    assert storage.load(filename) == content1


def test_revert_fail(storage):
    author = ("Example Author", "mail@example.com")
    filename = "test_revert_fail.md"
    content1 = "aaa"
    message1 = "added {}".format(content1)
    assert True == storage.store(
        filename, content=content1, author=author, message=message1
    )
    # file found?
    files, _ = storage.list()
    assert filename in files
    # get revision
    log = storage.log(filename)
    revision = log[0]["revision"]
    # revert
    storage.revert(
        revision, message="reverted {}".format(revision), author=author
    )
    files, _ = storage.list()
    assert filename not in files


def test_ascii_binary(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad"
    message = "Test commit"
    filename = "test_binary.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    content_rb = storage.load(filename, mode="rb")
    content_r = storage.load(filename, mode="r")
    # check types
    assert type(content_rb) is bytes
    assert type(content_r) is str
    # convert into str
    content_utf8 = content_rb.decode("utf-8")
    assert type(content_utf8) is str
    assert content_utf8 == content_r


def test_binary(storage):
    content = (
        b"GIF89a\x01\x00\x01\x00\x80\x01\x00\xff\xff"
        b"\xff\x00\x00\x00!\xf9\x04\x01\n\x00\x01\x00,"
        b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02L\x01\x00;"
    )
    message = "Test commit"
    filename = "test_binary.gif"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message, mode="wb"
    )
    content_rb = storage.load(filename, mode="rb")
    assert content == content_rb
    # get log
    log = storage.log()
    # get revisions
    revision = log[0]["revision"]
    content_rb2 = storage.load(filename, mode="rb", revision=revision)
    assert content_rb2 == content_rb


def test_revision(storage):
    content = ["aaa", "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad"]
    message = "Test commit"
    filename = "test_revision.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content[0], author=author, message=message
    )
    metadata = storage.metadata(filename)
    revision = metadata["revision-full"]
    assert storage.load(filename, revision=revision) == content[0]
    metadata2 = storage.metadata(filename, revision=revision)
    assert metadata == metadata2
    # check broken revision
    revision3 = "xxx{}".format(revision)
    with pytest.raises(gitstorage.StorageNotFound):
        storage.metadata(filename, revision=revision3)
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load(filename, revision=revision3)
    # add commit
    assert True == storage.store(
        filename, content=content[1], author=author, message=message
    )
    # fetch last commit
    assert storage.load(filename) == content[1]
    # fetch first commit
    assert storage.load(filename, revision=revision) == content[0]


def test_store_subdir(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad\n"
    message = "Test commit"
    subdir = "test_subdir"
    filename = os.path.join(subdir, "test_subdir.md")
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    # check if file exists
    assert True == storage.exists(filename)
    # check if file is not a directory
    assert False == storage.isdir(filename)
    # check if the subdir is a directory
    assert True == storage.isdir(subdir)
    # check via file list
    files, directories = storage.list()
    assert filename in files
    assert "test_subdir" in directories


def test_list(storage):
    msg, content = "Test commit", "Lore ipsum"
    author = ("Example Author", "mail@example.com")
    all_files = ["a", "b/c", "d/e/f"]
    for f in all_files:
        assert True == storage.store(
            f, content=content, author=author, message=msg
        )
    files, directories = storage.list()
    # check that all files are there
    assert files == all_files
    # check that all files are there
    assert files == all_files
    # check if depth=1 works
    files, directories = storage.list(depth=0)
    assert files == ["a"]
    # check if depth=1 works
    files, directories = storage.list(depth=1)
    assert files == ["a", "b/c"]
    # check if depth=2 works
    files, directories = storage.list(depth=2)
    assert files == ["a", "b/c", "d/e/f"]
    # check for given path /b
    files, directories = storage.list("b")
    # check that all files are there
    assert files == ["c"]
    # check if abspath raises an Exception
    with pytest.raises(ValueError) as e_info:
        # check for given path /
        files, directories = storage.list("/")


def test_list_path(storage):
    msg, content = "Test commit", "Lore ipsum"
    author = ("Example Author", "mail@example.com")
    all_files = ["a", "b/c", "b/d"]
    for f in all_files:
        assert True == storage.store(
            f, content=content, author=author, message=msg
        )
    files, directories = storage.list()
    assert files == ["a", "b/c", "b/d"]
    # check if depth=2 works
    files, directories = storage.list(depth=2)
    assert files == ["a", "b/c", "b/d"]
    # check if path works
    files, directories = storage.list("b")
    assert files == ["c", "d"]
    # check if path works
    files, directories = storage.list("b", depth=1)
    assert files == ["c", "d"]


def test_diff(storage):
    author = ("Example Author", "mail@example.com")
    filename = "test_revert.md"
    content1 = "aaa"
    message1 = "added {}".format(content1)
    content2 = "bbb"
    message2 = "added {}".format(content2)
    assert True == storage.store(
        filename, content=content1, author=author, message=message1
    )
    # check content
    assert storage.load(filename) == content1
    # change content
    assert True == storage.store(
        filename, content=content2, author=author, message=message2
    )
    # check content
    assert storage.load(filename) == content2
    # get log
    log = storage.log()
    # get revisions
    rev_b, rev_a = log[0]["revision"], log[1]["revision"]
    # get diff
    diff = storage.diff(rev_a, rev_b)
    # check -/+ strings
    assert "-aaa" in diff
    assert "+bbb" in diff


def test_rename(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad\n"
    message = "Test commit"
    filename1 = "test_rename1.md"
    filename2 = "test_rename2.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename1, content=content, author=author, message=message
    )
    # rename
    storage.rename(filename1, filename2, author=author)
    # check if file exists
    assert False == storage.exists(filename1)
    assert True == storage.exists(filename2)
    # check if file exists via list
    files, _ = storage.list()
    assert filename1 not in files
    assert filename2 in files
    # check content
    assert storage.load(filename2) == content
    # test rename fail
    with pytest.raises(gitstorage.StorageError):
        storage.rename(filename1, "", author=author)


def test_delete(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad"
    message = "Test commit"
    filename = "test_revision.md"
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename, content=content, author=author, message=message
    )
    # check if file exists
    files, _ = storage.list()
    assert filename in files
    # remove file
    storage.delete(filename, author=author)
    # check that file doesn't exist anymore
    files, _ = storage.list()
    assert filename not in files


def test_empty_log():
    with tempfile.TemporaryDirectory() as path:
        storage = gitstorage.GitStorage(path=path, initialize=True)
        assert storage.log() == []


def test_load_fail():
    with tempfile.TemporaryDirectory() as path:
        storage = gitstorage.GitStorage(path=path, initialize=True)
        with pytest.raises(gitstorage.StorageNotFound):
            storage.load("non-existent.md")
        with pytest.raises(gitstorage.StorageNotFound):
            storage.log("non-existent.md")


def test_init_fail():
    with tempfile.TemporaryDirectory() as path:
        with pytest.raises(gitstorage.StorageError):
            storage = gitstorage.GitStorage(path=path)


def test_show_commit_error(storage):
    with pytest.raises(gitstorage.StorageError):
        storage.show_commit("xxx")


def test_show_commit(storage):
    author = ("Example Author", "mail@example.com")
    filename = "test_show_commit.md"
    content1 = "aaa\n"
    message1 = "added {}".format(content1)
    content2 = "bbb\n"
    message2 = "added {}".format(content2)
    assert True == storage.store(
        filename, content=content1, author=author, message=message1
    )
    # check content
    assert storage.load(filename) == content1
    # change content
    assert True == storage.store(
        filename, content=content2, author=author, message=message2
    )
    # check content
    assert storage.load(filename) == content2
    # get log
    log = storage.log()
    # get revisions
    rev_b, rev_a = log[0]["revision"], log[1]["revision"]
    # show commit
    metadata, diff = storage.show_commit(rev_b)
    assert metadata['revision'] == rev_b
    assert "--- a/test_show_commit.md" in diff
    assert "+++ b/test_show_commit.md" in diff
    assert "\n-aaa" in diff
    assert "\n+bbb" in diff


def test_get_parent_revision(storage):
    content = "kdfjlhg gdklfjghdf gkl;djshfg dgf;lkjhs glkshjad\n"
    filename1 = "test_parentrevision1.md"
    filename2 = "test_parentrevision_random.md"
    filename1a = "test_parentrevision2.md"
    # commit the first file, the one that will be renamed
    author = ("Example Author", "mail@example.com")
    assert True == storage.store(
        filename1, content=content, author=author, message="operation 1"
    )
    # commit another file
    assert True == storage.store(
        filename2, content=content, author=author, message="operation 2"
    )
    # rename
    storage.rename(filename1, filename1a, author=author, message="operation 3")
    # fetch the log
    log = storage.log()
    # get the revision of the commits matching the operations we did
    revision1 = [x['revision'] for x in log if x['message'] == "operation 1"][
        0
    ]
    revision3 = [x['revision'] for x in log if x['message'] == "operation 3"][
        0
    ]
    # now we check the parent revision of the renamed file, with the revision of the
    # commit that did the renaming as child
    parent_revision = storage.get_parent_revision(
        filename=filename1, revision=revision3
    )
    assert parent_revision == revision1


# a revision that git would parse as a CLI option (leading '-') or is
# otherwise not a hex commit-ish must be rejected before reaching git.
INVALID_REVISIONS = [
    "--output=Home.md",
    "--contents=.env",
    "-L1,1",
    "--reverse",
    "-p",
    "--",
    "HEAD~1",
    "main",
    "not-hex-zz",
    "",
]


@pytest.fixture
def storage_with_page(storage):
    author = ("Example Author", "mail@example.com")
    storage.store(
        "Home.md",
        content="# Home\nline2\nline3\n",
        author=author,
        message="initial",
    )
    yield storage


@pytest.mark.parametrize("revision", INVALID_REVISIONS)
def test_load_rejects_invalid_revision(storage_with_page, revision):
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.load("Home.md", revision=revision)


@pytest.mark.parametrize("revision", INVALID_REVISIONS)
def test_blame_rejects_invalid_revision(storage_with_page, revision):
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.blame("Home.md", revision=revision)


@pytest.mark.parametrize("revision", INVALID_REVISIONS)
def test_diff_rejects_invalid_revision(storage_with_page, revision):
    good = storage_with_page.log()[0]["revision"]
    # rejected whether the tainted value is the first or the second argument
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.diff(revision, good)
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.diff(good, revision)


@pytest.mark.parametrize("revision", INVALID_REVISIONS)
def test_revert_rejects_invalid_revision(storage_with_page, revision):
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.revert(revision)


@pytest.mark.parametrize("revision", INVALID_REVISIONS)
def test_show_commit_rejects_invalid_revision(storage_with_page, revision):
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.show_commit(revision)


def test_diff_output_injection_does_not_write_file(storage_with_page):
    # the diff-route argument injection: '--output=<page>' must not
    # truncate/overwrite the page instead of producing a diff.
    good = storage_with_page.log()[0]["revision"]
    before = storage_with_page.load("Home.md")
    with pytest.raises(gitstorage.StorageError):
        storage_with_page.diff("--output=Home.md", good)
    assert storage_with_page.load("Home.md") == before


def test_valid_revisions_still_accepted(storage_with_page):
    author = ("Example Author", "mail@example.com")
    storage_with_page.store(
        "Home.md",
        content="# Home\nline2\nline3\nline4\n",
        author=author,
        message="second",
    )
    log = storage_with_page.log()
    rev_b, rev_a = log[0]["revision"], log[1]["revision"]
    # short hex prefix (git strips the trailing newline)
    older = storage_with_page.load("Home.md", revision=rev_a)
    assert "line3" in older and "line4" not in older
    assert storage_with_page.blame("Home.md", revision=rev_a)
    assert "line4" in storage_with_page.diff(rev_a, rev_b)
    # full hex sha
    full = storage_with_page.metadata("Home.md")["revision-full"]
    assert storage_with_page.blame("Home.md", revision=full)
    # the literal HEAD (blame default)
    assert storage_with_page.blame("Home.md", revision="HEAD")
    # uppercase hex prefix
    assert storage_with_page.blame("Home.md", revision=rev_a.upper())


def test_restore_is_scoped_to_the_given_paths(storage):
    """restore() must undo staged and working-tree changes below the given
    paths only, leaving the rest of the repository alone."""
    author = ("Example Author", "mail@example.com")
    storage.store("target.md", content="target\n", author=author)
    storage.store("bystander.md", content="bystander\n", author=author)
    # stage a rename and an edit of the target ...
    storage.rename("target.md", "renamed.md", author=author, no_commit=True)
    # ... plus an unrelated, uncommitted change
    storage.update(filename="bystander.md", content="bystander changed\n")

    storage.restore(["target.md", "renamed.md"])

    # the rename is undone ...
    assert storage.exists("target.md")
    assert not storage.exists("renamed.md")
    assert storage.load("target.md") == "target\n"
    # ... the unrelated change is untouched
    assert storage.load("bystander.md") == "bystander changed\n"
    assert "bystander.md" in storage.repo.git.diff("--cached", "--name-only")


def test_restore_ignores_paths_unknown_to_git(storage):
    """A rollback can run before anything was staged, so restore() must
    tolerate paths git has never heard of instead of raising."""
    author = ("Example Author", "mail@example.com")
    storage.store("kept.md", content="kept\n", author=author)

    # neither path is in the index or in HEAD
    storage.restore(["never_existed.md", "no/such/dir"])
    storage.restore([])

    assert storage.load("kept.md") == "kept\n"


def test_restore_handles_non_ascii_paths(storage):
    """Paths are passed to git with -z, so page names git would otherwise
    quote (core.quotePath) are still matched."""
    author = ("Example Author", "mail@example.com")
    filename = "Übung Sätze.md"
    storage.store(filename, content="original\n", author=author)
    storage.update(filename=filename, content="changed\n")

    storage.restore([filename])

    assert storage.load(filename) == "original\n"


@pytest.fixture
def outside_file():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "secret.txt")
        with open(path, "w") as f:
            f.write("secret\n")
        yield path


def test_symlink_outside_repository(storage, outside_file):
    author = ("Example Author", "mail@example.com")
    os.symlink(outside_file, os.path.join(storage.path, "leak.md"))
    assert storage.exists("leak.md") is False
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load("leak.md")
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.size("leak.md")
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.store("leak.md", content="overwritten\n", author=author)
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.canonical_filename("leak.md")
    with open(outside_file) as f:
        assert f.read() == "secret\n"


def test_symlinked_directory_outside_repository(storage, outside_file):
    author = ("Example Author", "mail@example.com")
    os.symlink(
        os.path.dirname(outside_file), os.path.join(storage.path, "subdir")
    )
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load("subdir/secret.txt")
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.store("subdir/new.md", content="new\n", author=author)
    assert not os.path.exists(
        os.path.join(os.path.dirname(outside_file), "new.md")
    )


def test_list_symlinked_directory_outside_repository(storage, outside_file):
    author = ("Example Author", "mail@example.com")
    storage.store("inside/page.md", content="page\n", author=author)
    os.symlink(
        os.path.dirname(outside_file), os.path.join(storage.path, "subdir")
    )
    os.symlink("inside", os.path.join(storage.path, "shortcut"))
    # do not walk outside the repository or into .git
    assert storage.list("subdir") == ([], [])
    assert storage.list("..") == ([], [])
    assert storage.list(".git") == ([], [])
    # a directory symlink inside the repository is still listed
    assert storage.list("shortcut") == (["page.md"], [])
    # unless external symlinks are allowed
    storage.allow_external_symlinks = True
    assert storage.list("subdir") == (["secret.txt"], [])


@pytest.mark.parametrize("preserve_symlink_target", [False, True])
def test_rename_into_symlinked_directory_outside_repository(
    storage, outside_file, preserve_symlink_target
):
    author = ("Example Author", "mail@example.com")
    outside_dir = os.path.dirname(outside_file)
    storage.store("target.md", content="target\n", author=author)
    os.makedirs(os.path.join(storage.path, "folder"))
    os.symlink("../target.md", os.path.join(storage.path, "folder/link.md"))
    storage.commit(["folder/link.md"], message="link", author=author)
    os.symlink(outside_dir, os.path.join(storage.path, "subdir"))
    for filename in ["target.md", "folder/link.md"]:
        with pytest.raises(gitstorage.StorageUnsafePath):
            storage.rename(
                filename,
                "subdir/moved.md",
                author=author,
                preserve_symlink_target=preserve_symlink_target,
            )
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.rename("folder", "subdir/folder", author=author)
    # nothing was moved or created outside the repository
    assert sorted(os.listdir(outside_dir)) == ["secret.txt"]
    assert storage.load("target.md") == "target\n"
    assert os.readlink(os.path.join(storage.path, "folder/link.md")) == (
        "../target.md"
    )
    assert not storage.repo.is_dirty()


def test_rename_into_git_directory(storage):
    author = ("Example Author", "mail@example.com")
    storage.store("page.md", content="page\n", author=author)
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.rename("page.md", ".git/hooks/page.md", author=author)
    assert storage.load("page.md") == "page\n"
    assert not os.path.exists(os.path.join(storage.path, ".git/hooks/page.md"))
    assert not storage.repo.is_dirty()


def test_symlink_into_git_directory(storage):
    author = ("Example Author", "mail@example.com")
    storage.store("page.md", content="page\n", author=author)
    os.symlink(".git/config", os.path.join(storage.path, "config.md"))
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load("config.md")
    with pytest.raises(gitstorage.StorageUnsafePath):
        storage.store("config.md", content="[core]\n", author=author)
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load(".git/config")
    # .git stays protected even if external symlinks are allowed
    storage.allow_external_symlinks = True
    with pytest.raises(gitstorage.StorageNotFound):
        storage.load("config.md")


def test_symlink_inside_repository(storage):
    author = ("Example Author", "mail@example.com")
    storage.store("target.md", content="target\n", author=author)
    os.symlink("target.md", os.path.join(storage.path, "link.md"))
    assert storage.exists("link.md") is True
    assert storage.load("link.md") == "target\n"


def test_gc(storage):
    author = ("Example Author", "mail@example.com")
    storage.store("page.md", content="page\n", author=author)
    assert "packs: 0" in storage.count_objects()
    storage.gc()
    stats = storage.count_objects()
    assert "count: 0" in stats
    assert "packs: 1" in stats
    # the page is still there
    assert storage.load("page.md") == "page\n"


def test_allow_external_symlinks(storage, outside_file):
    storage.allow_external_symlinks = True
    os.symlink(outside_file, os.path.join(storage.path, "shared.md"))
    assert storage.load("shared.md") == "secret\n"
    assert storage.canonical_filename("shared.md") == "shared.md"


def test_canonical_filename_resolves_internal_symlink(storage):
    author = ("Example Author", "mail@example.com")
    storage.store(
        "target/page.md",
        content="target\n",
        author=author,
    )

    os.makedirs(os.path.join(storage.path, "shortcuts"), exist_ok=True)
    os.symlink(
        "../target/page.md",
        os.path.join(storage.path, "shortcuts/link.md"),
    )

    assert storage.canonical_filename("shortcuts/link.md") == "target/page.md"


def test_islink(storage, outside_file):
    author = ("Test", "test@example.org")

    storage.store("target.md", content="target\n", author=author)
    os.mkdir(os.path.join(storage.path, "folder"))

    os.symlink("target.md", os.path.join(storage.path, "link.md"))
    os.symlink("folder", os.path.join(storage.path, "dirlink"))
    os.symlink("missing.md", os.path.join(storage.path, "broken.md"))
    os.symlink(".git/config", os.path.join(storage.path, "gitlink"))
    os.symlink(outside_file, os.path.join(storage.path, "external"))

    assert storage.islink("link.md") is True
    assert storage.islink("dirlink") is True
    assert storage.islink("broken.md") is True

    assert storage.islink("target.md") is False
    assert storage.islink("folder") is False
    assert storage.islink("missing.md") is False

    assert storage.islink("gitlink") is False
    assert storage.islink("external") is False

    storage.allow_external_symlinks = True

    assert storage.islink("external") is True
    assert storage.islink("gitlink") is False


@pytest.mark.parametrize("name", ["Mallory <3", "Mal\nlory", "Mallory>"])
def test_author_with_special_characters(storage, name):
    mallory = (name, "mallory@example.com")
    bob = ("Bob", "bob@example.com")
    storage.store("other.md", content="one\n", author=bob, message="add")
    storage.store("old.md", content="old\n", author=bob, message="add")
    # every change is committed under the name of its author
    storage.store("page.md", content="page\n", author=mallory, message="add")
    storage.delete("old.md", author=mallory, message="delete")
    storage.store("new.md", content="new\n", author=bob, message="add")
    revision = storage.log("new.md")[0]["revision"]
    storage.revert(revision, author=mallory, message="revert")
    storage.commit("other.md", author=mallory, message="commit", no_add=True)
    for filename in ["page.md", "old.md", "new.md"]:
        assert storage.log(filename)[0]["author_name"].startswith("Mal")
    assert storage.repo.git.status("--porcelain") == ""
    # nothing is left for the next commit
    storage.store("other.md", content="two\n", author=bob, message="edit")
    assert storage.log()[0]["files"] == ["other.md"]
