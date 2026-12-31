#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import hashlib
import hmac
import re
from datetime import datetime
from uuid import uuid4

import flask_login
from flask import (
    redirect,
    request,
    render_template,
    abort,
    session,
)
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash

from otterwiki.helper import (
    url_for,
    toast,
    send_mail,
    serialize,
    deserialize,
    SerializeError,
)
from otterwiki.models import User as UserModel
from otterwiki.server import app, db
from otterwiki.util import is_valid_email, is_valid_name
from otterwiki.util import random_password, empty


def check_password_hash_backport(pwhash, password):
    if not pwhash or not pwhash.strip():
        app.logger.warning(
            "check_password_hash_backport called with empty or None pwhash"
        )
        return False
    # split pwhash to check the method
    triplet = pwhash.split("$", 2)
    if len(triplet) != 3:
        return False
    method, salt, hashval = triplet
    # sha256 is no longer supported by werkzeug>=3.x
    if method in ["sha256", "sha512"]:
        # encode salt and passwd
        salt = salt.encode("utf-8")
        password = password.encode("utf-8")
        return hmac.compare_digest(
            hmac.new(salt, password, method).hexdigest(), hashval
        )
    return check_password_hash(pwhash, password)


class SimpleAuth:
    class User(UserMixin, UserModel):
        def get_id(self):
            # bind the session to the account, not only to the id,
            # since the database may give a deleted id to a new user
            return f"{self.id}:{SimpleAuth.session_token(self)}"

    @staticmethod
    def session_token(user):
        # a new email address or a new password ends all sessions
        key = str(app.config.get("SECRET_KEY", "")).encode("utf-8")
        msg = "{}\0{}".format(user.email or "", user.password_hash or "")
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest()[
            :16
        ]

    @staticmethod
    def renew_session(user):
        # give the current session the new token after a change of the
        # email address or the password, keep the remember me cookie
        remember_cookie = app.config.get(
            "REMEMBER_COOKIE_NAME", "remember_token"
        )
        login_user(user, remember=remember_cookie in request.cookies)

    @staticmethod
    def password_recovery_token(user):
        # the last_seen canary makes the token single-use
        return serialize(
            {
                'email': user.email,
                'ls': user.last_seen.isoformat() if user.last_seen else '',
            },
            salt="lost-password-email",
        )

    def user_loader(self, id):
        uid, sep, token = str(id).partition(":")
        if not uid.isdigit():
            return None
        user = self.User.query.filter_by(id=int(uid)).first()
        if user is None:
            return None
        # a cookie without the session token can not end with a new
        # password, so it is not accepted
        if not sep or not hmac.compare_digest(self.session_token(user), token):
            return None
        return user

    def get_all_user(self):
        return self.User.query.order_by(self.User.email).all()

    def get_user(
        self, uid: str | None = None, email: str | None = None
    ) -> User | None:
        if uid is not None:
            return self.User.query.filter_by(id=uid).first()
        if email is not None:
            return self.User.query.filter_by(email=email).first()
        return self.User()

    def update_user(self, user: User) -> User:
        # validation check
        if not user.is_admin:
            # check if any user is admin
            if not True in [u.is_admin for u in self.get_all_user()]:
                # no admin left
                user.is_admin = True
        db.session.add(user)
        db.session.commit()
        return user

    def delete_user(self, user: User):
        db.session.delete(user)
        db.session.commit()

    def get_author(self):
        if not current_user.is_authenticated:
            return ("Anonymous", "")
        return (current_user.name, current_user.email)

    def login_form(
        self,
        email,
        remember=None,
        next=None,
        message=None,
        confirmation_url=None,
    ):
        if next is None:
            next = request.args.get("next")
        # render template
        return render_template(
            "login.html",
            title="Login",
            email=email,
            remember=remember,
            message=message,
            confirmation_url=confirmation_url,
            next=next,
        )

    def handle_logout(self):
        logout_user()
        toast("You logged out successfully.")
        return redirect(url_for("login"))

    def check_credentials(self, email, password):
        user = self.User.query.filter_by(email=email).first()
        if not user:
            return None
        if empty(user.password_hash):
            # log this. it might be intended. if not it's hard to debug.
            app.logger.warning(
                f"User with an empty password hash: {user.email}"
            )
            return None
        if not check_password_hash_backport(user.password_hash, password):
            return None
        return user

    def handle_login(self, email=None, password=None, remember=None):
        if email is not None:
            email = email.lower()
        # query user
        user = self.User.query.filter_by(email=email).first()
        next_page = request.form.get("next")
        user = self.check_credentials(email, password)
        if user is not None:
            if (
                app.config["EMAIL_NEEDS_CONFIRMATION"]
                and not user.is_admin
                and not user.email_confirmed
            ):
                return self.login_form(
                    email=email,
                    remember=remember,
                    message="Your email address has not been confirmed.",
                    confirmation_url=url_for(
                        "request_confirmation_link", email=email
                    ),
                )
            if not user.is_admin and (
                self._user_needs_approvement() and not user.is_approved
            ):
                toast("You are not approved yet.", "warning")
                return redirect(url_for("login"))
            # login
            login_user(user, remember=remember is not None)
            # set next_page
            if next_page:
                # strip control characters that browsers may ignore but that
                # can be used to bypass open-redirect checks (e.g. /\t//evil.com)
                next_page = re.sub(r"[\t\n\r]", "", next_page)
            # only allow redirects to a local path; reject anything that is not
            # a single-slash relative path to prevent open redirects. keep
            # next_page relative so the redirect targets the host the request
            # was made to, even behind a reverse proxy or on a non-standard
            # port. reject protocol-relative ("//evil.com") and absolute
            # ("http://evil.com") urls, as well as backslash variants
            # ("/\evil.com") that browsers normalise to "//evil.com"
            if (
                not next_page
                or not next_page.startswith('/')
                or next_page[1:2] in ('/', '\\')
            ):
                next_page = url_for("index")
            # check if the users password_hash is going to be deprecated
            if user.password_hash.startswith("sha256$"):
                app.logger.warning(
                    f"User has deprecated password hash: {user.email}"
                )
                toast(
                    "Please update your password in Settings. The hashing method used is deprecated.",
                    "warning",
                )
            else:
                toast("You logged in successfully.", "success")
            # update last_seen
            user.last_seen = datetime.now()
            db.session.add(user)
            db.session.commit()
            # redirect
            return redirect(next_page)
        else:
            toast("Invalid email address or password.", "error")

        return self.login_form(email, remember, next=next_page)

    def register_form(self, email=None, name=None):
        if email is not None:
            email = email.lower()
        # render template
        return render_template(
            "register.html",
            title="Register",
            email=email,
            name=name,
        )

    def request_confirmation(self, email):
        if email is not None:
            email = email.lower()
        # check if email exists
        user = self.User.query.filter_by(email=email).first()
        if not user:
            app.logger.warning(
                f"request of confirmation for non existing email: {email}"
            )
            return False
        if user.email_confirmed:
            app.logger.warning(
                f"request of confirmation for confirmed email: {email}"
            )
            return False
        token = serialize(email, salt="confirm-email")
        # generate mail
        subject = "Request confirmation - {} - An Otter Wiki".format(
            app.config["SITE_NAME"]
        )
        text_body = render_template(
            "confirm_email.txt",
            sitename=app.config["SITE_NAME"],
            name=user.name,
            email=email,
            url=url_for("confirm_email", token=token, _external=True),
        )
        # send mail
        send_mail(subject=subject, recipients=[email], text_body=text_body)
        return True

    def handle_request_confirmation(self, email):
        self.request_confirmation(email)
        # do not leak whether email is registered
        toast(
            "If this email is registered and not confirmed, a confirmation link has been sent. Please check your mailbox."
        )
        return redirect(url_for("login"))

    def create_user(self, email, name, password=None):
        if email is not None:
            email = email.lower()
        if password is None:
            # generate random password
            password = random_password()
        # hash password
        hashed_password = generate_password_hash(password, method="scrypt")
        # handle flags
        is_admin = False
        # handle auto approval
        is_approved = app.config["AUTO_APPROVAL"] is True
        # check if user registered with ADMIN_USER_EMAIL
        if not empty(app.config["ADMIN_USER_EMAIL"]):
            if (
                len(self.User.query.filter_by(is_admin=True).all()) < 1
                and email == app.config["ADMIN_USER_EMAIL"]
            ):
                # user is expected to be admin
                is_admin = True
                is_approved = True

            if (
                len(self.User.query.filter_by(is_admin=True).all()) > 0
                and email == app.config["ADMIN_USER_EMAIL"]
            ):
                app.logger.warning(
                    f"Admin registration with {email}==ADMIN_USER_EMAIL skipped: Existing admin account(s) found."
                )
        # if not limit is set by ADMIN_USER_EMAIL first user is admin
        elif len(self.User.query.all()) < 1:
            is_admin = True
            is_approved = True
        # create user object
        user = self.User(  # pyright: ignore
            name=name,
            email=email,
            password_hash=hashed_password,
            first_seen=datetime.now(),
            last_seen=datetime.now(),
            is_admin=is_admin,
            is_approved=is_approved,
        )
        # add to database
        db.session.add(user)
        db.session.commit()
        # log user creation
        app.logger.info(
            "auth: New user registered: {} <{}>".format(name, email)
        )
        if app.config["EMAIL_NEEDS_CONFIRMATION"] and not is_admin:
            if self.request_confirmation(email):
                toast(
                    "A request for confirmation has been sent to {}. Please check your mailbox.".format(
                        email
                    )
                )
        else:
            # notify user
            if user.is_approved:
                toast("Your account has been created. You can log in now.")
            else:
                toast("Your account is waiting for approval.", "warning")
            # notify admins
            if app.config['NOTIFY_ADMINS_ON_REGISTER']:
                self.activated_user_notify_admins(name, email)

    def activated_user_notify_admins(self, name, email):
        # fetch all admin email addresses
        admin_list = self.User.query.filter_by(is_admin=True).all()
        admin_emails = [str(u.email) for u in admin_list]
        text_body = render_template(
            "admin_notification.txt",
            sitename=app.config["SITE_NAME"],
            name=name,
            email=email,
            url=url_for("settings", _external=True),
        )
        subject = "New Account Registration - {} - An Otter Wiki".format(
            app.config["SITE_NAME"]
        )
        send_mail(
            subject=subject, recipients=admin_emails, text_body=text_body
        )

    def _user_needs_approvement(self):
        # check if the user needs to be approved by checking
        # if being REGISTERED is a lower requirement anywhere
        return "REGISTERED" not in [
            app.config[permission].upper()
            for permission in [
                "READ_ACCESS",
                "WRITE_ACCESS",
                "ATTACHMENT_ACCESS",
            ]
        ]

    def user_confirmed_email(self, email):
        user = self.User.query.filter_by(email=email).first()
        if user is None or user.email_confirmed:
            return
        # mark email as confirmed
        user.email_confirmed = True
        db.session.add(user)
        db.session.commit()

        if user.is_approved:
            toast("Your email address has been confirmed. You can log in now.")
        elif self._user_needs_approvement():
            toast("Your account is waiting for approval.", "warning")
        # notify admins
        if app.config['NOTIFY_ADMINS_ON_REGISTER']:
            self.activated_user_notify_admins(user.name, user.email)

    def handle_register(self, email, name, password1, password2):
        # check if email exists
        user = self.User.query.filter_by(email=email).first()
        name_check = is_valid_name(name)
        # check if email is valid
        if not is_valid_email(email):
            toast("This email address is invalid.", "error")
        elif user is not None:
            toast("This email address is already registered.", "error")
        elif name is None or len(name) < 1:
            toast("Please enter your name.", "error")
        elif not name_check[0]:
            toast(f"Error: Your {name_check[1]}", "error")
        elif password1 != password2:
            toast("The passwords do not match.", "error")
        elif (
            password1 is None
            or len(password1) < app.config['PASSWORD_MIN_LENGTH']
        ):
            toast(
                "The password must be at least {} characters long.".format(
                    app.config['PASSWORD_MIN_LENGTH']
                ),
                "error",
            )
        else:
            # register account
            self.create_user(email, name, password=password1)
            # send user back to login
            return redirect(url_for("login"))
        return self.register_form(email=email, name=name)

    def handle_confirmation(self, token):
        try:
            email = deserialize(token, salt="confirm-email", max_age=86400)
        except SerializeError:
            app.logger.warning(
                "auth.handle_confirmation() Invalid token: {}".format(token)
            )
            toast("Invalid token.", "error")
            # redirect
            return redirect(url_for("login"))
        # check if email exists
        user = self.User.query.filter_by(email=email).first()
        if user is None:
            toast("Invalid user or token.", "error")
            return redirect(url_for("login"))
        # mark user as confirmed, notifies the admins
        self.user_confirmed_email(email)
        # log activation
        app.logger.info(
            "auth: New user activated: {} <{}>".format(user.name, user.email)
        )
        # redirect user back to login
        return redirect(url_for("login"))

    def settings_form(self):
        return render_template(
            "settings.html",
            title="Settings",
        )

    def handle_settings(self, form):
        if form.get("name") is not None:
            new_name = form.get("name")
            if len(new_name) < 1:
                toast("Your name must be at least one character.")
            elif not (name_check := is_valid_name(new_name))[0]:
                toast(f"Error: Your {name_check[1]}", "error")
            else:
                # update name
                current_user.name = new_name
                db.session.add(current_user)
                db.session.commit()
                toast("Your name was updated successfully.", "success")
        if not empty(form.get("password1")) or not empty(
            form.get("password2")
        ):
            if (
                current_user.password_hash
                and not session.get("password_recovery")
                and not check_password_hash_backport(
                    current_user.password_hash, form.get("password0") or ""
                )
            ):
                toast("The current password is wrong.", "error")
            elif form.get("password1") != form.get("password2"):
                toast("The passwords do not match.", "error")
            elif (
                len(form.get("password1")) < app.config['PASSWORD_MIN_LENGTH']
            ):
                toast(
                    "The password must be at least {} characters long.".format(
                        app.config['PASSWORD_MIN_LENGTH']
                    ),
                    "error",
                )
            else:
                # update password
                current_user.password_hash = generate_password_hash(
                    form.get("password1"), method="scrypt"
                )
                db.session.add(current_user)
                db.session.commit()
                # all other sessions end with the new password
                self.renew_session(current_user._get_current_object())
                session.pop("password_recovery", None)
                toast("Your password was updated successfully.", "success")

        return redirect(url_for("settings"))

    def lost_password_form(self):
        return render_template(
            "lost_password.html",
            title="Lost password",
        )

    def handle_recover_password(self, email):
        # check if email exists
        user = self.User.query.filter_by(email=email).first()
        # check if email is valid
        if not is_valid_email(email):
            toast("This email address is invalid.", "error")
        elif user is None:
            # do not leak whether email is registered
            toast(
                "If this email is registered, you will receive a password reset link."
            )
        else:
            # recovery process
            token = self.password_recovery_token(user)
            # generate mail
            subject = "Password Recovery - {} - An Otter Wiki".format(
                app.config["SITE_NAME"]
            )
            text_body = render_template(
                "recover_password.txt",
                sitename=app.config["SITE_NAME"],
                name=user.name,
                url=url_for("recover_password", token=token, _external=True),
            )
            # send mail
            send_mail(subject=subject, recipients=[email], text_body=text_body)
            # log recovery attempt
            app.logger.info("auth: Password recovery for: {}".format(email))
            # notify user
            toast(
                "If this email is registered, you will receive a password reset link."
            )
        return self.lost_password_form()

    def handle_recover_password_token(self, token):
        try:
            token_data = deserialize(
                token, salt="lost-password-email", max_age=86400
            )
        except SerializeError:
            app.logger.warning(
                "auth.recover_password_token() Invalid token: {}".format(token)
            )
            toast("Invalid token.", "error")
            return redirect(url_for("login"))
        # tokens without the last_seen canary can be used more than once
        if not isinstance(token_data, dict) or 'email' not in token_data:
            toast("Invalid token.", "error")
            return redirect(url_for("login"))
        email = token_data['email']
        user = self.User.query.filter_by(email=email).first()
        if user is not None:
            # validate the last_seen canary (single-use enforcement)
            expected_ls = user.last_seen.isoformat() if user.last_seen else ''
            if token_data.get('ls') != expected_ls:
                app.logger.warning(
                    f"auth.recover_password_token() expired email={email} last_seen={token_data.get('ls')}"
                )
                toast("Token already used or expired.", "error")
                return redirect(url_for("login"))
            # Invalidate the token by updating last_seen NOW (before login_user)
            user.last_seen = datetime.now()
            db.session.add(user)
            db.session.commit()
            login_user(user, remember=False)
            # allow a new password without the current one
            session["password_recovery"] = True
            app.logger.info(
                "auth: Password recovery successful: {}".format(email)
            )
            toast("Welcome {}, please update your password.".format(user.name))
            return redirect(url_for("settings"))
        else:
            toast("Invalid email address.")
        return self.lost_password_form()

    def has_permission(self, permission, user):
        if user.is_authenticated and user.is_admin:
            return True
        # check page read permission
        if permission.upper() == "READ":
            if app.config["READ_ACCESS"].upper() == "ANONYMOUS":
                return True
            if (
                app.config["READ_ACCESS"].upper() == "REGISTERED"
                and user.is_authenticated
            ):
                return True
            if (
                app.config["READ_ACCESS"].upper() == "APPROVED"
                and user.is_authenticated
                and user.is_approved
            ):
                return True
            if user.is_authenticated and user.is_approved and user.allow_read:
                return True
            # admins have permissions for everything
            if user.is_authenticated and user.is_admin:
                return True
        # check page edit permission
        if permission.upper() == "WRITE":
            # if you are not allowed to read, you are not allowed to write
            if not self.has_permission("READ", user):
                return False
            if app.config["WRITE_ACCESS"].upper() == "ANONYMOUS":
                return True
            if (
                app.config["WRITE_ACCESS"].upper() == "REGISTERED"
                and user.is_authenticated
            ):
                return True
            if (
                app.config["WRITE_ACCESS"].upper() == "APPROVED"
                and user.is_authenticated
                and user.is_approved
            ):
                return True
            if user.is_authenticated and user.is_approved and user.allow_write:
                return True
            # admins have permissions for everything
            if user.is_authenticated and user.is_admin:
                return True
        # check upload permission
        if permission.upper() == "UPLOAD":
            if not self.has_permission("WRITE", user):
                return False
            if app.config["ATTACHMENT_ACCESS"] == "ANONYMOUS":
                return True
            if (
                app.config["ATTACHMENT_ACCESS"] == "REGISTERED"
                and user.is_authenticated
            ):
                return True
            if (
                app.config["ATTACHMENT_ACCESS"] == "APPROVED"
                and user.is_authenticated
                and user.is_approved
            ):
                return True
            if (
                user.is_authenticated
                and user.is_approved
                and user.allow_upload
            ):
                return True
            # admins have permissions for everything
            if user.is_authenticated and user.is_admin:
                return True
        if permission.upper() == "ADMIN":
            if user.is_anonymous:
                return False
            return True == user.is_admin

        return False

    def supported_features(self):
        return {'passwords': True, 'editing': True, 'logout': True}


class ProxyHeaderAuth:
    def __init__(
        self,
        username_header: str,
        email_header: str,
        roles_header: str,
        read_roles: str,
        write_roles: str,
        upload_roles: str,
        admin_roles: str,
    ):
        self._username_header = username_header
        self._email_header = email_header
        self._roles_header = roles_header
        self._role_map = {
            'READ': self._parse_roles(read_roles),
            'WRITE': self._parse_roles(write_roles),
            'UPLOAD': self._parse_roles(upload_roles),
            'ADMIN': self._parse_roles(admin_roles),
        }

    @staticmethod
    def _parse_roles(roles_str):
        return {
            r.strip().upper()
            for r in re.split(r'[,\s]+', roles_str)
            if r.strip()
        }

    def _map_roles_to_permissions(self, header_roles):
        header_roles = set(header_roles)
        return {
            permission
            for permission, allowed_roles in self._role_map.items()
            if header_roles & allowed_roles
        }

    class User(UserMixin):
        def __init__(self, name, email, permissions):
            self.name = name
            self.email = email
            self.is_approved = True
            self.allow_read = permissions and 'READ' in permissions
            self.allow_write = permissions and 'WRITE' in permissions
            self.allow_upload = permissions and 'UPLOAD' in permissions
            self.is_admin = permissions and 'ADMIN' in permissions
            self.permissions = permissions

        def __repr__(self):
            return f"<User '{self.name} <{self.email}>' a:{self.is_admin}>"

    def supported_features(self):
        return {'passwords': False, 'editing': False, 'logout': False}

    # called on every page load
    def request_loader(self, req):
        if self._username_header not in req.headers:
            app.logger.error(f"Missing header: {self._username_header}")
            return None
        if self._email_header not in req.headers:
            app.logger.error(f"Missing header: {self._email_header}")
            return None
        if self._roles_header in req.headers:
            roles = self._parse_roles(req.headers[self._roles_header])
        else:
            app.logger.warning(f"Missing header: {self._roles_header}")
            roles = set()
        name = req.headers.get(self._username_header, "")
        email = req.headers.get(self._email_header, "")

        if empty(email):
            app.logger.error(f"email header '{self._email_header}' is empty")
            return None
        elif empty(name):
            app.logger.warning(
                f"name header '{self._username_header}' is empty"
            )
            # default to email as username if no username is set
            name = email

        # resolve the roles from the roles header into the
        # internal permission flags (READ/WRITE/UPLOAD/ADMIN)
        permissions = self._map_roles_to_permissions(roles)

        return self.User(
            name=name,
            email=email,
            permissions=permissions,
        )

    # we can use the same implementation as above
    def get_author(self):
        if not current_user.is_authenticated:
            return ("Anonymous", "")
        return (current_user.name, current_user.email)

    # user will be directed to login form first, we should redirect them to handle_login automatically (just a POST to /-/login)
    def login_form(self, *args, **kwargs):
        if current_user.is_authenticated and self.has_permission(
            'READ', current_user
        ):
            return redirect(url_for("index"))
        else:
            return abort(403)

    def settings_form(self):
        return render_template(
            "settings.html",
            title="Settings",
            user_list=None,  # no users are stored in the database anyways
        )

    def get_all_user(self):
        return [current_user]

    def has_permission(self, permission, user):
        if not user.is_authenticated:
            return False
        return permission.upper() in user.permissions


class OtterWikiAnonymousUser(flask_login.AnonymousUserMixin):
    def anonymous_uid(self):
        if "anonymous_uid" not in session:
            # create a rando uid, prefix with 'anonymous_uid' to make
            # it usable in e.g. Drafts as author_email
            session["anonymous_uid"] = f"anonymous_uid:{str(uuid4())}"
            session.modified = True
        return session["anonymous_uid"]


# create login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"  # pyright: ignore
login_manager.anonymous_user = OtterWikiAnonymousUser

# create auth_manager
if app.config.get("AUTH_METHOD") in ["", "SIMPLE"]:
    auth_manager = SimpleAuth()
elif app.config.get("AUTH_METHOD") == "PROXY_HEADER":
    auth_manager = ProxyHeaderAuth(
        username_header=app.config.get("AUTH_HEADERS_USERNAME"),
        email_header=app.config.get("AUTH_HEADERS_EMAIL"),
        roles_header=app.config.get("AUTH_HEADERS_PERMISSIONS"),
        read_roles=app.config.get("AUTH_ROLES_READ"),
        write_roles=app.config.get("AUTH_ROLES_WRITE"),
        upload_roles=app.config.get("AUTH_ROLES_UPLOAD"),
        admin_roles=app.config.get("AUTH_ROLES_ADMIN"),
    )
else:
    raise RuntimeError(
        "Unknown AUTH_METHOD '{}'".format(app.config.get("AUTH_METHOD"))
    )

#
# proxies
#
if hasattr(auth_manager, "user_loader"):

    @login_manager.user_loader
    def user_load_proxy(id):
        return auth_manager.user_loader(id)

elif hasattr(auth_manager, "request_loader"):

    @login_manager.request_loader
    def request_load_proxy(req):
        return auth_manager.request_loader(req)


def login_form(*args, **kwargs):
    return auth_manager.login_form(*args, **kwargs)


def handle_login(*args, **kwargs):
    return auth_manager.handle_login(*args, **kwargs)


def handle_confirmation(*args, **kwargs):
    return auth_manager.handle_confirmation(*args, **kwargs)


def register_form(*args, **kwargs):
    if app.config['DISABLE_REGISTRATION']:
        toast("Registration is disabled.", "error")
        return redirect(url_for("index"))

    return auth_manager.register_form(*args, **kwargs)


def handle_register(*args, **kwargs):
    if app.config['DISABLE_REGISTRATION']:
        # Bad Request
        return abort(400, "Registration is disabled.")

    return auth_manager.handle_register(*args, **kwargs)


def handle_logout(*args, **kwargs):
    return auth_manager.handle_logout(*args, **kwargs)


def get_author():
    return auth_manager.get_author()


def settings_form():
    return auth_manager.settings_form()


def handle_settings(*args, **kwargs):
    return auth_manager.handle_settings(*args, **kwargs)


def lost_password_form():
    return auth_manager.lost_password_form()


def handle_recover_password(*args, **kwargs):
    return auth_manager.handle_recover_password(*args, **kwargs)


def handle_recover_password_token(*args, **kwargs):
    return auth_manager.handle_recover_password_token(*args, **kwargs)


def handle_request_confirmation(*args, **kwargs):
    return auth_manager.handle_request_confirmation(*args, **kwargs)


def get_all_user(*args, **kwargs):
    return auth_manager.get_all_user(*args, **kwargs)


def get_user(*args, **kwargs):
    return auth_manager.get_user(*args, **kwargs)


def update_user(*args, **kwargs):
    return auth_manager.update_user(*args, **kwargs)


def delete_user(user):
    return auth_manager.delete_user(user)


def renew_session(user):
    if hasattr(auth_manager, "renew_session"):
        auth_manager.renew_session(user)


def check_credentials(email, password):
    return auth_manager.check_credentials(email, password)


#
# utils
#
def has_permission(permission, user=current_user):
    return auth_manager.has_permission(permission, user)


app.jinja_env.globals.update(has_permission=has_permission)

# these features help enable / disable the relevant parts of the UI
app.jinja_env.globals.update(
    auth_supported_features=auth_manager.supported_features()
)
