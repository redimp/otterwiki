#!/usr/bin/env python
# vim: set et ts=8 sts=4 sw=4 ai:

import os
import tempfile
from unittest.mock import patch, MagicMock
from bs4 import BeautifulSoup
import pytest
from otterwiki.util import compute_webhook_hash, compute_webhook_hash_legacy

# Test constants
TEST_REMOTE_URL = "git@github.com:test/repo.git"
TEST_PRIVATE_KEY = "-----BEGIN OPENSSH PRIVATE KEY-----\ntest_key_content\n-----END OPENSSH PRIVATE KEY-----"
ADMIN_REPO_MGMT_URL = "/-/admin/repository_management"


@pytest.fixture
def test_data():
    """Fixture providing common test data."""
    return {
        'remote_url': TEST_REMOTE_URL,
        'private_key': TEST_PRIVATE_KEY,
        'admin_url': ADMIN_REPO_MGMT_URL,
    }


@pytest.fixture
def repo_manager_mock():
    """Fixture providing a mocked repository manager."""
    with tempfile.TemporaryDirectory() as tmpdir:
        from otterwiki.gitstorage import GitStorage
        from otterwiki.repomgmt import RepositoryManager

        storage = GitStorage(tmpdir, initialize=True)
        yield RepositoryManager(storage)


class TestRepositoryManagementAccess:
    """Test access control for repository management."""

    def test_admin_access(self, admin_client):
        """Admin users can access repository management."""
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Repository Management" in html
        assert "Enable Git Web server" in html
        assert "Enable pushing to SSH remote" in html

    def test_non_admin_access_denied(self, other_client):
        """Non-admin users get 403 when accessing repository management."""
        for method in ['get', 'post']:
            rv = getattr(other_client, method)(
                ADMIN_REPO_MGMT_URL, follow_redirects=True
            )
            assert rv.status_code == 403

    def test_menu_item_visibility(self, admin_client):
        """Repository Management menu item appears in admin menu."""
        rv = admin_client.get("/-/settings")
        assert rv.status_code == 200
        html = rv.data.decode()
        assert "Repository Management" in html
        assert "fa-code-branch" in html


class TestGitWebServer:
    """Test Git Web server configuration."""

    def test_enable_disable_git_web_server(self, app_with_user, admin_client):
        """Test enabling and disabling Git Web server."""
        # Initially disabled
        assert not app_with_user.config.get('GIT_WEB_SERVER')

        # Enable Git Web server
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_web_server": "True",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        assert app_with_user.config['GIT_WEB_SERVER'] == True

        # Disable Git Web server
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        assert app_with_user.config['GIT_WEB_SERVER'] == False


class TestGitRemotePush:
    """Test Git remote push functionality."""

    def _enable_push_feature(self, admin_client, test_data, include_key=True):
        """Helper to enable push feature with test data."""
        data = {
            "git_remote_push_enabled": "True",
            "git_remote_push_url": test_data['remote_url'],
            "update_preferences": "true",
        }
        if include_key:
            data["git_remote_push_private_key"] = test_data['private_key']

        return admin_client.post(
            ADMIN_REPO_MGMT_URL, data=data, follow_redirects=True
        )

    def test_enable_basic_push(self, app_with_user, admin_client, test_data):
        """Test enabling git remote push with basic settings."""
        # Initially disabled
        assert not app_with_user.config.get('GIT_REMOTE_PUSH_ENABLED')
        assert not app_with_user.config.get('GIT_REMOTE_PUSH_URL')
        assert not app_with_user.config.get('GIT_REMOTE_PUSH_PRIVATE_KEY')

        # Enable the feature
        rv = self._enable_push_feature(admin_client, test_data)
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Repository Management Preferences updated" in html

        # Check settings were saved
        assert app_with_user.config['GIT_REMOTE_PUSH_ENABLED'] == True
        assert (
            app_with_user.config['GIT_REMOTE_PUSH_URL']
            == test_data['remote_url']
        )
        assert (
            app_with_user.config['GIT_REMOTE_PUSH_PRIVATE_KEY']
            == test_data['private_key']
        )

    def test_ssh_key_masking(self, app_with_user, admin_client, test_data):
        """Test that SSH private key is masked with asterisks after saving."""
        # Save settings with SSH key
        rv = self._enable_push_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Get form again and check key is masked
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        html = rv.data.decode()
        soup = BeautifulSoup(html, 'html.parser')
        key_textarea = soup.find(
            'textarea', {'name': 'git_remote_push_private_key'}
        )

        assert key_textarea is not None
        assert "**********" in key_textarea.get_text()
        assert test_data['private_key'] not in html

    def test_ssh_key_preservation_with_asterisks(
        self, app_with_user, admin_client, test_data
    ):
        """Test that SSH key is not overwritten when asterisks are submitted unchanged."""
        # Save initial settings
        rv = self._enable_push_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert (
            app_with_user.config['GIT_REMOTE_PUSH_PRIVATE_KEY']
            == test_data['private_key']
        )

        # Submit form again with asterisks
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_push_enabled": "True",
                "git_remote_push_url": test_data['remote_url'],
                "git_remote_push_private_key": "**********",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        assert (
            app_with_user.config['GIT_REMOTE_PUSH_PRIVATE_KEY']
            == test_data['private_key']
        )

    def test_ssh_key_cleared_when_disabled(
        self, app_with_user, admin_client, test_data
    ):
        """Test that SSH key is cleared when remote push feature is disabled."""
        # Enable feature first
        rv = self._enable_push_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert (
            app_with_user.config['GIT_REMOTE_PUSH_PRIVATE_KEY']
            == test_data['private_key']
        )

        # Disable feature
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_push_url": "",
                "git_remote_push_private_key": "**********",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        assert app_with_user.config['GIT_REMOTE_PUSH_PRIVATE_KEY'] == ""

    def test_validation_missing_url(self, app_with_user, admin_client):
        """Test that enabling remote push without URL shows error."""
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_push_enabled": "True",
                "git_remote_push_url": "",
                "git_remote_push_private_key": "",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        html = rv.data.decode()
        assert (
            "SSH Remote URL is required when enabling automatic pushing"
            in html
        )

        # Feature should remain disabled
        assert app_with_user.config['GIT_REMOTE_PUSH_ENABLED'] == False
        assert app_with_user.config['GIT_REMOTE_PUSH_URL'] == ""

    @patch('otterwiki.repomgmt.RepositoryManager.push_to_remote')
    def test_auto_push_functionality(
        self, mock_push, app_with_user, admin_client, test_data
    ):
        """Test that auto-push is triggered when feature is enabled."""
        mock_push.return_value = True

        # Enable remote push
        rv = self._enable_push_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Create a test page to trigger git operations
        rv = admin_client.post(
            "/TestPage/save",
            data={
                "content": "# Test Page\n\nThis is a test page for auto-push functionality.\n",
                "commit": "Test commit for auto-push",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        mock_push.assert_called_with(
            test_data['remote_url'], test_data['private_key']
        )


class TestGitRemotePull:
    """Test Git remote pull functionality."""

    @pytest.fixture
    def diverged(self, create_app, tmp_path, monkeypatch):
        """
        A wiki and a remote that both have a new commit. Returns a function
        that adds the remote commit, and the storage, manager, remote path.
        """
        import subprocess
        from otterwiki.gitstorage import GitStorage
        from otterwiki.repomgmt import RepositoryManager

        # no git identity configured, like in the docker image
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
        monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")

        def git(*args, cwd):
            subprocess.run(["git", *args], cwd=cwd, check=True)

        storage = GitStorage(str(tmp_path / "wiki"), initialize=True)
        storage.store(
            "home.md", "# Home\n", message="init", author=("A", "a@x")
        )
        branch = storage.repo.active_branch.name
        remote = tmp_path / "remote.git"
        git("init", "-q", "--bare", "-b", branch, str(remote), cwd=tmp_path)
        manager = RepositoryManager(storage)
        assert manager.push_to_remote(str(remote))[0]

        clone = tmp_path / "clone"
        git("clone", "-q", str(remote), str(clone), cwd=tmp_path)

        def remote_commit(filename, content):
            (clone / filename).write_text(content)
            git("add", filename, cwd=clone)
            git(
                "-c",
                "user.name=B",
                "-c",
                "user.email=b@x",
                "commit",
                "-qm",
                filename,
                cwd=clone,
            )
            git("push", "-q", "origin", branch, cwd=clone)

        return remote_commit, storage, manager, str(remote)

    def test_pull_merges_divergent_branches(self, diverged):
        """Pull works when both the wiki and the remote have new commits."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("notes.md", "# Notes\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )

        success, message = manager.pull_from_remote(remote)
        assert success, message
        assert storage.exists("notes.md")
        assert storage.exists("other.md")
        merge = storage.repo.head.commit
        assert len(merge.parents) == 2
        assert merge.author.name == "Otterwiki Robot"
        assert manager.push_to_remote(remote)[0]

    def test_pull_merges_with_pull_ff_only(self, diverged):
        """pull.ff=only on the server does not stop the merge."""
        remote_commit, storage, manager, remote = diverged
        storage.repo.git.config("pull.ff", "only")
        remote_commit("notes.md", "# Notes\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )

        success, message = manager.pull_from_remote(remote)
        assert success, message
        assert storage.exists("notes.md")

    def test_pull_merge_uses_the_configured_committer(self, diverged):
        """A configured git identity is kept for the merge commit."""
        remote_commit, storage, manager, remote = diverged
        storage.repo.git.config("user.name", "Operator")
        storage.repo.git.config("user.email", "op@example.com")
        remote_commit("notes.md", "# Notes\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )

        success, message = manager.pull_from_remote(remote)
        assert success, message
        assert storage.repo.head.commit.committer.name == "Operator"

    def test_pull_with_a_conflict_changes_nothing(self, diverged):
        """A conflicting pull fails and leaves the wiki as it was."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("home.md", "# Home from the remote\n")
        storage.store(
            "home.md",
            "# Home from the wiki\n",
            message="edit",
            author=("A", "a@x"),
        )
        head = storage.repo.head.commit

        success, message = manager.pull_from_remote(remote)
        assert not success
        assert "home.md" in message
        assert storage.repo.head.commit == head
        assert storage.load("home.md") == "# Home from the wiki\n"
        assert not storage.repo.is_dirty(untracked_files=True)
        assert not os.path.exists(
            os.path.join(storage.repo.git_dir, "MERGE_HEAD")
        )

    def test_pull_keeps_a_page_that_is_being_saved(self, diverged):
        """
        A pull that would overwrite a change that is not committed yet
        fails and leaves the change and the history alone.
        """
        remote_commit, storage, manager, remote = diverged
        remote_commit("home.md", "# Home from the remote\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )
        # written and staged, but not committed yet
        storage.update("home.md", "# Home being saved\n")
        head = storage.repo.head.commit

        success, message = manager.pull_from_remote(remote)
        assert not success
        assert storage.repo.head.commit == head
        assert storage.load("home.md") == "# Home being saved\n"
        assert not os.path.exists(
            os.path.join(storage.repo.git_dir, "MERGE_HEAD")
        )

    def test_pull_into_an_empty_wiki(self, diverged, tmp_path):
        """A wiki without commits gets the remote branch."""
        from otterwiki.gitstorage import GitStorage
        from otterwiki.repomgmt import RepositoryManager

        _, _, _, remote = diverged
        storage = GitStorage(str(tmp_path / "empty"), initialize=True)

        success, message = RepositoryManager(storage).pull_from_remote(remote)
        assert success, message
        assert storage.load("home.md") == "# Home\n"

    def test_pull_conflict_names_non_ascii_files(self, diverged):
        """The conflict message shows non-ASCII names as they are."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("bär.md", "# Bär from the remote\n")
        storage.store(
            "bär.md",
            "# Bär from the wiki\n",
            message="edit",
            author=("A", "a@x"),
        )

        success, message = manager.pull_from_remote(remote)
        assert not success
        assert "changed bär.md." in message

    def test_pull_when_the_wiki_changes_during_the_pull(
        self, diverged, monkeypatch
    ):
        """
        A page saved between the merge and the fast-forward stops the pull
        with a clear message, and the saved page is kept.
        """
        import git

        remote_commit, storage, manager, remote = diverged
        remote_commit("notes.md", "# Notes\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )
        create_from_tree = git.Commit.create_from_tree

        def create_and_save(*args, **kwargs):
            commit = create_from_tree(*args, **kwargs)
            storage.store(
                "saved.md", "# Saved\n", message="saved", author=("A", "a@x")
            )
            return commit

        monkeypatch.setattr(
            git.Commit, "create_from_tree", staticmethod(create_and_save)
        )

        success, message = manager.pull_from_remote(remote)
        assert not success
        assert "The wiki changed during the pull" in message
        assert storage.repo.head.commit.message == "saved"
        assert storage.load("saved.md") == "# Saved\n"
        assert not storage.exists("notes.md")

    @pytest.fixture
    def changed_files(self):
        """Record the files that the repository_changed hook gets."""
        import sys
        from otterwiki.plugins import hookimpl

        calls = []

        class Recorder:
            @hookimpl
            def repository_changed(self, changed_files):
                calls.append(sorted(changed_files))

        recorder = Recorder()
        plugin_manager = sys.modules["otterwiki.gitstorage"].plugin_manager
        plugin_manager.register(recorder)
        yield calls
        plugin_manager.unregister(recorder)

    def test_pull_notifies_all_pulled_files(self, diverged, changed_files):
        """Plugins get the files of all pulled commits, not only the last."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("notes.md", "# Notes\n")
        remote_commit("todo.md", "# Todo\n")

        changed_files.clear()
        success, message = manager.pull_from_remote(remote)
        assert success, message
        assert changed_files == [["notes.md", "todo.md"]]

    def test_pull_merge_notifies_the_remote_files(
        self, diverged, changed_files
    ):
        """After a merge, plugins get the files that came from the remote."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("notes.md", "# Notes\n")
        remote_commit("todo.md", "# Todo\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )

        changed_files.clear()
        success, message = manager.pull_from_remote(remote)
        assert success, message
        assert changed_files == [["notes.md", "todo.md"]]

    def test_reset_notifies_all_changed_files(self, diverged, changed_files):
        """After a reset, plugins get the new and the dropped files."""
        remote_commit, storage, manager, remote = diverged
        remote_commit("notes.md", "# Notes\n")
        remote_commit("todo.md", "# Todo\n")
        storage.store(
            "other.md", "# Other\n", message="other", author=("A", "a@x")
        )

        changed_files.clear()
        success, message = manager.reset_to_remote(remote)
        assert success, message
        assert changed_files == [["notes.md", "other.md", "todo.md"]]

    def _enable_pull_feature(self, admin_client, test_data):
        """Helper to enable pull feature with test data."""
        return admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": test_data['private_key'],
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

    def test_enable_basic_pull(self, app_with_user, admin_client, test_data):
        """Test enabling git remote pull with basic settings."""
        # Initially disabled
        assert not app_with_user.config.get('GIT_REMOTE_PULL_ENABLED')
        assert not app_with_user.config.get('GIT_REMOTE_PULL_URL')
        assert not app_with_user.config.get('GIT_REMOTE_PULL_PRIVATE_KEY')

        # Enable the feature
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Repository Management Preferences updated" in html

        # Check settings were saved
        assert app_with_user.config['GIT_REMOTE_PULL_ENABLED'] == True
        assert (
            app_with_user.config['GIT_REMOTE_PULL_URL']
            == test_data['remote_url']
        )
        assert (
            app_with_user.config['GIT_REMOTE_PULL_PRIVATE_KEY']
            == test_data['private_key']
        )

    def test_validation_missing_url(self, app_with_user, admin_client):
        """Test that enabling remote pull without URL shows error."""
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": "",
                "git_remote_pull_private_key": "",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

        assert rv.status_code == 200
        html = rv.data.decode()
        assert (
            "SSH Remote URL is required when enabling automatic pulling"
            in html
        )

        # Feature should remain disabled
        assert app_with_user.config['GIT_REMOTE_PULL_ENABLED'] == False
        assert app_with_user.config['GIT_REMOTE_PULL_URL'] == ""

    @patch('otterwiki.repomgmt.RepositoryManager.auto_pull_webhook')
    @patch('otterwiki.repomgmt.get_repo_manager')
    def test_webhook_functionality(
        self,
        mock_get_repo_manager,
        mock_auto_pull_webhook,
        app_with_user,
        admin_client,
        test_data,
    ):
        """Test that auto-pull webhook is triggered when feature is enabled."""
        # Configure mocks
        mock_repo_manager = MagicMock()
        mock_repo_manager.auto_pull_webhook.return_value = True
        mock_get_repo_manager.return_value = mock_repo_manager

        # Enable remote pull
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Calculate webhook hash and trigger webhook
        wh = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        rv = admin_client.post(f"/-/api/v1/pull/{wh}")
        assert rv.status_code == 200

        mock_repo_manager.auto_pull_webhook.assert_called_once()

    def test_webhook_security(self, app_with_user, admin_client, test_data):
        """Test webhook endpoint security with incorrect hash and disabled feature."""
        # Enable feature first
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Test with incorrect hash
        rv = admin_client.post("/-/api/v1/pull/incorrecthash123")
        assert rv.status_code == 404

        # Disable feature and test with correct hash
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        correct_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        rv = admin_client.post(f"/-/api/v1/pull/{correct_hash}")
        assert rv.status_code == 404


class TestGitActionButtons:
    """Test Git action buttons functionality."""

    def _setup_features(
        self, admin_client, test_data, enable_push=False, enable_pull=False
    ):
        """Helper to setup push/pull features."""
        data = {"update_preferences": "true"}

        if enable_push:
            data.update(
                {
                    "git_remote_push_enabled": "True",
                    "git_remote_push_url": test_data['remote_url'],
                }
            )

        if enable_pull:
            data.update(
                {
                    "git_remote_pull_enabled": "True",
                    "git_remote_pull_url": test_data['remote_url'],
                }
            )

        return admin_client.post(
            ADMIN_REPO_MGMT_URL, data=data, follow_redirects=True
        )

    def test_button_visibility(self, app_with_user, admin_client, test_data):
        """Test that git action buttons appear only when corresponding features are enabled."""
        # Initially no buttons should be visible
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        assert soup.find('input', {'name': 'git_push'}) is None
        assert soup.find('input', {'name': 'git_force_push'}) is None
        assert soup.find('input', {'name': 'git_pull'}) is None
        assert soup.find('input', {'name': 'git_reset_remote'}) is None

        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        assert soup.find('input', {'name': 'git_push'}) is not None
        assert soup.find('input', {'name': 'git_force_push'}) is not None
        assert soup.find('input', {'name': 'git_pull'}) is None
        assert soup.find('input', {'name': 'git_reset_remote'}) is None

        # Enable both push and pull
        self._setup_features(
            admin_client, test_data, enable_push=True, enable_pull=True
        )
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        assert soup.find('input', {'name': 'git_push'}) is not None
        assert soup.find('input', {'name': 'git_force_push'}) is not None
        assert soup.find('input', {'name': 'git_pull'}) is not None
        assert soup.find('input', {'name': 'git_reset_remote'}) is not None

    @patch('otterwiki.repomgmt.RepositoryManager.push_to_remote')
    def test_push_button_functionality(
        self, mock_push, app_with_user, admin_client, test_data
    ):
        """Test that the git push button works correctly."""
        mock_push.return_value = (True, "Everything up-to-date")

        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)

        # Test push button
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_push": "Push"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Push Results" in html
        assert "Everything up-to-date" in html

        mock_push.assert_called_with(test_data['remote_url'], "", force=False)

    @patch('otterwiki.repomgmt.RepositoryManager.push_to_remote')
    def test_force_push_button_functionality(
        self, mock_push, app_with_user, admin_client, test_data
    ):
        """Test that the git force push button works correctly."""
        mock_push.return_value = (True, "Force push completed")

        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)

        # Test force push button
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_force_push": "Force Push"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Force Push Results" in html
        assert "Force push completed" in html

        mock_push.assert_called_with(test_data['remote_url'], "", force=True)

    @patch('otterwiki.repomgmt.RepositoryManager.pull_from_remote')
    def test_pull_button_functionality(
        self, mock_pull, app_with_user, admin_client, test_data
    ):
        """Test that the git pull button works correctly."""
        mock_pull.return_value = (True, "Already up to date.")

        # Enable pull functionality
        self._setup_features(admin_client, test_data, enable_pull=True)

        # Test pull button
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_pull": "Pull"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Pull Results" in html
        assert "Already up to date." in html

        mock_pull.assert_called_with(test_data['remote_url'], "")

    @patch('otterwiki.repomgmt.RepositoryManager.reset_to_remote')
    def test_reset_to_remote_button_functionality(
        self, mock_reset, app_with_user, admin_client, test_data
    ):
        """Test that the git reset to remote button works correctly."""
        mock_reset.return_value = (True, "HEAD is now at")

        # Enable pull functionality
        self._setup_features(admin_client, test_data, enable_pull=True)

        # Test reset to remote button
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_reset_remote": "Reset to Remote"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        html = rv.data.decode()
        assert "Reset To Remote Results" in html
        assert "HEAD is now at" in html

        mock_reset.assert_called_with(test_data['remote_url'], "")

    def test_error_handling_and_styling(
        self, app_with_user, admin_client, test_data
    ):
        """Test error handling and result styling for git actions."""
        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)

        # Test success styling
        with patch(
            'otterwiki.repomgmt.RepositoryManager.push_to_remote'
        ) as mock_push:
            mock_push.return_value = (True, "Push successful")
            rv = admin_client.post(
                ADMIN_REPO_MGMT_URL,
                data={"git_push": "Push"},
                follow_redirects=True,
            )

            soup = BeautifulSoup(rv.data.decode(), 'html.parser')
            success_pre = soup.find('pre', class_='bg-success')
            assert success_pre is not None
            assert "Push successful" in success_pre.get_text()

        # Test error styling
        with patch(
            'otterwiki.repomgmt.RepositoryManager.push_to_remote'
        ) as mock_push:
            mock_push.return_value = (False, "Permission denied (publickey).")
            rv = admin_client.post(
                ADMIN_REPO_MGMT_URL,
                data={"git_push": "Push"},
                follow_redirects=True,
            )

            soup = BeautifulSoup(rv.data.decode(), 'html.parser')
            error_pre = soup.find('pre', class_='bg-danger')
            assert error_pre is not None
            assert "Permission denied (publickey)." in error_pre.get_text()

    def test_disabled_feature_error_handling(
        self, app_with_user, admin_client
    ):
        """Test that git action buttons return error when feature is disabled."""
        # Ensure features are disabled
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # Test push button when disabled
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_push": "Push"},
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "Push Results" in html
        assert "Push functionality is not enabled" in html

        # Test pull button when disabled
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_pull": "Pull"},
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "Pull Results" in html
        assert "Pull functionality is not enabled" in html

        # Test reset remote button when disabled
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_reset_remote": "Reset to Remote"},
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "Reset To Remote Results" in html
        assert "Pull functionality is not enabled" in html

    @patch('otterwiki.repomgmt.get_repo_manager')
    def test_unavailable_repo_manager_handling(
        self, mock_get_repo_manager, app_with_user, admin_client, test_data
    ):
        """Test that git action buttons handle missing repository manager."""
        mock_get_repo_manager.return_value = None

        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)

        # Test push button when repo manager is unavailable
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"git_push": "Push"},
            follow_redirects=True,
        )
        html = rv.data.decode()
        assert "Push Results" in html
        assert "Repository manager not available" in html

    def test_force_push_confirmation_dialog(
        self, app_with_user, admin_client, test_data
    ):
        """Test that force push button has confirmation dialog in the template."""
        # Enable push functionality
        self._setup_features(admin_client, test_data, enable_push=True)

        # Check for confirmation dialog
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        force_push_button = soup.find('input', {'name': 'git_force_push'})
        assert force_push_button is not None

        onclick_attr = force_push_button.get('onclick')
        assert onclick_attr is not None
        assert "confirm(" in onclick_attr


class TestSSHKeyManagement:
    """Test SSH key file creation and management."""

    def test_ssh_key_file_creation_and_cleanup(self, repo_manager_mock):
        """Test SSH key temporary file creation and cleanup."""
        test_key = TEST_PRIVATE_KEY

        # Test key file creation
        key_path = repo_manager_mock._create_ssh_key_file(test_key)
        assert key_path is not None
        assert os.path.exists(key_path)

        # Check file permissions (should be readable only by owner)
        stat_info = os.stat(key_path)
        assert stat_info.st_mode & 0o777 == 0o600

        # Check file content
        with open(key_path, 'r') as f:
            content = f.read()
        expected_content = (
            test_key.replace('\r\n', '\n').replace('\r', '\n').rstrip() + '\n'
        )
        assert content == expected_content

        # Test cleanup
        repo_manager_mock._cleanup_ssh_key_file(key_path)
        assert not os.path.exists(key_path)

    def test_ssh_key_file_creation_with_empty_key(self, repo_manager_mock):
        """Test SSH key file creation with empty key."""
        key_path = repo_manager_mock._create_ssh_key_file("")
        assert key_path is None


FAKE_PRIVATE_KEY = """-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
fakekeycontentfakekeycontentfakekeycontentfakekeycontentfakekeycontent
zqeO0onQWeF37QQGzNJ5AAAAGnVidW50dUBvdHRlcndpa2ktMjAyNjA5MjlhAQID
-----END OPENSSH PRIVATE KEY-----
"""


def test_sanitize_ssh_key():
    from otterwiki.repomgmt import sanitize_ssh_key

    # already clean keys are left untouched
    assert sanitize_ssh_key(FAKE_PRIVATE_KEY) == FAKE_PRIVATE_KEY
    # windows line endings
    assert (
        sanitize_ssh_key(FAKE_PRIVATE_KEY.replace("\n", "\r\n"))
        == FAKE_PRIVATE_KEY
    )
    # indented key with data before and after the markers, see #577
    indented = "\njunk\n" + FAKE_PRIVATE_KEY.replace("\n", "\n    ") + "junk\n"
    assert sanitize_ssh_key(indented) == FAKE_PRIVATE_KEY
    # keys without markers are stripped, not discarded
    assert sanitize_ssh_key("  no markers \n here  ") == "no markers\nhere\n"


class TestRepositoryErrorNotifications:
    """Test repository error notification system."""

    @patch('otterwiki.helper.send_mail')
    @patch('otterwiki.helper.get_admin_emails')
    def test_push_error_notifications(
        self,
        mock_get_admin_emails,
        mock_send_mail,
        app_with_user,
        repo_manager_mock,
    ):
        """Test that repository error notifications are sent for push failures."""
        mock_get_admin_emails.return_value = [
            'admin1@example.com',
            'admin2@example.com',
        ]

        with patch.object(repo_manager_mock, 'push_to_remote') as mock_push:
            mock_push.return_value = (False, "Permission denied (publickey)")

            with app_with_user.app_context():
                repo_manager_mock.push_to_remote_async(
                    TEST_REMOTE_URL, TEST_PRIVATE_KEY
                )

            # Verify notification was sent
            mock_send_mail.assert_called()
            call_args = mock_send_mail.call_args

            assert (
                call_args[1]['subject']
                == "OtterWiki Repository Error - Auto Push Failed"
            )
            assert call_args[1]['recipients'] == [
                'admin1@example.com',
                'admin2@example.com',
            ]
            assert "Auto Push" in call_args[1]['text_body']
            assert "Permission denied (publickey)" in call_args[1]['text_body']
            assert TEST_REMOTE_URL in call_args[1]['text_body']

    @patch('otterwiki.helper.send_mail')
    @patch('otterwiki.helper.get_admin_emails')
    def test_pull_error_notifications(
        self,
        mock_get_admin_emails,
        mock_send_mail,
        app_with_user,
        repo_manager_mock,
    ):
        """Test that repository error notifications are sent for pull failures."""
        mock_get_admin_emails.return_value = ['admin@example.com']

        with patch.object(repo_manager_mock, 'pull_from_remote') as mock_pull:
            mock_pull.return_value = (
                False,
                "Could not read from remote repository",
            )

            with app_with_user.app_context():
                repo_manager_mock.pull_from_remote_async(
                    TEST_REMOTE_URL, TEST_PRIVATE_KEY
                )

            # Verify notification was sent
            mock_send_mail.assert_called()
            call_args = mock_send_mail.call_args

            assert (
                call_args[1]['subject']
                == "OtterWiki Repository Error - Auto Pull Failed"
            )
            assert "Auto Pull" in call_args[1]['text_body']
            assert (
                "Could not read from remote repository"
                in call_args[1]['text_body']
            )

    @patch('otterwiki.helper.send_mail')
    @patch('otterwiki.helper.get_admin_emails')
    def test_exception_handling_in_notifications(
        self,
        mock_get_admin_emails,
        mock_send_mail,
        app_with_user,
        repo_manager_mock,
    ):
        """Test that repository error notifications handle exceptions properly."""
        mock_get_admin_emails.return_value = ['admin@example.com']

        with patch.object(repo_manager_mock, 'push_to_remote') as mock_push:
            mock_push.side_effect = Exception("Network timeout")

            with app_with_user.app_context():
                # Should not raise exception, but should send notification
                repo_manager_mock.push_to_remote_async(
                    TEST_REMOTE_URL, TEST_PRIVATE_KEY
                )

            # Verify notification was sent
            mock_send_mail.assert_called()
            call_args = mock_send_mail.call_args

            assert (
                call_args[1]['subject']
                == "OtterWiki Repository Error - Auto Push Failed"
            )
            assert "Network timeout" in call_args[1]['text_body']

    @patch('otterwiki.helper.send_mail')
    @patch('otterwiki.helper.get_admin_emails')
    def test_no_notifications_when_no_admins(
        self,
        mock_get_admin_emails,
        mock_send_mail,
        app_with_user,
        repo_manager_mock,
    ):
        """Test that no notifications are sent when no admin emails are found."""
        mock_get_admin_emails.return_value = []

        with patch.object(repo_manager_mock, 'push_to_remote') as mock_push:
            mock_push.return_value = (False, "Permission denied")

            with app_with_user.app_context():
                repo_manager_mock.push_to_remote_async(
                    TEST_REMOTE_URL, TEST_PRIVATE_KEY
                )

            # Verify no notification was sent
            mock_send_mail.assert_not_called()

    def test_get_admin_emails_function(self, app_with_user):
        """Test the get_admin_emails helper function."""
        from otterwiki.helper import get_admin_emails
        from otterwiki.auth import get_all_user

        with app_with_user.app_context():
            admin_emails = get_admin_emails()
            assert isinstance(admin_emails, list)

            # Check that admin user emails are included
            all_users = get_all_user()
            admin_users = [user for user in all_users if user.is_admin]

            for admin_user in admin_users:
                if admin_user.email:
                    assert admin_user.email in admin_emails


class TestWebhookUrlDisplay:
    """Test webhook URL display on admin repository management page."""

    def test_webhook_url_displayed_on_admin_page(
        self, app_with_user, admin_client, test_data
    ):
        """Test that webhook URL with correct HMAC is displayed in input field."""
        # Enable pull feature
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": test_data['private_key'],
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        # Parse HTML and extract webhook URL input value
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')
        webhook_input = soup.find(
            'input', {'id': 'git_remote_pull_webhook_url'}
        )
        assert webhook_input is not None

        webhook_url = webhook_input.get('value', '')

        # Compute expected hash using SECRET_KEY (backend algorithm)
        expected_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )

        # Assert webhook URL is non-empty and contains the correct hash
        assert webhook_url != ''
        assert expected_hash in webhook_url

    def test_webhook_url_empty_when_no_remote_configured(
        self, app_with_user, admin_client
    ):
        """Test webhook URL field is empty when no remote is configured."""
        # GET admin page (fresh fixture, no pull feature enabled)
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        # Parse HTML and extract webhook URL input value
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')
        webhook_input = soup.find(
            'input', {'id': 'git_remote_pull_webhook_url'}
        )
        assert webhook_input is not None

        webhook_url = webhook_input.get('value', '')

        # Assert value is empty
        assert webhook_url == ''

    @patch('otterwiki.repomgmt.RepositoryManager.auto_pull_webhook')
    @patch('otterwiki.repomgmt.get_repo_manager')
    def test_webhook_url_works_with_backend(
        self,
        mock_get_repo_manager,
        mock_auto_pull_webhook,
        app_with_user,
        admin_client,
        test_data,
    ):
        """Test that webhook URL extracted from page can trigger backend."""
        # Configure mocks
        mock_repo_manager = MagicMock()
        mock_repo_manager.auto_pull_webhook.return_value = True
        mock_get_repo_manager.return_value = mock_repo_manager

        # Enable pull feature
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": test_data['private_key'],
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # GET admin page and extract webhook URL from input field
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        soup = BeautifulSoup(rv.data.decode(), 'html.parser')
        webhook_input = soup.find(
            'input', {'id': 'git_remote_pull_webhook_url'}
        )
        webhook_url = webhook_input.get('value', '')

        # Extract path from webhook URL (strip scheme and host)
        # The webhook URL should be like: http://localhost/-/api/v1/pull/<hash>
        webhook_hash = webhook_url.split('/')[-1] if webhook_url else ''

        # Test by posting to the webhook endpoint
        rv = admin_client.post(f"/-/api/v1/pull/{webhook_hash}")
        assert rv.status_code == 200


class TestWebhookHashBackwardCompatibility:
    """Test backward compatibility between legacy and secure webhook hash modes."""

    def _enable_pull_feature(self, admin_client, test_data):
        """Helper to enable pull feature with test data."""
        return admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": test_data['private_key'],
                "update_preferences": "true",
            },
            follow_redirects=True,
        )

    def test_legacy_hash_function(self):
        """Test that compute_webhook_hash_legacy returns sha256(url + 'otterwiki')."""
        import hashlib

        url = "git@github.com:test/repo.git"
        expected = hashlib.sha256((url + 'otterwiki').encode()).hexdigest()
        assert compute_webhook_hash_legacy(url) == expected

    def test_hashes_differ(self, app_with_user):
        """Test that legacy hash and HMAC hash differ for the same URL."""
        url = "git@github.com:test/repo.git"
        legacy = compute_webhook_hash_legacy(url)
        hmac_h = compute_webhook_hash(app_with_user.config['SECRET_KEY'], url)
        assert legacy != hmac_h

    @patch('otterwiki.repomgmt.RepositoryManager.auto_pull_webhook')
    @patch('otterwiki.repomgmt.get_repo_manager')
    def test_legacy_mode_webhook_accepts_legacy_hash(
        self,
        mock_get_repo_manager,
        mock_auto_pull_webhook,
        app_with_user,
        admin_client,
        test_data,
    ):
        """Test that legacy mode accepts legacy hash."""
        mock_repo_manager = MagicMock()
        mock_repo_manager.auto_pull_webhook.return_value = True
        mock_get_repo_manager.return_value = mock_repo_manager

        # Enable pull (this auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Override to legacy mode for this test
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # Compute legacy hash and post to webhook
        legacy_hash = compute_webhook_hash_legacy(test_data['remote_url'])
        rv = admin_client.post(f"/-/api/v1/pull/{legacy_hash}")
        assert rv.status_code == 200

    def test_legacy_mode_webhook_rejects_hmac_hash(
        self, app_with_user, admin_client, test_data
    ):
        """Test that legacy mode rejects HMAC hash."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Override to legacy mode
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # HMAC hash should be rejected
        hmac_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        rv = admin_client.post(f"/-/api/v1/pull/{hmac_hash}")
        assert rv.status_code == 404

    @patch('otterwiki.repomgmt.RepositoryManager.auto_pull_webhook')
    @patch('otterwiki.repomgmt.get_repo_manager')
    def test_secure_mode_webhook_accepts_hmac_hash(
        self,
        mock_get_repo_manager,
        mock_auto_pull_webhook,
        app_with_user,
        admin_client,
        test_data,
    ):
        """Test that secure mode accepts HMAC hash."""
        mock_repo_manager = MagicMock()
        mock_repo_manager.auto_pull_webhook.return_value = True
        mock_get_repo_manager.return_value = mock_repo_manager

        # Enable pull (auto-sets flag to True — secure mode)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        hmac_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        rv = admin_client.post(f"/-/api/v1/pull/{hmac_hash}")
        assert rv.status_code == 200

    def test_secure_mode_webhook_rejects_legacy_hash(
        self, app_with_user, admin_client, test_data
    ):
        """Test that secure mode rejects legacy hash."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        legacy_hash = compute_webhook_hash_legacy(test_data['remote_url'])
        rv = admin_client.post(f"/-/api/v1/pull/{legacy_hash}")
        assert rv.status_code == 404

    def test_auto_upgrade_on_enable(
        self, app_with_user, admin_client, test_data
    ):
        """Test that enabling pull auto-upgrades flag to True."""
        # Reset flag to False to simulate fresh/legacy install
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # Enable pull via admin form
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Flag must be True now
        assert app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] == True

    def test_auto_upgrade_on_url_change(
        self, app_with_user, admin_client, test_data
    ):
        """Test that changing URL reactivates flag to True even if manually set back to False."""
        # Enable pull first
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] == True

        # Manually reset flag to False (simulating legacy install)
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # Re-save pull settings with a DIFFERENT URL
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": "git@github.com:other/changed-repo.git",
                "git_remote_pull_private_key": "**********",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # Flag must be True again because URL changed
        assert app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] == True

    def test_one_way_ratchet(self, app_with_user, admin_client, test_data):
        """Test that disabling pull does not reset the flag."""
        # Enable pull — sets flag to True
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] == True

        # Disable pull via form (no pull checkbox = disabled)
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # Flag must still be True — one-way ratchet
        assert app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] == True

    def test_no_upgrade_on_same_url_resave(
        self, app_with_user, admin_client, test_data
    ):
        """Re-saving with unchanged URL should NOT upgrade to secure mode."""
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        # Set back to legacy mode in both app config and database
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False
        from otterwiki.server import db, Preferences

        with app_with_user.app_context():
            entry = Preferences.query.filter_by(
                name='GIT_REMOTE_PULL_URL_SECURE'
            ).first()
            if entry:
                entry.value = "False"
                db.session.commit()

        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": "**********",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == False

        # Clean up: disable pull so subsequent tests start fresh
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

    def test_admin_page_shows_correct_url_legacy_mode(
        self, app_with_user, admin_client, test_data
    ):
        """Test admin page shows legacy hash URL when flag is False."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Override flag to legacy mode for admin display test
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        soup = BeautifulSoup(rv.data.decode(), 'html.parser')
        webhook_input = soup.find(
            'input', {'id': 'git_remote_pull_webhook_url'}
        )
        assert webhook_input is not None

        webhook_url = webhook_input.get('value', '')
        expected_legacy_hash = compute_webhook_hash_legacy(
            test_data['remote_url']
        )
        assert webhook_url != ''
        assert expected_legacy_hash in webhook_url

        # Ensure HMAC hash is NOT in the URL
        hmac_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        assert hmac_hash not in webhook_url

    def test_admin_page_shows_correct_url_secure_mode(
        self, app_with_user, admin_client, test_data
    ):
        """Test admin page shows HMAC hash URL when flag is True."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        soup = BeautifulSoup(rv.data.decode(), 'html.parser')
        webhook_input = soup.find(
            'input', {'id': 'git_remote_pull_webhook_url'}
        )
        assert webhook_input is not None

        webhook_url = webhook_input.get('value', '')
        expected_hmac_hash = compute_webhook_hash(
            app_with_user.config['SECRET_KEY'],
            test_data['remote_url'],
        )
        assert webhook_url != ''
        assert expected_hmac_hash in webhook_url

        # Ensure legacy hash is NOT in the URL
        legacy_hash = compute_webhook_hash_legacy(test_data['remote_url'])
        assert legacy_hash not in webhook_url

    def test_regenerate_checkbox_upgrades_to_secure(
        self, app_with_user, admin_client, test_data
    ):
        """Test that checking regenerate checkbox upgrades to secure mode."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Set back to legacy mode in both app config and database
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False
        from otterwiki.server import db, Preferences

        with app_with_user.app_context():
            entry = Preferences.query.filter_by(
                name='GIT_REMOTE_PULL_URL_SECURE'
            ).first()
            if entry:
                entry.value = "False"
                db.session.commit()

        # POST form with same URL + regenerate checkbox
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_pull_enabled": "True",
                "git_remote_pull_url": test_data['remote_url'],
                "git_remote_pull_private_key": "**********",
                "git_remote_pull_regenerate_webhook": "True",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        # Flag must be True now
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        # Clean up: disable pull
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

    def test_legacy_warning_shown_when_not_secure(
        self, app_with_user, admin_client, test_data
    ):
        """Test that legacy warning is shown when secure flag is False."""
        # Enable pull feature
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200

        # Override flag to legacy mode (config only)
        app_with_user.config['GIT_REMOTE_PULL_URL_SECURE'] = False

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        # Check regenerate checkbox is present
        regenerate_input = soup.find(
            'input', {'name': 'git_remote_pull_regenerate_webhook'}
        )
        assert regenerate_input is not None

        # Check legacy warning text is present
        html_text = soup.get_text()
        assert 'legacy hash' in html_text.lower()

        # Clean up: disable pull
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

    def test_legacy_warning_hidden_when_secure(
        self, app_with_user, admin_client, test_data
    ):
        """Test that legacy warning is hidden when secure flag is True."""
        # Enable pull (auto-sets flag to True)
        rv = self._enable_pull_feature(admin_client, test_data)
        assert rv.status_code == 200
        assert app_with_user.config.get('GIT_REMOTE_PULL_URL_SECURE') == True

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        # Check regenerate checkbox is NOT present
        regenerate_input = soup.find(
            'input', {'name': 'git_remote_pull_regenerate_webhook'}
        )
        assert regenerate_input is None

        # Clean up: disable pull
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

    def test_legacy_warning_hidden_when_pull_disabled(
        self, app_with_user, admin_client, test_data
    ):
        """Test that legacy warning is hidden when pull feature is disabled."""
        # Leave pull disabled (default state)

        # GET admin page
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200

        soup = BeautifulSoup(rv.data.decode(), 'html.parser')

        # Check regenerate checkbox is NOT present
        regenerate_input = soup.find(
            'input', {'name': 'git_remote_pull_regenerate_webhook'}
        )
        assert regenerate_input is None


class TestPreferencesDoNotShadowEnvironment:
    """Test that saving the form without changes does not create
    database preferences that would shadow configuration from
    environment variables or the settings file."""

    def _clear_git_preferences(self, app):
        from otterwiki.server import db, Preferences

        Preferences.query.filter(Preferences.name.like("GIT_%")).delete(
            synchronize_session=False
        )
        db.session.commit()
        # reset to the defaults, simulating a fresh install
        app.config["GIT_WEB_SERVER"] = False
        app.config["GIT_REMOTE_PUSH_ENABLED"] = False
        app.config["GIT_REMOTE_PUSH_URL"] = ""
        app.config["GIT_REMOTE_PUSH_PRIVATE_KEY"] = ""
        app.config["GIT_REMOTE_PULL_ENABLED"] = False
        app.config["GIT_REMOTE_PULL_URL"] = ""
        app.config["GIT_REMOTE_PULL_URL_SECURE"] = False
        app.config["GIT_REMOTE_PULL_PRIVATE_KEY"] = ""

    def _git_preference_names(self):
        from otterwiki.server import Preferences

        return [
            entry.name
            for entry in Preferences.query.filter(
                Preferences.name.like("GIT_%")
            )
        ]

    def test_unchanged_save_creates_no_preferences(
        self, app_with_user, admin_client
    ):
        """Saving the untouched form must not create database entries."""
        self._clear_git_preferences(app_with_user)

        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={"update_preferences": "true"},
            follow_redirects=True,
        )
        assert rv.status_code == 200

        assert self._git_preference_names() == []

    def test_unchanged_save_preserves_env_configuration(
        self, app_with_user, admin_client
    ):
        """With settings configured via environment variables, saving the
        pre-filled form must not copy them into the database."""
        self._clear_git_preferences(app_with_user)
        # simulate configuration via environment variables
        app_with_user.config["GIT_REMOTE_PUSH_ENABLED"] = True
        app_with_user.config["GIT_REMOTE_PUSH_URL"] = TEST_REMOTE_URL
        app_with_user.config["GIT_REMOTE_PUSH_PRIVATE_KEY"] = TEST_PRIVATE_KEY

        # the form is pre-filled with the values from app.config, the
        # private key is masked with the placeholder
        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_push_enabled": "True",
                "git_remote_push_url": TEST_REMOTE_URL,
                "git_remote_push_private_key": "**********",
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        assert self._git_preference_names() == []
        # the configuration is still intact
        assert app_with_user.config["GIT_REMOTE_PUSH_ENABLED"] == True
        assert app_with_user.config["GIT_REMOTE_PUSH_URL"] == TEST_REMOTE_URL

    def test_changed_save_creates_preferences(
        self, app_with_user, admin_client
    ):
        """Actual changes are still written to the database."""
        self._clear_git_preferences(app_with_user)

        rv = admin_client.post(
            ADMIN_REPO_MGMT_URL,
            data={
                "git_remote_push_enabled": "True",
                "git_remote_push_url": TEST_REMOTE_URL,
                "git_remote_push_private_key": TEST_PRIVATE_KEY,
                "update_preferences": "true",
            },
            follow_redirects=True,
        )
        assert rv.status_code == 200

        assert "GIT_REMOTE_PUSH_ENABLED" in self._git_preference_names()
        assert app_with_user.config["GIT_REMOTE_PUSH_ENABLED"] == True

    def test_warning_when_database_overrides_environment(
        self, app_with_user, caplog
    ):
        """update_app_config() warns when a database preference overrides
        a value set via an environment variable."""
        import logging
        import otterwiki.server as server
        from otterwiki.preferences import _update_preference

        self._clear_git_preferences(app_with_user)
        _update_preference("GIT_REMOTE_PUSH_ENABLED", "True", commit=True)
        server.config_from_environment["GIT_REMOTE_PUSH_ENABLED"] = False
        try:
            with caplog.at_level(logging.WARNING):
                server.update_app_config()
        finally:
            del server.config_from_environment["GIT_REMOTE_PUSH_ENABLED"]
            self._clear_git_preferences(app_with_user)

        assert any(
            "GIT_REMOTE_PUSH_ENABLED" in record.message
            and "overridden by the database" in record.message
            for record in caplog.records
        )


class TestPrivateKeyFiles:
    """Test loading the ssh private keys via the *_PRIVATE_KEY_FILE
    settings."""

    @pytest.fixture
    def key_file(self, tmp_path):
        filename = tmp_path / "id_ed25519"
        filename.write_text(TEST_PRIVATE_KEY)
        return str(filename)

    @pytest.fixture
    def config(self, app_with_user, monkeypatch):
        from otterwiki.server import db, Preferences

        Preferences.query.filter(
            Preferences.name.like("GIT_REMOTE_%_PRIVATE_KEY%")
        ).delete(synchronize_session=False)
        db.session.commit()
        # restore the configuration after the test
        for key in [
            "GIT_REMOTE_PUSH_PRIVATE_KEY",
            "GIT_REMOTE_PUSH_PRIVATE_KEY_FILE",
            "GIT_REMOTE_PULL_PRIVATE_KEY",
            "GIT_REMOTE_PULL_PRIVATE_KEY_FILE",
        ]:
            monkeypatch.setitem(app_with_user.config, key, "")
        return app_with_user.config

    @pytest.mark.parametrize("action", ["PUSH", "PULL"])
    def test_key_loaded_from_file(self, config, key_file, action):
        from otterwiki.server import update_app_config

        config[f"GIT_REMOTE_{action}_PRIVATE_KEY_FILE"] = key_file
        update_app_config()
        assert config[f"GIT_REMOTE_{action}_PRIVATE_KEY"] == TEST_PRIVATE_KEY

    def test_configured_key_takes_precedence(self, config, key_file):
        from otterwiki.server import update_app_config

        config["GIT_REMOTE_PUSH_PRIVATE_KEY"] = "configured key"
        config["GIT_REMOTE_PUSH_PRIVATE_KEY_FILE"] = key_file
        update_app_config()
        assert config["GIT_REMOTE_PUSH_PRIVATE_KEY"] == "configured key"

    def test_empty_database_preference_falls_back_to_file(
        self, config, key_file
    ):
        from otterwiki.server import update_app_config, db, Preferences

        config["GIT_REMOTE_PUSH_PRIVATE_KEY_FILE"] = key_file
        db.session.add(
            Preferences(name="GIT_REMOTE_PUSH_PRIVATE_KEY", value="")
        )
        db.session.commit()
        update_app_config()
        assert config["GIT_REMOTE_PUSH_PRIVATE_KEY"] == TEST_PRIVATE_KEY

    def test_missing_file_logs_error(self, config, tmp_path, caplog):
        from otterwiki.server import update_app_config

        config["GIT_REMOTE_PUSH_PRIVATE_KEY_FILE"] = str(tmp_path / "missing")
        update_app_config()
        assert config["GIT_REMOTE_PUSH_PRIVATE_KEY"] == ""
        assert "GIT_REMOTE_PUSH_PRIVATE_KEY_FILE" in caplog.text

    def test_admin_form_shows_placeholder(
        self, config, key_file, admin_client
    ):
        from otterwiki.server import update_app_config

        config["GIT_REMOTE_PUSH_PRIVATE_KEY_FILE"] = key_file
        update_app_config()
        rv = admin_client.get(ADMIN_REPO_MGMT_URL)
        assert rv.status_code == 200
        soup = BeautifulSoup(rv.data.decode(), "html.parser")
        textarea = soup.find("textarea", {"id": "git_remote_push_private_key"})
        assert textarea.text == "**********"
