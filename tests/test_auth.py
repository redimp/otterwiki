# /usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import pytest
import re
from flask import url_for
from urllib.parse import urlparse


def test_create_app_with_user(app_with_user):
    test_client = app_with_user.test_client()
    result = test_client.get("/")
    assert "<!DOCTYPE html>" in result.data.decode()
    assert "<title>" in result.data.decode()
    assert "</html>" in result.data.decode()


def test_db(app_with_user):
    from otterwiki.auth import SimpleAuth, check_password_hash, db

    # check that table 'user' exists
    from sqlalchemy import inspect

    inspector = inspect(db.engine)
    assert "user" in [str(x) for x in inspector.get_table_names()]

    # query all user
    all_user = SimpleAuth.User.query.all()
    assert len(all_user) == 2

    # query created user
    user = SimpleAuth.User.query.filter_by(email="mail@example.org").first()
    assert user is not None
    assert user.email == "mail@example.org"
    assert user.name == "Test User"
    # check hash
    assert True is check_password_hash(user.password_hash, "password1234")


def test_generate_and_check_hash(create_app):
    from otterwiki.auth import generate_password_hash, check_password_hash

    for password in ["abc123.!äüöß", "aedaiPaesh8ie5Iu", "┳━┳ ヽ(ಠل͜ಠ)ﾉ"]:
        for method in ["scrypt"]:
            hash = generate_password_hash(password, method=method)
            assert True is check_password_hash(hash, password)


def test_check_password_hash_backport(create_app):
    from otterwiki.auth import (
        generate_password_hash,
        check_password_hash_backport,
    )

    # make sure check_password_hash still works sice sha256/sha512 password methods
    # are deprecated and will be removed in Werkzeug 3.0 to not break existing
    # installations
    for passwd, pwhash in [
        (
            "abc123.!äüöß",
            "sha256$AuvUmsdieyFfazrT$c5f6f1efe98ed5590dee4971345e57f54da33f277e1e00e558fdc3749dc1aa4d",
        ),
        (
            "aedaiPaesh8ie5Iu",
            "sha256$sF2obN32d4OkvmLs$cfb90dab3c2250791eaae6f9ece94a8f1eb79d2dc04d535801e15c53ac66305b",
        ),
        (
            "┳━┳ ヽ(ಠل͜ಠ)ﾉ",
            "sha256$OEPGu0fDDZSvlEhZ$6af38560ea7a07d93e66105a02babca6a179f7c96dd1a3c42a7fca77bc2d09be",
        ),
        (
            "abc123.!äüöß",
            "sha512$8hycondShwRbmPT7$8fe00313e3ae05eb788dcd24a7fb577442c3eb31c60bf4a66acb92868187425db0f3e3af07b0e76726930e4012b5b8488d23f28ac16f18a7790c066c94727954",
        ),
        (
            "aedaiPaesh8ie5Iu",
            "sha512$JbDiZmPuzsOuHQLZ$57a18fa3eb3c9f93d0d8e6d5c460e9e14cbcefdb8c36fb7bbb4a24b0f61a8e9674e09172a4ee8dce40de79d64f7fddd8addc46b881f2fbb837be46402198ae14",
        ),
        (
            "┳━┳ ヽ(ಠل͜ಠ)ﾉ",
            "sha512$5aG970kGxIx1lKp0$2f54f96e4e68020c0ba5780b0b882979dd3ce79eabd34b40b4fce8da215ea018dba5c2f71015a0051ad798106f4e5fdbd40c6589ea4e4b260555daf205f9accc",
        ),
        (
            "abc123.!äüöß",
            "scrypt:32768:8:1$jTNi3RiP3DuKPgrX$7d6c11df590d60ac9b96837a43bbd57dbc2bf5958e4ef316dc7214fa87e60849883fc090265bbd2910659c527d51c17815e4f79bff8b3458f6925f1f07905ce7",
        ),
        (
            "aedaiPaesh8ie5Iu",
            "scrypt:32768:8:1$m1S6sWOQ7GK1zDpM$14368587b86036a44835ac6f1775b36e6ad217a7a895c4e41ff3b087bab5222da982a79bae540868b7d01bdf6e952545196bbba8866b3f6d69153abd0cdb46a1",
        ),
        (
            "┳━┳ ヽ(ಠل͜ಠ)ﾉ",
            "scrypt:32768:8:1$R4Tk2yLvwsIXIJqa$f298715f1ae4242014779d45a4fb509f59f49f347708039698023f8a9c7513e3ed68471b6282c2ca5f3d9f56213b404117e0fb5c8f395853ed5acd9ec17f10df",
        ),
    ]:
        assert True is check_password_hash_backport(pwhash, passwd)


def test_minimal_auth(app_with_user):
    # check auth defaults
    assert app_with_user.config.get("AUTH_METHOD") == ""


def login(client):
    return client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
        },
        follow_redirects=True,
    )


def test_login(app_with_user, test_client):
    result = login(test_client)
    html = result.data.decode()
    assert "You logged in successfully." in html


def test_login_fail_without_app(test_client):
    html = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Invalid email address or password." in html


def test_login_fail_wrong_username(app_with_user, test_client):
    html = test_client.post(
        "/-/login",
        data={
            "email": "x@x.x",
            "password": "",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Invalid email address or password." in html


def test_login_fail_wrong_password(app_with_user, test_client):
    html = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "xxx",
        },
        follow_redirects=True,
    ).data.decode()
    assert "Invalid email address or password." in html


def test_logout(app_with_user, test_client):
    result = login(test_client)
    html = test_client.get(
        "/-/logout",
        follow_redirects=True,
    ).data.decode()
    assert "You logged out successfully." in html


def test_login_required(test_client):
    html = test_client.get(
        "/-/settings",
        follow_redirects=True,
    ).data.decode()
    assert "Change Password" not in html
    assert "Please log in to access this page." in html


def test_settins_minimal(app_with_user, test_client):
    result = login(test_client)
    html = test_client.get(
        "/-/settings",
        follow_redirects=True,
    ).data.decode()
    assert "Change Password" in html


#
# test permissions
#
@pytest.fixture
def app_with_permissions(app_with_user, test_client):
    app_with_user.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_user.config["WRITE_ACCESS"] = "ANONYMOUS"
    # create a Home
    html = test_client.post(
        "/Home/save",
        data={
            "content": "There is no place like Home.",
            "commit": "Home: initial test commit.",
        },
        follow_redirects=True,
    ).data.decode()
    html = test_client.get("/Home").data.decode()
    assert "There is no place like Home." in html
    # update permissions
    app_with_user.config["READ_ACCESS"] = "REGISTERED"
    # and fetch again
    html = test_client.get("/Home").data.decode()
    assert "There is no place like Home." not in html

    with app_with_user.test_request_context() as ctx:
        yield app_with_user


def test_page_view_permissions(app_with_permissions, test_client):
    fun = "view"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun, path="Home"))
    assert "There is no place like Home." in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for(fun, path="Home"), follow_redirects=True)
    assert "There is no place like Home." not in rv.data.decode()
    # check for the toast
    assert "lack the permissions to access" in rv.data.decode()
    # check for the login form
    assert url_for("login") in rv.data.decode()
    assert 'name="password"' in rv.data.decode()
    assert rv.status_code == 200
    login(test_client)
    rv = test_client.get(url_for(fun, path="Home"))
    assert "There is no place like Home." in rv.data.decode()
    assert rv.status_code == 200


def test_page_view_login_next_redirect(app_with_permissions, test_client):
    # READ_ACCESS=REGISTERED: anonymous request to a page must redirect to
    # login with a ?next= pointing back to that page, and logging in must
    # forward the user back there.
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for("view", path="Home"))
    assert rv.status_code == 302
    assert "/-/login" in rv.location
    assert "next=" in rv.location
    assert "Home" in rv.location
    # login with the next parameter as the login form would submit it
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "/Home",
        },
    )
    assert rv.status_code == 302
    assert rv.location.endswith("/Home")
    # rejects external next as open-redirect protection
    rv = test_client.get("/-/logout", follow_redirects=True)
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "//evil.example.com/",
        },
    )
    assert rv.status_code == 302
    # redirect stays local (relative path to the index), never to the external host
    parsed = urlparse(rv.location)
    assert parsed.netloc in ("", "localhost")
    assert "evil.example.com" not in rv.location


def test_page_blame_permissions(app_with_permissions, test_client):
    fun = "blame"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 200
    assert "There is no place like Home." in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 302
    assert "/-/login" in rv.location
    login(test_client)
    rv = test_client.get(url_for(fun, path="Home"))
    assert "There is no place like Home." in rv.data.decode()


def test_page_history_permissions(app_with_permissions, test_client):
    fun = "history"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 200
    assert "initial test commit" in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 302
    assert "/-/login" in rv.location
    login(test_client)
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 200
    assert "initial test commit" in rv.data.decode()


def test_page_index_permissions(app_with_permissions, test_client):
    fun = "pageindex"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun))
    assert rv.status_code == 200
    assert "Page Index" in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for(fun))
    assert rv.status_code == 302
    assert "/-/login" in rv.location
    login(test_client)
    rv = test_client.get(url_for(fun))
    assert rv.status_code == 200
    assert "Page Index" in rv.data.decode()


def test_page_changelog_permissions(app_with_permissions, test_client):
    fun = "changelog"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 200
    assert "initial test commit" in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 302
    assert "/-/login" in rv.location
    login(test_client)
    rv = test_client.get(url_for(fun, path="Home"))
    assert rv.status_code == 200
    assert "initial test commit" in rv.data.decode()


def test_page_edit_permissions(app_with_permissions, test_client):
    # update permissions
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["WRITE_ACCESS"] = "ANONYMOUS"
    # helper
    pagename = "RandomEdit"
    # try to edit anonymous
    rv = test_client.get(url_for("edit", path=pagename))
    assert rv.status_code == 200
    html = rv.data.decode()
    # check that there is an editor in the html
    assert "<textarea" in html
    # update permissions
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    app_with_permissions.config["WRITE_ACCESS"] = "REGISTERED"
    # try edit
    rv = test_client.get(url_for("edit", path=pagename))
    html = rv.data.decode()
    # check that there is an editor in the html
    assert rv.status_code == 403
    assert "<textarea" not in html
    # login
    login(test_client)
    # try edit
    rv = test_client.get(url_for("edit", path=pagename))
    html = rv.data.decode()
    assert rv.status_code == 200
    assert "<textarea" in html


def test_page_save_permissions(app_with_permissions, test_client):
    # update permissions
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["WRITE_ACCESS"] = "ANONYMOUS"
    # helper
    pagename = "RandomSaveTest"
    content = "Random Content"
    # try to edit anonymous
    rv = test_client.post(
        url_for("save", path=pagename),
        data={
            "content": content,
            "commit": "Home: initial test commit.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert content in rv.data.decode()
    # change permissions
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    app_with_permissions.config["WRITE_ACCESS"] = "REGISTERED"
    # try to edit anonymous (and fail)
    rv = test_client.post(
        url_for("save", path=pagename),
        data={
            "content": content,
            "commit": "Home: initial test commit.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 403
    # try to create (and fail)
    rv = test_client.post("/-/create", data={"pagename": "example"})
    assert rv.status_code == 403


def test_page_revert_permissions(app_with_permissions, test_client):
    # update permissions
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["WRITE_ACCESS"] = "ANONYMOUS"
    # helper
    pagename = "Random Revert Test 0"
    old_content = "Random Content 0"
    # try to edit anonymous
    rv = test_client.post(
        url_for("save", path=pagename),
        data={
            "content": old_content,
            "commit": "initial test commit.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert old_content in rv.data.decode()
    # test view
    html = test_client.get("/{}/view".format(pagename)).data.decode()
    assert old_content in html
    # update content
    content = "Random Content 1"
    rv = test_client.post(
        url_for("save", path=pagename),
        data={
            "content": content,
            "commit": "updated content.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert content in rv.data.decode()

    # find revision
    rv = test_client.get("/{}/history".format(pagename))
    html = rv.data.decode()
    revisions = re.findall(
        r"class=\"btn revision-small\">([A-z0-9]+)</a>", html
    )
    assert len(revisions) == 2
    latest_revision = revisions[0]

    # change permissions
    app_with_permissions.config["READ_ACCESS"] = "REGISTERED"
    app_with_permissions.config["WRITE_ACCESS"] = "REGISTERED"

    # try to revert non existing commit
    rv = test_client.get("/-/revert/{}".format(0000000))
    assert rv.status_code == 403

    # try revert form
    rv = test_client.get("/-/revert/{}".format(latest_revision))
    assert rv.status_code == 403
    # try to revert latest commit
    rv = test_client.post("/-/revert/{}".format(latest_revision))
    assert rv.status_code == 403

    # change permissions again
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["WRITE_ACCESS"] = "ANONYMOUS"

    # check revert form
    rv = test_client.get("/-/revert/{}".format(latest_revision))
    html = rv.data.decode()
    assert rv.status_code == 200
    assert "Revert commit [{}]".format(latest_revision) in html

    # try to revert latest commit
    rv = test_client.post(
        "/-/revert/{}".format(latest_revision), follow_redirects=True
    )
    assert rv.status_code == 200

    # check if content changed
    html = test_client.get("/{}/view".format(pagename)).data.decode()
    assert old_content in html


def test_permissions_per_user(app_with_permissions, test_client):
    fun = "view"
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    rv = test_client.get(url_for(fun, path="Home"))
    assert "There is no place like Home." in rv.data.decode()
    app_with_permissions.config["READ_ACCESS"] = "ADMIN"
    app_with_permissions.config["WRITE_ACCESS"] = "ADMIN"
    app_with_permissions.config["ATTACHMENT_ACCESS"] = "ADMIN"
    rv = test_client.get(url_for(fun, path="Home"), follow_redirects=True)
    assert "There is no place like Home." not in rv.data.decode()
    # check for the toast
    assert "lack the permissions to access" in rv.data.decode()

    rv = test_client.post(
        "/-/login",
        data={
            "email": "another@user.org",
            "password": "password4567",
        },
        follow_redirects=True,
    )

    assert "You logged in successfully" in rv.data.decode()
    assert "You are logged in but lack READ permissions." in rv.data.decode()
    assert "There is no place like Home." not in rv.data.decode()
    # grant the user read_access
    from otterwiki.auth import SimpleAuth, db

    user = SimpleAuth.User.query.filter_by(email="another@user.org").first()
    assert user is not None
    user.allow_read = True
    db.session.add(user)
    db.session.commit()
    # check if the read_access works
    rv = test_client.get(url_for(fun, path="Home"), follow_redirects=True)
    assert "There is no place like Home." in rv.data.decode()
    # try to save
    rv = test_client.post(
        url_for("save", path="SaveTest"),
        data={
            "content": "Another save test",
            "commit": "test commit.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 403
    user = SimpleAuth.User.query.filter_by(email="another@user.org").first()
    assert user is not None
    user.allow_write = True
    db.session.add(user)
    db.session.commit()
    # try to save
    rv = test_client.post(
        url_for("save", path="SaveTest"),
        data={
            "content": "Another save test",
            "commit": "test commit.",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    # restore permissions
    app_with_permissions.config["READ_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["WRITE_ACCESS"] = "ANONYMOUS"
    app_with_permissions.config["ATTACHMENT_ACCESS"] = "ANONYMOUS"


#
# lost_password
#
def test_lost_password_form(test_client):
    rv = test_client.get("/-/lost_password")
    assert rv.status_code == 200


def test_lost_password_mail(app_with_user, test_client, req_ctx):
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    # record outbox
    with app_with_user.test_mail.record_messages() as outbox:
        assert len(outbox) == 0
        rv = test_client.post(
            "/-/lost_password",
            data={
                "email": "mail@example.org",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert len(outbox) == 1
        assert "Password Recovery" in outbox[0].subject
        assert "/-/recover_password/" in outbox[0].body
        assert "mail@example.org" in outbox[0].recipients
        # find token
        m = re.search(
            r"\/-\/recover_password\/(\S+)", outbox[0].body, flags=re.MULTILINE
        )
        assert m is not None
        token = m.group(1)
        assert len(token) > 0
        # test token
        rv = test_client.get(
            f"/-/recover_password/{token}",
            follow_redirects=True,
        )
        assert "please update your password." in rv.data.decode()


def test_lost_password_form_address(app_with_user, test_client):
    rv = test_client.post(
        "/-/lost_password",
        data={
            "email": "invalidmail@",
        },
        follow_redirects=True,
    )
    assert "This email address is invalid." in rv.data.decode()
    rv = test_client.post(
        "/-/lost_password",
        data={
            "email": "nonexistent@email.address",
        },
        follow_redirects=True,
    )
    assert (
        "If this email is registered, you will receive a password reset link."
        in rv.data.decode()
    )


def test_lost_password_invalid_token(app_with_user, test_client):
    rv = test_client.get(
        "/-/recover_password/invalidtoken",
        follow_redirects=True,
    )
    assert "Invalid token." in rv.data.decode()

    from otterwiki.helper import serialize

    # generate token
    token = serialize(
        {"email": "nonexistent@email.address", "ls": ""},
        salt="lost-password-email",
    )
    rv = test_client.get(
        f"/-/recover_password/{token}",
        follow_redirects=True,
    )
    assert "Invalid email address." in rv.data.decode()


def test_lost_password_token_reuse(app_with_user, test_client, req_ctx):
    """Password reset token must be single-use — second use is rejected."""
    app_with_user.test_mail.state.suppress = True
    with app_with_user.test_mail.record_messages() as outbox:
        # Step 1: Request password reset
        rv = test_client.post(
            "/-/lost_password",
            data={"email": "mail@example.org"},
            follow_redirects=True,
        )
        assert len(outbox) == 1
        # Extract token from email
        m = re.search(
            r"\/-\/recover_password\/(\S+)", outbox[0].body, flags=re.MULTILINE
        )
        assert m is not None
        token = m.group(1)

        # Step 2: First use — should succeed (logs in, redirects to settings)
        rv = test_client.get(
            f"/-/recover_password/{token}",
            follow_redirects=True,
        )
        assert "please update your password." in rv.data.decode()

        # Log out so we can test the token again
        test_client.get("/-/logout")

        # Step 3: Second use of same token — should be rejected
        rv = test_client.get(
            f"/-/recover_password/{token}",
            follow_redirects=True,
        )
        result = rv.data.decode()
        # Token must be rejected — should NOT see the success message
        assert "please update your password." not in result
        # Should see an error/rejection message
        assert (
            "Invalid" in result
            or "expired" in result
            or "already used" in result
        )


#
# register
#
def test_register_and_login(app_with_user, test_client, req_ctx):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = False
    app_with_user.config["AUTO_APPROVAL"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    email = "mail2@example.org"
    password = "1234567890"

    rv = test_client.post(
        "/-/register",
        data={
            "email": email,
            "name": "Example User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # test login with new account
    rv = test_client.post(
        "/-/login",
        data={
            "email": email,
            "password": password,
        },
        follow_redirects=True,
    )
    html = rv.data.decode()
    assert "You logged in successfully." in html


def test_register_and_confirm(app_with_user, test_client, req_ctx):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    # record outbox
    with app_with_user.test_mail.record_messages() as outbox:
        email = "mail3@example.org"
        password = "1234567890"
        assert len(outbox) == 0
        rv = test_client.post(
            "/-/register",
            data={
                "email": email,
                "name": "Example User",
                "password1": password,
                "password2": password,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # check if account is unconfirmed
        rv = test_client.post(
            "/-/login",
            data={
                "email": email,
                "password": password,
            },
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "You logged in successfully." not in html

        # check mail
        assert len(outbox) == 1
        assert "confirm" in outbox[0].subject.lower()
        assert "/-/confirm_email/" in outbox[0].body
        assert email in outbox[0].recipients
        # find token
        token = re.findall("confirm_email/(.*)", outbox[0].body)[0]
        # check if confirm token works
        rv = test_client.get(
            "/-/confirm_email/{}".format(token),
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert (
            "Your email address has been confirmed. You can log in now."
            in rv.data.decode()
        )
        # check if account is confirmed now
        rv = test_client.post(
            "/-/login",
            data={
                "email": email,
                "password": password,
            },
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "You logged in successfully." in html


def test_register_and_confirm_notify_admins(
    app_with_user, test_client, req_ctx
):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    app_with_user.config["NOTIFY_ADMINS_ON_REGISTER"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    # record outbox
    with app_with_user.test_mail.record_messages() as outbox:
        email = "mail3@example.org"
        password = "1234567890"
        rv = test_client.post(
            "/-/register",
            data={
                "email": email,
                "name": "Example User",
                "password1": password,
                "password2": password,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        # only the confirmation mail, no admin notification yet
        assert len(outbox) == 1
        assert "confirm" in outbox[0].subject.lower()
        token = re.findall("confirm_email/(.*)", outbox[0].body)[0]
        # confirm the email address
        rv = test_client.get(
            "/-/confirm_email/{}".format(token),
            follow_redirects=True,
        )
        assert rv.status_code == 200
        # exactly one admin notification
        assert len(outbox) == 2
        assert "New Account Registration" in outbox[1].subject
        assert "mail@example.org" in outbox[1].recipients
        assert email in outbox[1].body
        # confirming again must not notify the admins again
        rv = test_client.get(
            "/-/confirm_email/{}".format(token),
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert len(outbox) == 2


def test_request_confirmation_link_no_email_enumeration(
    app_with_user, test_client
):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    with app_with_user.test_mail.record_messages() as outbox:
        responses = {}
        # unknown email and already confirmed email
        for email in ["nobody@example.org", "another@user.org"]:
            rv = test_client.get(f"/-/request_confirmation_link/{email}")
            assert rv.status_code == 302
            assert rv.headers["Location"].endswith("/-/login")
            rv = test_client.get("/-/login")
            responses[email] = rv.data.decode()
        # no mail has been sent
        assert len(outbox) == 0
        # the responses do not differ
        assert responses["nobody@example.org"] == responses["another@user.org"]
        assert "nobody@example.org" not in responses["nobody@example.org"]


def test_request_confirmation_link_unconfirmed(
    app_with_user, test_client, req_ctx
):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    with app_with_user.test_mail.record_messages() as outbox:
        email = "mail3@example.org"
        password = "1234567890"
        rv = test_client.post(
            "/-/register",
            data={
                "email": email,
                "name": "Example User",
                "password1": password,
                "password2": password,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert len(outbox) == 1
        # request a new confirmation link
        rv = test_client.get(f"/-/request_confirmation_link/{email}")
        assert rv.status_code == 302
        assert len(outbox) == 2
        assert "/-/confirm_email/" in outbox[1].body
        assert email in outbox[1].recipients


def test_register_notify_admins(app_with_user, test_client, req_ctx):
    app_with_user.config["EMAIL_NEEDS_CONFIRMATION"] = False
    app_with_user.config["NOTIFY_ADMINS_ON_REGISTER"] = True
    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    # record outbox
    with app_with_user.test_mail.record_messages() as outbox:
        email = "mail3@example.org"
        password = "1234567890"
        rv = test_client.post(
            "/-/register",
            data={
                "email": email,
                "name": "Example User",
                "password1": password,
                "password2": password,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        # exactly one admin notification
        assert len(outbox) == 1
        assert "New Account Registration" in outbox[0].subject
        assert "mail@example.org" in outbox[0].recipients
        assert email in outbox[0].body


def test_register_errors(app_with_user, test_client, req_ctx):
    # test invalid mail
    rv = test_client.post(
        "/-/register",
        data={
            "email": "john",
            "name": "",
            "password1": "",
            "password2": "",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "email address is invalid" in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()
    # test existing email
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.org",
            "name": "",
            "password1": "",
            "password2": "",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "already registered" in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()
    # invalid name
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.com",
            "name": "Click for discount drugs: http://example.com/uri",
            "password1": "",
            "password2": "",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert (
        "name can only contain letters, spaces, hyphens, apostrophes, and periods"
        in rv.data.decode()
    )
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()
    # empty name
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.com",
            "name": "",
            "password1": "",
            "password2": "",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "enter your name" in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()
    # passwords not match
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.com",
            "name": "John Doe",
            "password1": "123456789",
            "password2": "12345678",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "passwords do not match" in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()

    # password not long enough (default)
    pw = "x" * (app_with_user.config["PASSWORD_MIN_LENGTH"] - 1)
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.com",
            "name": "John Doe",
            "password1": pw,
            "password2": pw,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "password must be at least" in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()

    # password not long enough (nondefault)
    app_with_user.config["PASSWORD_MIN_LENGTH"] = 10
    pw = "x" * (app_with_user.config["PASSWORD_MIN_LENGTH"] - 1)
    rv = test_client.post(
        "/-/register",
        data={
            "email": "mail@example.com",
            "name": "John Doe",
            "password1": pw,
            "password2": pw,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert "password must be at least" in rv.data.decode()
    assert "password must be at least 8" not in rv.data.decode()
    assert "account has been created" not in rv.data.decode()
    assert "account is waiting for approval" not in rv.data.decode()


def test_user_with_empty_password_issues_204_205(app_with_user, test_client):
    from otterwiki.auth import SimpleAuth, db
    from datetime import datetime

    email = "empty@example.org"

    # create a user with empty password field
    user = SimpleAuth.User(  # pyright: ignore
        name="Test User E",  # pyright: ignore
        email=email,  # pyright: ignore
        password_hash=None,  # pyright: ignore
        first_seen=datetime.now(),  # pyright: ignore
        last_seen=datetime.now(),  # pyright: ignore
        is_admin=False,  # pyright: ignore
    )
    db.session.add(user)
    db.session.commit()

    rv = test_client.post(
        "/-/login",
        data={
            "email": email,
            "password": "",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # workaround since MAIL_SUPPRESS_SEND doesn't work as expected
    app_with_user.test_mail.state.suppress = True
    # record outbox
    with app_with_user.test_mail.record_messages() as outbox:
        assert len(outbox) == 0
        rv = test_client.post(
            "/-/lost_password",
            data={
                "email": email,
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200
        assert len(outbox) == 1
        assert "Password Recovery" in outbox[0].subject
        assert "/-/recover_password/" in outbox[0].body
        assert email in outbox[0].recipients
        # find token
        m = re.search(
            r"\/-\/recover_password\/(\S+)", outbox[0].body, flags=re.MULTILINE
        )
        assert m is not None
        token = m.group(1)
        assert len(token) > 0
        # test token
        rv = test_client.get(
            f"/-/recover_password/{token}",
            follow_redirects=True,
        )
        assert "please update your password." in rv.data.decode()


def test_register_first_user(create_app, test_client, req_ctx):
    """
    This test verifies that the first user that is registered becomes admin.
    """
    from otterwiki.auth import SimpleAuth, db

    first_email = "admin@example.com"
    second_email = "random@example.com"
    password = "password1234"

    db.session.query(SimpleAuth.User).delete()
    # check users to make sure we start from scratch
    assert len(SimpleAuth.User.query.all()) == 0
    create_app.config["ADMIN_USER_EMAIL"] = ""

    # Register random_email
    rv = test_client.post(
        "/-/register",
        data={
            "email": first_email,
            "name": "Admin User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    # Register admin email
    rv = test_client.post(
        "/-/register",
        data={
            "email": second_email,
            "name": "Random User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    admin_user = SimpleAuth.User.query.filter_by(email=first_email).first()
    assert admin_user
    assert admin_user.is_admin is True
    random_user = SimpleAuth.User.query.filter_by(email=second_email).first()
    assert random_user
    assert random_user.is_admin is False
    # clean up
    db.session.query(SimpleAuth.User).delete()
    create_app.config["ADMIN_USER_EMAIL"] = ""


def test_register_first_admin_user_email(create_app, test_client, req_ctx):
    """
    This test verifies that with ADMIN_USER_EMAIL configured only user with
    this email gets admin permissions
    """
    from otterwiki.auth import SimpleAuth, db

    admin_email = "admin@example.com"
    random_email = "random@example.com"
    password = "password1234"

    db.session.query(SimpleAuth.User).delete()
    # check users to make sure we start from scratch
    assert len(SimpleAuth.User.query.all()) == 0
    create_app.config["ADMIN_USER_EMAIL"] = admin_email

    # Register random_email
    rv = test_client.post(
        "/-/register",
        data={
            "email": random_email,
            "name": "Random User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    # Register admin email
    rv = test_client.post(
        "/-/register",
        data={
            "email": admin_email,
            "name": "Admin User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    admin_user = SimpleAuth.User.query.filter_by(email=admin_email).first()
    assert admin_user
    assert admin_user.is_admin is True
    random_user = SimpleAuth.User.query.filter_by(email=random_email).first()
    assert random_user
    assert random_user.is_admin is False
    # clean up
    db.session.query(SimpleAuth.User).delete()
    create_app.config["ADMIN_USER_EMAIL"] = ""


def test_register_first_admin_user_email_disabled(
    create_app, test_client, req_ctx
):
    """
    This test verifies that even with ADMIN_USER_EMAIL configured
    a user with this email does not get admin acccess if another admin is already registered.
    This prevents edge cases where old admin users have been deleted and the config is forgotten.
    """
    from otterwiki.auth import SimpleAuth, db

    admin_email = "admin@example.com"
    random_email = "random@example.com"
    password = "password1234"

    db.session.query(SimpleAuth.User).delete()
    # check users to make sure we start from scratch
    assert len(SimpleAuth.User.query.all()) == 0

    create_app.config["ADMIN_USER_EMAIL"] = ""
    # Register random_email
    rv = test_client.post(
        "/-/register",
        data={
            "email": random_email,
            "name": "Random User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    # enable ADMIN_USER_EMAIL, must have no effect since random_email already is admin
    create_app.config["ADMIN_USER_EMAIL"] = admin_email
    # Register admin email
    rv = test_client.post(
        "/-/register",
        data={
            "email": admin_email,
            "name": "Admin User",
            "password1": password,
            "password2": password,
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200

    admin_user = SimpleAuth.User.query.filter_by(email=admin_email).first()
    assert admin_user
    assert admin_user.is_admin is False
    random_user = SimpleAuth.User.query.filter_by(email=random_email).first()
    assert random_user
    assert random_user.is_admin is True
    # clean up
    db.session.query(SimpleAuth.User).delete()
    create_app.config["ADMIN_USER_EMAIL"] = ""


def test_login_redirect_next_parameter(app_with_user):
    """Test that unauthenticated users are redirected to login with ?next="""
    test_client = app_with_user.test_client()
    # access a @login_required page without being logged in
    rv = test_client.get("/-/settings", follow_redirects=False)
    assert rv.status_code == 302
    location = rv.headers["Location"]
    assert "/-/login" in location
    assert "next=" in location
    assert "%2F-%2Fsettings" in location or "/-/settings" in location


def test_login_next_shown_in_form(app_with_user):
    """Test that the login form includes the next parameter."""
    test_client = app_with_user.test_client()
    rv = test_client.get("/-/login?next=%2F-%2Fsettings")
    assert rv.status_code == 200
    html = rv.data.decode()
    # the next value should be present in a hidden form field
    assert "/-/settings" in html


def test_login_redirects_to_next_after_login(app_with_user):
    """Test that after login the user is redirected to the next page."""
    test_client = app_with_user.test_client()
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "/-/settings",
        },
        follow_redirects=False,
    )
    assert rv.status_code == 302
    location = rv.headers["Location"]
    assert "/-/settings" in location


def test_login_next_ignores_external_url(app_with_user):
    """Test that external URLs in next are ignored (open redirect protection)."""
    test_client = app_with_user.test_client()
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "http://evil.example.com/steal",
        },
        follow_redirects=False,
    )
    assert rv.status_code == 302
    location = rv.headers["Location"]
    # must not redirect to the external URL
    parsed = urlparse(location)
    assert parsed.netloc in ("", "localhost")
    assert "evil.example.com" not in location


def test_login_next_whitespace_bypass(app_with_user):
    """Test that control-character bypasses like /\\t//evil.com are neutralised.

    Browsers may strip control characters (tab, newline, carriage return)
    from URLs, turning /\\t//evil.com into //evil.com (a protocol-relative
    external redirect). Backslash variants like /\\evil.com are also rejected
    because browsers normalise the backslash to a forward slash, turning them
    into protocol-relative //evil.com redirects too.
    """
    test_client = app_with_user.test_client()
    for malicious_next in [
        "/\t//evil.com",
        "/\n//evil.com",
        "/\r//evil.com",
        "//evil.com",
        "/\\evil.com",
        "/\\/evil.com",
        "/\t/\\evil.com",
    ]:
        rv = test_client.get("/-/logout", follow_redirects=True)
        rv = test_client.post(
            "/-/login",
            data={
                "email": "mail@example.org",
                "password": "password1234",
                "next": malicious_next,
            },
            follow_redirects=False,
        )
        assert (
            rv.status_code == 302
        ), f"expected 302 for next={repr(malicious_next)}"
        location = rv.headers["Location"]
        parsed = urlparse(location)
        assert parsed.netloc in ("", "localhost"), (
            f"redirect netloc should be local for next={repr(malicious_next)}, "
            f"got {parsed.netloc!r}"
        )
        assert "evil.com" not in location, (
            f"redirect must not target evil.com for next={repr(malicious_next)}, "
            f"got {location!r}"
        )


def test_login_next_redirect_is_relative(app_with_user):
    """Regression test for #517.

    The login redirect must be a relative path so the browser resolves it
    against the host and port the request was made to. Prepending an absolute
    host URL broke logins behind a reverse proxy or on a non-standard port
    (e.g. the user ended up on localhost:80 instead of localhost:9091).
    """
    test_client = app_with_user.test_client()
    for next_page in ["/Home", "/-/settings", ""]:
        rv = test_client.get("/-/logout", follow_redirects=True)
        rv = test_client.post(
            "/-/login",
            data={
                "email": "mail@example.org",
                "password": "password1234",
                "next": next_page,
            },
            follow_redirects=False,
        )
        assert rv.status_code == 302
        location = rv.headers["Location"]
        # the Location header must be a relative path, not an absolute URL with
        # a hardcoded scheme/host
        parsed = urlparse(location)
        assert (
            parsed.scheme == ""
        ), f"redirect must be relative, got {location!r}"
        assert (
            parsed.netloc == ""
        ), f"redirect must be relative, got {location!r}"
        assert location.startswith("/")


def test_login_next_empty_redirects_to_index(app_with_user):
    """Test that an empty next value redirects to the index."""
    test_client = app_with_user.test_client()
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "",
        },
        follow_redirects=False,
    )
    assert rv.status_code == 302
    location = rv.headers["Location"]
    assert location.endswith("/")


def test_login_next_preserved_on_failed_login(app_with_user):
    """Test that the next parameter is preserved when login fails."""
    test_client = app_with_user.test_client()
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "wrongpassword",
            "next": "/-/settings",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "/-/settings" in html
    assert "Invalid email address or password." in html


def test_login_next_full_flow(app_with_user):
    """Test the full flow: access protected page -> login -> redirected back."""
    test_client = app_with_user.test_client()
    # step 1: access protected page, get redirected to login
    rv = test_client.get("/-/settings", follow_redirects=False)
    assert rv.status_code == 302
    login_url = rv.headers["Location"]
    assert "/-/login" in login_url

    # step 2: follow redirect to login page
    rv = test_client.get(login_url)
    assert rv.status_code == 200
    html = rv.data.decode()
    assert "/-/settings" in html

    # step 3: submit login with next parameter
    rv = test_client.post(
        "/-/login",
        data={
            "email": "mail@example.org",
            "password": "password1234",
            "next": "/-/settings",
        },
        follow_redirects=False,
    )
    assert rv.status_code == 302
    assert "/-/settings" in rv.headers["Location"]

    # step 4: follow redirect to the original page
    rv = test_client.get(rv.headers["Location"])
    assert rv.status_code == 200


def _add_user_for_reuse(email, password):
    from datetime import datetime
    from otterwiki.auth import SimpleAuth, generate_password_hash, db

    user = SimpleAuth.User(  # pyright: ignore
        name=f"Name {email}",
        email=email,
        password_hash=generate_password_hash(password, method="scrypt"),
        first_seen=datetime.now(),
        last_seen=datetime.now(),
        is_approved=True,
        email_confirmed=True,
        allow_read=True,
    )
    db.session.add(user)
    db.session.commit()
    return user


@pytest.mark.parametrize("remember", [False, True])
def test_session_of_deleted_user_with_reused_id(app_with_user, remember):
    from flask import g
    from otterwiki.auth import db, delete_user

    user_a = _add_user_for_reuse("a@example.org", "passwordA1234")
    uid = user_a.id
    client = app_with_user.test_client()
    data = {"email": "a@example.org", "password": "passwordA1234"}
    if remember:
        data["remember"] = "1"
    result = client.post("/-/login", data=data, follow_redirects=True)
    assert "You logged in successfully." in result.data.decode()
    # the admin deletes user a, a new user gets the same id
    delete_user(user_a)
    user_b = _add_user_for_reuse("b@example.org", "passwordB1234")
    assert user_b.id == uid
    # act like a new request: drop cached objects
    db.session.remove()
    g.pop("_login_user", None)
    if remember:
        # only the remember cookie is left
        client.delete_cookie("session")
    result = client.get("/-/settings")
    assert result.status_code == 302
    assert "/-/login" in result.headers["Location"]
    # the password of b stays unchanged
    g.pop("_login_user", None)
    client.post(
        "/-/settings",
        data={
            "password1": "takenover1234",
            "password2": "takenover1234",
        },
    )
    db.session.remove()
    from otterwiki.auth import auth_manager

    assert auth_manager.check_credentials("b@example.org", "passwordB1234")
    assert not auth_manager.check_credentials("b@example.org", "takenover1234")


def test_session_survives_without_user_change(app_with_user):
    from flask import g
    from otterwiki.auth import db

    _add_user_for_reuse("a@example.org", "passwordA1234")
    client = app_with_user.test_client()
    result = client.post(
        "/-/login",
        data={"email": "a@example.org", "password": "passwordA1234"},
        follow_redirects=True,
    )
    assert "You logged in successfully." in result.data.decode()
    db.session.remove()
    g.pop("_login_user", None)
    result = client.get("/-/settings")
    assert result.status_code == 200
    assert "Name a@example.org" in result.data.decode()


def _new_request():
    from flask import g
    from otterwiki.auth import db

    # act like a new request: drop cached objects
    db.session.remove()
    g.pop("_login_user", None)
    g.pop("csrf_token", None)


def _login_client(app, email, password, remember=False):
    client = app.test_client()
    data = {"email": email, "password": password}
    if remember:
        data["remember"] = "1"
    result = client.post("/-/login", data=data, follow_redirects=True)
    assert "You logged in successfully." in result.data.decode()
    _new_request()
    return client


def _change_password_by_user(app, new_password):
    client = _login_client(app, "a@example.org", "passwordA1234")
    result = client.post(
        "/-/settings",
        data={
            "password0": "passwordA1234",
            "password1": new_password,
            "password2": new_password,
        },
        follow_redirects=True,
    )
    assert "Your password was updated successfully." in result.data.decode()


def _change_password_by_admin(app, new_password):
    from otterwiki.auth import SimpleAuth

    uid = SimpleAuth.User.query.filter_by(email="a@example.org").first().id
    client = _login_client(app, "mail@example.org", "password1234")
    result = client.post(
        f"/-/user/{uid}",
        data={
            "name": "Name a@example.org",
            "email": "a@example.org",
            "password1": new_password,
            "password2": new_password,
            "allow_read": "1",
            "is_approved": "1",
            "email_confirmed": "1",
        },
        follow_redirects=True,
    )
    assert "Updated password" in result.data.decode()


def _change_password_by_cli(app, args):
    result = app.test_cli_runner().invoke(
        args=["user", "password", "a@example.org"] + args,
        input="newpassword1234\nnewpassword1234\n",
    )
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize("remember", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        lambda app: _change_password_by_user(app, "newpassword1234"),
        lambda app: _change_password_by_admin(app, "newpassword1234"),
        lambda app: _change_password_by_cli(app, ["-i"]),
        lambda app: _change_password_by_cli(app, ["-g"]),
        lambda app: _change_password_by_cli(app, ["-d"]),
    ],
    ids=["user", "admin", "cli-interactive", "cli-generate", "cli-delete"],
)
def test_session_ends_with_new_password(app_with_user, remember, change):
    from otterwiki.auth import auth_manager

    _add_user_for_reuse("a@example.org", "passwordA1234")
    client = _login_client(
        app_with_user, "a@example.org", "passwordA1234", remember
    )
    change(app_with_user)
    _new_request()
    if remember:
        # only the remember cookie is left
        client.delete_cookie("session")
    result = client.get("/-/settings")
    assert result.status_code == 302
    assert "/-/login" in result.headers["Location"]
    # the old cookie can not set a password
    _new_request()
    client.post(
        "/-/settings",
        data={"password1": "takenover1234", "password2": "takenover1234"},
    )
    _new_request()
    assert not auth_manager.check_credentials("a@example.org", "takenover1234")


@pytest.mark.parametrize("remember", [False, True])
def test_own_session_survives_new_password(app_with_user, remember):
    _add_user_for_reuse("a@example.org", "passwordA1234")
    client = _login_client(
        app_with_user, "a@example.org", "passwordA1234", remember
    )
    result = client.post(
        "/-/settings",
        data={
            "password0": "passwordA1234",
            "password1": "newpassword1234",
            "password2": "newpassword1234",
        },
        follow_redirects=True,
    )
    assert "Your password was updated successfully." in result.data.decode()
    _new_request()
    if remember:
        # the remember cookie has the new token
        client.delete_cookie("session")
    result = client.get("/-/settings")
    assert result.status_code == 200
    assert "Name a@example.org" in result.data.decode()


def test_admin_session_survives_own_new_password(app_with_user):
    from otterwiki.auth import SimpleAuth

    uid = SimpleAuth.User.query.filter_by(email="mail@example.org").first().id
    client = _login_client(app_with_user, "mail@example.org", "password1234")
    result = client.post(
        f"/-/user/{uid}",
        data={
            "name": "Test User",
            "email": "mail@example.org",
            "password1": "newpassword1234",
            "password2": "newpassword1234",
            "is_admin": "1",
        },
        follow_redirects=True,
    )
    assert "Updated password" in result.data.decode()
    _new_request()
    result = client.get("/-/settings")
    assert result.status_code == 200


@pytest.mark.parametrize("current", [None, "", "wrongpassword"])
def test_new_password_needs_current_password(app_with_user, current):
    from otterwiki.auth import auth_manager

    _add_user_for_reuse("a@example.org", "passwordA1234")
    client = _login_client(app_with_user, "a@example.org", "passwordA1234")
    data = {"password1": "newpassword1234", "password2": "newpassword1234"}
    if current is not None:
        data["password0"] = current
    result = client.post("/-/settings", data=data, follow_redirects=True)
    html = result.data.decode()
    assert "The current password is wrong." in html
    assert "Your password was updated successfully." not in html
    _new_request()
    assert auth_manager.check_credentials("a@example.org", "passwordA1234")


def test_new_password_after_recovery_without_current_password(
    app_with_user,
):
    from otterwiki.auth import auth_manager, SimpleAuth

    user = _add_user_for_reuse("a@example.org", "passwordA1234")
    token = SimpleAuth.password_recovery_token(user)
    client = app_with_user.test_client()
    result = client.get(f"/-/recover_password/{token}", follow_redirects=True)
    html = result.data.decode()
    assert "please update your password." in html
    assert 'name="password0"' not in html
    _new_request()
    result = client.post(
        "/-/settings",
        data={"password1": "newpassword1234", "password2": "newpassword1234"},
        follow_redirects=True,
    )
    html = result.data.decode()
    assert "Your password was updated successfully." in html
    # the next change needs the current password again
    assert 'name="password0"' in html
    _new_request()
    assert auth_manager.check_credentials("a@example.org", "newpassword1234")


def test_recovery_token_without_canary_is_refused(app_with_user, test_client):
    from otterwiki.helper import serialize

    token = serialize("another@user.org", salt="lost-password-email")
    result = test_client.get(
        f"/-/recover_password/{token}", follow_redirects=True
    )
    html = result.data.decode()
    assert "Invalid token." in html
    assert "please update your password." not in html


def _legacy_client(app, uid, remember):
    from flask_login.utils import encode_cookie

    client = app.test_client()
    if remember:
        client.set_cookie("remember_token", encode_cookie(str(uid)))
    else:
        with client.session_transaction() as sess:
            sess["_user_id"] = str(uid)
            sess["_fresh"] = True
    return client


@pytest.mark.parametrize("remember", [False, True])
def test_session_without_token_is_refused(app_with_user, remember):
    from datetime import datetime, timedelta, UTC

    user_a = _add_user_for_reuse("a@example.org", "passwordA1234")
    # versions up to 2.29.0 accepted this cookie for an account created
    # before SESSION_TOKEN_SINCE
    app_with_user.config["SESSION_TOKEN_SINCE"] = (
        datetime.now(UTC) + timedelta(seconds=1)
    ).isoformat()
    # a cookie from before 2.29.0 has only the id
    client = _legacy_client(app_with_user, user_a.id, remember)
    _new_request()
    result = client.get("/-/settings")
    assert result.status_code == 302
    assert "/-/login" in result.headers["Location"]
