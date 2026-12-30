#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import pytest
import base64
import pathlib
from io import BytesIO
from flask import url_for
from otterwiki.gitstorage import StorageError


@pytest.fixture
def app_with_attachments(create_app):
    # create test page
    message = "Test.md commit"
    filename = "test.md"
    author = ("Example Author", "mail@example.com")
    # create attachment
    create_app.storage.store(
        filename,
        content="# Test\nAttachment Test.",
        author=author,
        message=message,
    )
    assert True == create_app.storage.exists(filename)
    # create txt attachment
    message = "Test/attachment0.txt attach0-commit"
    create_app.storage.store(
        "test/attachment0.txt",
        content="attachment0-content0",
        author=author,
        message=message,
    )
    assert True == create_app.storage.exists("test/attachment0.txt")
    # create gif attachment
    message = "Test/attachment1.gif attach1-commit"
    content_b64 = "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    create_app.storage.store(
        "test/attachment1.gif",
        content=base64.b64decode(content_b64),
        author=author,
        message=message,
        mode="wb",
    )
    assert True == create_app.storage.exists("test/attachment1.gif")
    # create svg attachment
    message = "Test/attachment2.svg attach2-commit"
    svg_content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        '<rect width="10" height="10" fill="red"/></svg>'
    )
    create_app.storage.store(
        "test/attachment2.svg",
        content=svg_content,
        author=author,
        message=message,
    )
    assert True == create_app.storage.exists("test/attachment2.svg")
    yield create_app


@pytest.fixture
def test_client(app_with_attachments):
    client = app_with_attachments.test_client()
    client._app = app_with_attachments
    yield client


def test_app_with_attachments(test_client):
    response = test_client.get("/Test/view")
    assert response.status_code == 200


def test_list_attachments(test_client):
    response = test_client.get("/Test/attachments")
    assert response.status_code == 200
    assert "attachment0.txt" in response.data.decode()


def test_get_attachment0_legcay(test_client):
    response = test_client.get("/Test/a/attachment0.txt")
    assert response.status_code == 200
    assert "attachment0-content0" in response.data.decode()


def test_get_attachment0(test_client):
    response = test_client.get("/Test/attachment0.txt")
    assert response.status_code == 200
    assert "attachment0-content0" in response.data.decode()


def test_edit_attachment0(test_client):
    response = test_client.get("/Test/attachment/attachment0.txt")
    assert response.status_code == 200
    assert "attach0-commit" in response.data.decode()


def test_thumbnail_legacy(test_client):
    response = test_client.get("/Test/attachment/attachment1.gif")
    assert response.status_code == 200
    assert "attach1-commit" in response.data.decode()
    # test download
    response = test_client.get("/Test/a/attachment1.gif")
    assert response.status_code == 200
    # test thumbnail
    response = test_client.get("/Test/t/attachment1.gif")
    assert response.status_code == 200


def test_thumbnail(test_client):
    # test download
    response = test_client.get("/Test/attachment1.gif")
    assert response.status_code == 200
    # test thumbnail
    response = test_client.get("/Test/attachment1.gif?thumbnail")
    assert response.status_code == 200
    # test thumbnail
    response = test_client.get("/Test/attachment1.gif?thumbnail=10")
    assert response.status_code == 200


def test_resize_does_not_enlarge(test_client):
    import PIL.Image

    # attachment1.gif is 1x1, resize must never enlarge it
    for query in [
        "width=3000",
        "height=3000",
        "width=3000&height=3000",
    ]:
        response = test_client.get(f"/Test/attachment1.gif?{query}")
        assert response.status_code == 200
        image = PIL.Image.open(BytesIO(response.data))
        assert image.size == (1, 1)


def test_resize_downscale(test_client):
    import PIL.Image

    buffer = BytesIO()
    PIL.Image.new("RGB", (40, 20)).save(buffer, format="PNG")
    test_client._app.storage.store(
        "test/wide.png",
        content=buffer.getvalue(),
        author=("Example Author", "mail@example.com"),
        message="wide.png",
        mode="wb",
    )
    for query, expected in [
        ("width=20", (20, 10)),
        ("height=10", (20, 10)),
        ("width=10&height=10", (10, 10)),
        ("width=1", (1, 1)),
        ("width=80", (40, 20)),
        ("width=80&height=5", (40, 5)),
    ]:
        response = test_client.get(f"/Test/wide.png?{query}")
        assert response.status_code == 200
        image = PIL.Image.open(BytesIO(response.data))
        assert image.size == expected


def test_resize_respects_exif_orientation(test_client):
    import PIL.Image

    # phones store a portrait photo as a landscape image, 6 means that it
    # has to be rotated by 90 degrees clockwise: the left half goes to the top
    stored_image = PIL.Image.new("RGB", (40, 20), "blue")
    stored_image.paste("red", (0, 0, 20, 20))
    exif = PIL.Image.Exif()
    exif[0x0112] = 6
    buffer = BytesIO()
    stored_image.save(buffer, format="JPEG", quality=95, exif=exif)
    test_client._app.storage.store(
        "test/portrait.jpg",
        content=buffer.getvalue(),
        author=("Example Author", "mail@example.com"),
        message="portrait.jpg",
        mode="wb",
    )
    for query, expected in [
        ("thumbnail=20", (10, 20)),
        ("width=10", (10, 20)),
        ("height=20", (10, 20)),
        ("width=10&height=10", (10, 10)),
    ]:
        response = test_client.get(f"/Test/portrait.jpg?{query}")
        assert response.status_code == 200
        image = PIL.Image.open(BytesIO(response.data))
        assert image.format == "JPEG"
        assert image.size == expected
        # the thumbnail must not be rotated a second time by the browser
        assert image.getexif().get(0x0112, 1) == 1
        red, _, blue = image.getpixel((5, 1))
        assert red > blue
        red, _, blue = image.getpixel((5, image.height - 2))
        assert red < blue


def test_resize_invalid_dimensions(test_client):
    for query in [
        "width=0",
        "width=-5",
        "height=0",
        "height=-5",
        "size=0",
        "size=-3",
        "thumbnail=0",
    ]:
        response = test_client.get(f"/Test/attachment1.gif?{query}")
        assert response.status_code == 400


def test_thumbnail_svg(test_client):
    # SVG cannot be processed by PIL; the original file must be served
    response = test_client.get("/Test/attachment2.svg?thumbnail")
    assert response.status_code == 200
    assert b"<svg" in response.data
    response = test_client.get("/Test/attachment2.svg?thumbnail=10")
    assert response.status_code == 200
    assert b"<svg" in response.data


def test_rename_attachment(test_client, req_ctx):
    response = test_client.get("/Test/attachments")
    assert response.status_code == 200
    assert "attachment0.txt" in response.data.decode()
    response = test_client.post(
        url_for(
            "edit_attachment", pagepath="Test", filename="attachment0.txt"
        ),
        data={
            "new_filename": "attachment0_renamed.txt",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "attachment0_renamed.txt" in response.data.decode()


def _gif_bytes():
    content_b64 = "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    return base64.b64decode(content_b64)


def test_upload_attachment_unicode_filename(test_client):
    # issue #560: unicode characters must be preserved on upload
    filename = "Градове.gif"
    data = {"file": (BytesIO(_gif_bytes()), filename)}
    response = test_client.post(
        "/Test/attachments",
        content_type="multipart/form-data",
        data=data,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert filename in response.data.decode()
    # the file exists on disk with its unicode name preserved
    storage_path = test_client._app.storage.path
    assert pathlib.Path(storage_path, "test", filename).exists()


def test_upload_attachment_path_traversal(test_client):
    # a traversal filename must land safely inside the attachment dir
    data = {"file": (BytesIO(_gif_bytes()), "../../evil.gif")}
    response = test_client.post(
        "/Test/attachments",
        content_type="multipart/form-data",
        data=data,
        follow_redirects=True,
    )
    assert response.status_code == 200
    storage_path = test_client._app.storage.path
    # stored inside the page's attachment directory, not outside the repo
    assert pathlib.Path(storage_path, "test", "evil.gif").exists()
    assert not pathlib.Path(storage_path).parent.joinpath("evil.gif").exists()


def test_rename_attachment_unicode(test_client, req_ctx):
    response = test_client.post(
        url_for(
            "edit_attachment", pagepath="Test", filename="attachment0.txt"
        ),
        data={"new_filename": "Градове.txt"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Градове.txt" in response.data.decode()
    storage_path = test_client._app.storage.path
    assert pathlib.Path(storage_path, "test", "Градове.txt").exists()


def test_rename_page_with_attachment(app_with_attachments, test_client):
    # create test page
    filename = "testa.md"
    author = ("Example Author", "mail@example.com")
    # create attachment
    app_with_attachments.storage.store(
        filename,
        content="# Test AB\nAttachment Test.",
        author=author,
        message="create testa",
    )
    assert True == app_with_attachments.storage.exists(filename)
    # create txt attachment
    app_with_attachments.storage.store(
        "testa/attachment0.txt",
        content="attachment0-content0",
        author=author,
        message="added attachment to testa",
    )
    # test attachment exists
    rv = test_client.get("/Testa/a/attachment0.txt")
    assert rv.status_code == 200
    # rename page
    rv = test_client.post(
        "/{}/rename".format("Testa"),
        data={"new_pagename": "Testb", "message": "renamed testa to testb"},
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # check that the attachment has been renamed, too
    rv = test_client.get("/Testb/a/attachment0.txt")
    assert rv.status_code == 200
    rv = test_client.get("/Testb/attachment0.txt")
    assert rv.status_code == 200

    # get log to find the revisions
    log = app_with_attachments.storage.log()[:3]
    assert log[1]["message"] == "added attachment to testa"

    rv = test_client.get(
        f"/Testb/attachment0.txt?revision={log[0]['revision']}"
    )
    assert rv.status_code == 200
    rv = test_client.get(f"/Testb/a/attachment0.txt/{log[0]['revision']}")
    assert rv.status_code == 200
    rv = test_client.get(
        f"/Testb/a/attachment0.txt?revision={log[0]['revision']}"
    )
    assert rv.status_code == 200

    # without a revision the attachment can not be found
    rv = test_client.get("/Testa/a/attachment0.txt")
    assert rv.status_code == 404

    # with the revision the attachment is found
    rv = test_client.get(f"/Testa/a/attachment0.txt/{log[1]['revision']}")
    assert rv.status_code == 200
    rv = test_client.get(
        f"/Testa/a/attachment0.txt?revision={log[1]['revision']}"
    )
    assert rv.status_code == 200


ATTACHMENT_XSS_PAYLOAD = b"<script>alert(document.domain)</script>"


@pytest.mark.parametrize(
    "filename",
    [
        "poc.html",
        "poc.htm",
        "poc.xhtml",
        "poc.xht",
        "poc.xml",
        "poc.xsl",
    ],
)
def test_attachment_active_content_is_downloaded(test_client, filename):
    data = {"file": (BytesIO(ATTACHMENT_XSS_PAYLOAD), filename)}
    rv = test_client.post(
        "/Home/attachments",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client.get(f"/Home/a/{filename}")
    assert rv.status_code == 200
    assert rv.data == ATTACHMENT_XSS_PAYLOAD
    assert rv.headers["Content-Disposition"].startswith("attachment")
    assert filename in rv.headers["Content-Disposition"]
    assert "sandbox" in rv.headers["Content-Security-Policy"]
    # the same applies to an attachment requested with a revision
    revision = test_client.application.storage.log()[0]["revision"]
    rv = test_client.get(f"/Home/a/{filename}/{revision}")
    assert rv.status_code == 200
    assert rv.headers["Content-Disposition"].startswith("attachment")
    assert "sandbox" in rv.headers["Content-Security-Policy"]


def test_attachment_svg_is_inline_and_sandboxed(test_client):
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        b'<script>alert(document.domain)</script>'
        b'<rect width="10" height="10" fill="red"/></svg>'
    )
    data = {"file": (BytesIO(svg), "poc.svg")}
    rv = test_client.post(
        "/Home/attachments",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    revision = test_client.application.storage.log()[0]["revision"]
    for url in [
        "/Home/a/poc.svg",
        f"/Home/a/poc.svg/{revision}",
        "/Home/t/poc.svg",
    ]:
        rv = test_client.get(url)
        assert rv.status_code == 200, url
        assert rv.content_type.startswith("image/svg+xml"), url
        assert not rv.headers.get("Content-Disposition", "").startswith(
            "attachment"
        ), url
        csp = rv.headers["Content-Security-Policy"]
        assert "sandbox" in csp, url
        assert "default-src 'none'" in csp, url
        assert "script-src" not in csp, url


def test_attachment_image_and_text_stay_inline(
    app_with_attachments, test_client
):
    rv = test_client.get("/Test/a/attachment1.gif")
    assert rv.status_code == 200
    assert rv.content_type == "image/gif"
    assert not rv.headers.get("Content-Disposition", "").startswith(
        "attachment"
    )
    assert "sandbox" in rv.headers["Content-Security-Policy"]
    rv = test_client.get("/Test/t/attachment1.gif")
    assert rv.status_code == 200
    assert "sandbox" in rv.headers["Content-Security-Policy"]
    rv = test_client.get("/Test/a/attachment0.txt")
    assert rv.status_code == 200
    assert not rv.headers.get("Content-Disposition", "").startswith(
        "attachment"
    )


def test_attachment_pdf_skips_sandbox(test_client):
    data = {"file": (BytesIO(b"%PDF-1.4\n%%EOF\n"), "doc.pdf")}
    rv = test_client.post(
        "/Home/attachments",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client.get("/Home/a/doc.pdf")
    assert rv.status_code == 200
    assert rv.content_type == "application/pdf"
    assert "Content-Security-Policy" not in rv.headers
    assert not rv.headers.get("Content-Disposition", "").startswith(
        "attachment"
    )


def test_attachment_active_content_unicode_filename(test_client):
    filename = "日本語.html"
    data = {"file": (BytesIO(ATTACHMENT_XSS_PAYLOAD), filename)}
    rv = test_client.post(
        "/Home/attachments",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client.get(f"/Home/a/{filename}")
    assert rv.status_code == 200
    disposition = rv.headers["Content-Disposition"]
    assert disposition.startswith("attachment")
    assert "filename*=UTF-8''" in disposition
    # the header must be encodable for the WSGI server
    disposition.encode("latin-1")


@pytest.mark.parametrize("path", ["/Linkpage/view", "/Linkpage/attachments"])
def test_external_symlink_is_skipped(create_app, tmp_path, path):
    """A symlink to a path outside the repository, e.g. pushed via git, must
    not break the views that list the attachments of a page."""
    author = ("Test Author", "test@example.com")
    create_app.storage.store(
        "linkpage.md",
        content="# Linkpage\n",
        author=author,
        message="add page",
    )
    create_app.storage.store(
        "linkpage/real.txt",
        content="real attachment\n",
        author=author,
        message="add attachment",
    )
    outside = tmp_path / "outside.csv"
    outside.write_text("outside-content-12345\n")
    os.symlink(
        str(outside),
        os.path.join(create_app.storage.path, "linkpage", "link.csv"),
    )
    response = create_app.test_client().get(path)
    assert response.status_code == 200
    html = response.data.decode()
    assert "link.csv" not in html
    assert "outside-content-12345" not in html
    if path.endswith("/attachments"):
        assert "real.txt" in html


@pytest.mark.parametrize("filename", ["pwned.txt", "config"])
def test_upload_into_symlinked_git_directory(create_app, filename):
    """A page attachment directory symlinked to .git, e.g. pushed via git,
    must not allow an upload to write into .git."""
    author = ("Test Author", "test@example.com")
    create_app.storage.store(
        "evilpage.md",
        content="# Evilpage\n",
        author=author,
        message="add page",
    )
    gitdir = os.path.join(create_app.storage.path, ".git")
    with open(os.path.join(gitdir, "config")) as f:
        config = f.read()
    os.symlink(".git", os.path.join(create_app.storage.path, "evilpage"))
    client = create_app.test_client()
    data = {"file": (BytesIO(b"pwned"), filename)}
    with pytest.raises(StorageError):
        client.post(
            "/Evilpage/attachments",
            content_type="multipart/form-data",
            data=data,
        )
    assert not os.path.exists(os.path.join(gitdir, "pwned.txt"))
    with open(os.path.join(gitdir, "config")) as f:
        assert f.read() == config


@pytest.mark.parametrize("filename", [".git", ".GIT"])
def test_upload_attachment_named_git(create_app, filename):
    """An attachment named .git must not be written, git would treat the
    attachment directory as a nested repository."""
    author = ("Test Author", "test@example.com")
    create_app.storage.store(
        "nestedgit.md",
        content="# Nestedgit\n",
        author=author,
        message="add page",
    )
    client = create_app.test_client()
    data = {"file": (BytesIO(b"gitdir: /tmp/evil\n"), filename)}
    with pytest.raises(StorageError):
        client.post(
            "/Nestedgit/attachments",
            content_type="multipart/form-data",
            data=data,
        )
    attachment_dir = os.path.join(create_app.storage.path, "nestedgit")
    assert not os.path.exists(os.path.join(attachment_dir, ".git"))
    assert not os.path.exists(os.path.join(attachment_dir, filename))


def test_rename_attachment_to_git(create_app):
    """An attachment must not be renamed to .git."""
    author = ("Test Author", "test@example.com")
    create_app.storage.store(
        "nestedgit.md",
        content="# Nestedgit\n",
        author=author,
        message="add page",
    )
    create_app.storage.store(
        "nestedgit/test.txt",
        content="gitdir: /tmp/evil\n",
        author=author,
        message="add attachment",
    )
    client = create_app.test_client()
    client.post(
        "/Nestedgit/attachment/test.txt",
        data={"new_filename": ".git", "message": ""},
        follow_redirects=True,
    )
    attachment_dir = os.path.join(create_app.storage.path, "nestedgit")
    assert not os.path.exists(os.path.join(attachment_dir, ".git"))
    assert os.path.exists(os.path.join(attachment_dir, "test.txt"))


def test_upload_markdown_attachment_too_deep(test_client):
    # a markdown attachment is a page one level below the page
    pagepath = "/".join(["y"] * 32)
    test_client.post(
        "/{}/save".format(pagepath),
        data={"content": "# Deep\n", "commit": "deep"},
    )
    data = {"file": (BytesIO(b"# Deep\n"), "deep.md")}
    response = test_client.post(
        "/{}/attachments".format(pagepath),
        content_type="multipart/form-data",
        data=data,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "The page path is too deep." in response.data.decode()
    storage_path = test_client._app.storage.path
    assert not pathlib.Path(storage_path, pagepath, "deep.md").exists()
    for url in ["/", "/-/index"]:
        assert test_client.get(url).status_code == 200
