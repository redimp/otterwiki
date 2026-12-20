#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai

import pytest
from base64 import b64encode

UPLOAD_PACK_REQUEST = "application/x-git-upload-pack-request"
RECEIVE_PACK_REQUEST = "application/x-git-receive-pack-request"


@pytest.fixture
def create_app_with_git(create_app):
    create_app.config["GIT_WEB_SERVER"] = True
    yield create_app
    create_app.config["GIT_WEB_SERVER"] = False


@pytest.fixture
def test_client_with_git(create_app_with_git):
    client = create_app_with_git.test_client()
    return client


def test_git_info_refs_404(create_app, test_client):
    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 404

    rv = test_client.get(
        "/.git/info/refs?service=git-receive-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 404

    rv = test_client.post("/.git/git-upload-pack")
    assert rv.status_code == 404

    rv = test_client.post("/.git/git-receive-pack")
    assert rv.status_code == 404


def test_git_info_refs(create_app_with_git, test_client_with_git):
    create_app_with_git.config["READ_ACCESS"] = "ANONYMOUS"
    create_app_with_git.config["WRITE_ACCESS"] = "ANONYMOUS"
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-receive-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 200

    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-random-service",
        follow_redirects=True,
    )
    assert rv.status_code == 400


def test_git_info_refs_permissions(create_app_with_git, test_client_with_git):
    create_app_with_git.config["READ_ACCESS"] = "ANONYMOUS"
    create_app_with_git.config["WRITE_ACCESS"] = "ANONYMOUS"
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-receive-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    create_app_with_git.config["WRITE_ACCESS"] = "ADMIN"

    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 200
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-receive-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 401

    create_app_with_git.config["READ_ACCESS"] = "ADMIN"

    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 401
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-receive-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 401


def test_git_pack(create_app_with_git, test_client_with_git):
    create_app_with_git.config["READ_ACCESS"] = "ANONYMOUS"
    create_app_with_git.config["WRITE_ACCESS"] = "ANONYMOUS"
    create_app_with_git.config["ATTACHMENT_ACCESS"] = "ANONYMOUS"
    rv = test_client_with_git.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    rv = test_client_with_git.post(
        "/.git/git-upload-pack",
        content_type=UPLOAD_PACK_REQUEST,
    )
    # We expect 500 here, since we are not providing the correct data=b'00a8want ... multi_ack_detailed no-done side-band-64k thin-pack ofs-delta deepen-since deepen-not ...'
    assert rv.status_code == 500

    rv = test_client_with_git.post(
        "/.git/git-receive-pack", content_type=RECEIVE_PACK_REQUEST
    )
    assert rv.status_code == 500

    create_app_with_git.config["ATTACHMENT_ACCESS"] = "ADMIN"
    rv = test_client_with_git.post(
        "/.git/git-upload-pack", content_type=UPLOAD_PACK_REQUEST
    )
    assert rv.status_code == 500

    rv = test_client_with_git.post("/.git/git-receive-pack")
    assert rv.status_code == 401


def test_git_pack_auth(app_with_user):
    test_client = app_with_user.test_client()
    app_with_user.config["GIT_WEB_SERVER"] = True
    app_with_user.config["READ_ACCESS"] = "APPROVED"
    app_with_user.config["WRITE_ACCESS"] = "APPROVED"
    app_with_user.config["ATTACHMENT_ACCESS"] = "APPROVED"

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
    )
    assert rv.status_code == 401

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        follow_redirects=True,
        headers={
            "Authorization": "Basic {}".format(
                b64encode(b"test_user:test_password")
            )
        },
    )
    assert rv.status_code == 401

    credentials = b64encode(b"mail@example.org:password1234").decode('utf-8')

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        headers={"Authorization": f"Basic {credentials}"},
    )
    assert rv.status_code == 200

    app_with_user.config["GIT_WEB_SERVER"] = False
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_user.config["WRITE_ACCESS"] = "ANONYMOUS"
    app_with_user.config["ATTACHMENT_ACCESS"] = "ANONYMOUS"


def test_git_pack_auth_user(app_with_user):
    from otterwiki.auth import SimpleAuth, generate_password_hash, db
    from datetime import datetime

    app_with_user.config["GIT_WEB_SERVER"] = True
    # Lock down the wiki
    app_with_user.config["READ_ACCESS"] = "ADMIN"
    app_with_user.config["WRITE_ACCESS"] = "ADMIN"
    app_with_user.config["ATTACHMENT_ACCESS"] = "ADMIN"
    # create a user with permissions
    user = SimpleAuth.User(
        name="Configured User",  # pyright: ignore
        email="configured@user.org",  # pyright: ignore
        password_hash=generate_password_hash(
            "password1234", method="scrypt"
        ),  # pyright: ignore
        first_seen=datetime.now(),  # pyright: ignore
        last_seen=datetime.now(),  # pyright: ignore
        allow_read=True,  # pyright: ignore
        allow_write=True,  # pyright: ignore
        allow_upload=False,  # pyright: ignore
        is_approved=True,  # pyright: ignore
        is_admin=False,  # pyright: ignore
        email_confirmed=True,  # pyright: ignore
    )
    db.session.add(user)
    db.session.commit()

    test_client = app_with_user.test_client()
    admin_credentials = b64encode(b"mail@example.org:password1234").decode(
        'utf-8'
    )
    user_credentials = b64encode(b"configured@user.org:password1234").decode(
        'utf-8'
    )

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        headers={"Authorization": f"Basic {admin_credentials}"},
    )
    assert rv.status_code == 200
    rv = test_client.post(
        "/.git/git-receive-pack",
        headers={"Authorization": f"Basic {admin_credentials}"},
        content_type=RECEIVE_PACK_REQUEST,
    )
    # 500 is in this test okay, since we are not sending the correct data
    assert rv.status_code == 500

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        headers={"Authorization": f"Basic {user_credentials}"},
    )
    # since our user has allow_read=True
    assert rv.status_code == 200

    rv = test_client.post(
        "/.git/git-receive-pack",
        headers={"Authorization": f"Basic {user_credentials}"},
    )
    # user has allow_upload == False
    assert rv.status_code == 403

    # update user
    user.allow_upload = True
    db.session.add(user)
    db.session.commit()

    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        headers={"Authorization": f"Basic {user_credentials}"},
    )
    assert rv.status_code == 200

    app_with_user.config["GIT_WEB_SERVER"] = False
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_user.config["WRITE_ACCESS"] = "ANONYMOUS"
    app_with_user.config["ATTACHMENT_ACCESS"] = "ANONYMOUS"


def test_git_push_symlink_outside_repository(
    create_app_with_git, admin_client, tmpdir
):
    import os
    import subprocess
    from otterwiki.server import storage
    from otterwiki.remote import GitHttpServer

    def git(*args, cwd=None):
        subprocess.run(
            ["git", "-c", "user.name=x", "-c", "user.email=x@x", *args],
            cwd=cwd,
            check=True,
            capture_output=True,
        )

    # configures receive.denyCurrentBranch=updateInstead
    GitHttpServer(storage.path)
    secret = tmpdir.join("secret.txt")
    secret.write("secret\n")
    clone = str(tmpdir.join("clone"))
    git("clone", storage.path, clone)
    os.symlink(str(secret), os.path.join(clone, "leak.md"))
    git("add", "leak.md", cwd=clone)
    git("commit", "-m", "symlink", cwd=clone)
    git("push", "origin", "HEAD", cwd=clone)
    assert os.path.islink(os.path.join(storage.path, "leak.md"))

    rv = admin_client.get("/Leak/source?raw")
    assert rv.status_code == 404
    assert "secret" not in rv.data.decode()
    rv = admin_client.post(
        "/Leak/save", data={"content": "overwritten", "commit": "x"}
    )
    assert rv.status_code == 403
    assert secret.read() == "secret\n"


@pytest.fixture
def git_http_server(create_app_with_git, monkeypatch):
    """
    Serve the app on a local port, so that a real git client can push to
    the git http server.
    """
    import threading
    from werkzeug.serving import make_server
    from otterwiki.server import storage, githttpserver
    from otterwiki.remote import GitHttpServer

    for key in ["READ_ACCESS", "WRITE_ACCESS", "ATTACHMENT_ACCESS"]:
        monkeypatch.setitem(create_app_with_git.config, key, "ANONYMOUS")
    # the git http server is created once, make it serve this repository
    monkeypatch.setattr(githttpserver, "path", storage.path)
    # configures receive.denyCurrentBranch=updateInstead
    GitHttpServer(storage.path)
    storage.store(
        "home.md",
        content="# Home",
        author=("John", "john@example.com"),
        message="initial commit",
    )
    server = make_server("127.0.0.1", 0, create_app_with_git, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/.git"
    server.shutdown()
    thread.join()


def _git(*args, cwd=None):
    import os
    import subprocess

    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", NO_PROXY="*")
    return subprocess.run(
        ["git", "-c", "user.name=x", "-c", "user.email=x@x", *args],
        cwd=cwd,
        capture_output=True,
        env=env,
    )


@pytest.mark.parametrize("allow_force_push", [False, True])
def test_git_http_push_force_and_delete(
    create_app_with_git, git_http_server, tmpdir, monkeypatch, allow_force_push
):
    from otterwiki.server import storage

    monkeypatch.setitem(
        create_app_with_git.config,
        "GIT_WEB_SERVER_ALLOW_FORCE_PUSH",
        allow_force_push,
    )
    history = [c.hexsha for c in storage.repo.iter_commits()]
    branch = storage.repo.active_branch.name
    clone = str(tmpdir.join("clone"))
    assert _git("clone", git_http_server, clone).returncode == 0

    # a regular push is always fine
    with open(tmpdir.join("clone", "home.md"), "w") as f:
        f.write("# Home, updated")
    assert _git("commit", "-am", "update", cwd=clone).returncode == 0
    assert _git("push", "origin", "HEAD", cwd=clone).returncode == 0
    history = [storage.repo.head.commit.hexsha] + history

    # replace the history with an unrelated commit
    assert _git("checkout", "--orphan", "rewrite", cwd=clone).returncode == 0
    with open(tmpdir.join("clone", "home.md"), "w") as f:
        f.write("# Rewritten")
    assert _git("commit", "-am", "history gone", cwd=clone).returncode == 0
    rv = _git("push", "--force", "origin", f"rewrite:{branch}", cwd=clone)
    assert _git("push", "origin", "rewrite:other", cwd=clone).returncode == 0
    rv_delete = _git("push", "origin", "--delete", "other", cwd=clone)
    heads = [h.name for h in storage.repo.heads]
    commits = [c.hexsha for c in storage.repo.iter_commits()]
    if allow_force_push:
        assert rv.returncode == 0
        assert [c.message for c in storage.repo.iter_commits()] == [
            "history gone\n"
        ]
        assert rv_delete.returncode == 0
        assert "other" not in heads
    else:
        assert rv.returncode != 0
        assert commits == history
        assert rv_delete.returncode != 0
        assert "other" in heads


def test_git_push_force_without_http_not_restricted(
    create_app_with_git, git_http_server, tmpdir
):
    """The restriction applies to the git http server only, a push e.g.
    via ssh or on the server itself may still rewrite the history."""
    from otterwiki.server import storage

    branch = storage.repo.active_branch.name
    clone = str(tmpdir.join("clone"))
    assert _git("clone", storage.path, clone).returncode == 0
    assert _git("checkout", "--orphan", "rewrite", cwd=clone).returncode == 0
    with open(tmpdir.join("clone", "home.md"), "w") as f:
        f.write("# Rewritten")
    assert _git("commit", "-am", "history gone", cwd=clone).returncode == 0
    rv = _git("push", "--force", "origin", f"rewrite:{branch}", cwd=clone)
    assert rv.returncode == 0
    assert [c.message for c in storage.repo.iter_commits()] == [
        "history gone\n"
    ]


def test_git_auth_email_not_confirmed(app_with_user):
    from otterwiki.auth import SimpleAuth, generate_password_hash, db
    from datetime import datetime

    app_with_user.config["GIT_WEB_SERVER"] = True
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    app_with_user.config["READ_ACCESS"] = "REGISTERED"
    app_with_user.config["WRITE_ACCESS"] = "REGISTERED"
    app_with_user.config["ATTACHMENT_ACCESS"] = "REGISTERED"
    # create a user with an unconfirmed email address
    user = SimpleAuth.User(
        name="Unconfirmed User",  # pyright: ignore
        email="unconfirmed@user.org",  # pyright: ignore
        password_hash=generate_password_hash(
            "password1234", method="scrypt"
        ),  # pyright: ignore
        first_seen=datetime.now(),  # pyright: ignore
        last_seen=datetime.now(),  # pyright: ignore
        is_approved=True,  # pyright: ignore
        is_admin=False,  # pyright: ignore
        email_confirmed=False,  # pyright: ignore
    )
    db.session.add(user)
    db.session.commit()

    test_client = app_with_user.test_client()
    user_credentials = b64encode(b"unconfirmed@user.org:password1234").decode(
        'utf-8'
    )

    for service in ["git-upload-pack", "git-receive-pack"]:
        rv = test_client.get(
            f"/.git/info/refs?service={service}",
            headers={"Authorization": f"Basic {user_credentials}"},
        )
        assert rv.status_code == 403
    rv = test_client.post(
        "/.git/git-receive-pack",
        headers={"Authorization": f"Basic {user_credentials}"},
    )
    assert rv.status_code == 403

    # confirm the email address
    user.email_confirmed = True
    db.session.add(user)
    db.session.commit()

    for service in ["git-upload-pack", "git-receive-pack"]:
        rv = test_client.get(
            f"/.git/info/refs?service={service}",
            headers={"Authorization": f"Basic {user_credentials}"},
        )
        assert rv.status_code == 200

    # without the confirmation requirement the user has access
    user.email_confirmed = False
    db.session.add(user)
    db.session.commit()
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = False
    rv = test_client.get(
        "/.git/info/refs?service=git-upload-pack",
        headers={"Authorization": f"Basic {user_credentials}"},
    )
    assert rv.status_code == 200

    app_with_user.config["GIT_WEB_SERVER"] = False
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_user.config["WRITE_ACCESS"] = "ANONYMOUS"
    app_with_user.config["ATTACHMENT_ACCESS"] = "ANONYMOUS"


def test_git_receive_pack_csrf_remember_cookie(app_with_user):
    import subprocess
    from otterwiki.server import storage
    from otterwiki.remote import GitHttpServer

    app_with_user.config["GIT_WEB_SERVER"] = True
    # configures receive.denyCurrentBranch=updateInstead
    GitHttpServer(storage.path)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=storage.path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(["git", "branch", "probe"], cwd=storage.path, check=True)

    client = app_with_user.test_client()
    rv = client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "remember": "on",
        },
    )
    cookies = rv.headers.getlist("Set-Cookie")
    remember_token = [c for c in cookies if c.startswith("remember_token=")]
    assert len(remember_token) == 1
    # the remember me cookie must not be sent with cross-site requests
    assert "SameSite=Lax" in remember_token[0]

    # simulate a cross-site html form, that sends only the remember me cookie
    attacker = app_with_user.test_client()
    body = f"0066{sha} {'0' * 40} refs/heads/probe0000\r\n"
    rv = attacker.post(
        "/.git/git-receive-pack",
        data=body,
        headers={
            "Cookie": remember_token[0].split(";")[0],
            "Content-Type": "text/plain",
            "Origin": "http://attacker.example",
        },
    )
    assert rv.status_code == 415
    branches = subprocess.run(
        ["git", "branch"],
        cwd=storage.path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "probe" in branches

    rv = attacker.post(
        "/.git/git-upload-pack",
        data="0000",
        headers={
            "Cookie": remember_token[0].split(";")[0],
            "Content-Type": "text/plain",
        },
    )
    assert rv.status_code == 415

    app_with_user.config["GIT_WEB_SERVER"] = False
