# -*- coding: utf-8 -*-
# Copyright (c) 2026, Victor Zhestkov <vzhestkov@gmail.com>

DOCUMENTATION = """
    name: uyuni
    author:
      - Victor Zhestkov (@vzhestkov)
    short_description: Uyuni / SUSE Multi-Linux Manager inventory plugin
    description:
        - Retrieves inventory data from the Uyuni Server (or SUSE Multi-Linux Manager) using its HTTP JSON API.
        - Only the systems having the custom info value with the configured key (C(ansible-group) by default)
          set to a non-empty value are added to the inventory.
        - The value of the custom info is split by C(,) and each item allowed as an Ansible inventory group name
          is used as a group the system is added to. The items which are not valid group names are skipped.
        - The retrieved data (hosts and their groups) can be cached, see the C(cache) options.
        - Uses C(auth/login), C(system/getMinionIdMap) and C(system/getCustomValues) API calls.
    options:
        plugin:
            description: Token that ensures this is a source file for the plugin.
            required: true
            choices: ['opensuse.network.uyuni']
        url:
            description:
                - Base URL of the Uyuni Server, for example C(https://uyuni.example.org).
                - The C(/rpc/api) path is appended automatically unless the URL already ends with it.
            required: true
            env:
              - name: UYUNI_URL
        username:
            description:
                - Name of the Uyuni user used to authenticate.
                - If O(username) is not set, the user name is asked interactively at runtime.
                - The user name is needed only when the data is fetched from the server, not when read from the cache.
            env:
              - name: UYUNI_USER
        password:
            description:
                - Password of the Uyuni user used to authenticate.
                - Can be an inline Ansible Vault encrypted value.
                - If neither O(password) nor O(password_file) is set, the password is asked interactively at runtime.
            env:
              - name: UYUNI_PASSWORD
        password_file:
            description:
                - Path to the file containing the password of the Uyuni user (trailing newline is ignored).
                - Used when O(password) is not set. The file should be readable only by the owner.
            type: path
            env:
              - name: UYUNI_PASSWORD_FILE
        ask_password:
            description:
                - Always ask for the password interactively at runtime, ignoring O(password) and O(password_file).
                - Without this option the prompt is shown only when no password is configured.
                - The password is needed only when the data is fetched from the server, not when read from the cache.
            type: bool
            default: false
            env:
              - name: UYUNI_ASK_PASSWORD
        validate_certs:
            description: Whether to validate the TLS certificate of the Uyuni Server.
            type: bool
            default: true
        store_session:
            description:
                - Store the session cookie (C(pxt-session-cookie)) received on the successful authentication
                  and reuse it on the next runs, so the user name and the password are not needed again.
                - The user name and the password are used only if there is no stored session or the server
                  rejects it with the authentication error.
                - When disabled, the session is closed with C(auth/logout) after the data is fetched.
            type: bool
            default: true
        session_file:
            description:
                - Path to the file where the session cookie is stored. The file is created readable only by the owner.
                - Defaults to a file in C(~/.ansible/uyuni_sessions) named after the hash of the O(url).
            type: path
            env:
              - name: UYUNI_SESSION_FILE
        store_credentials:
            description:
                - Store the user name and the password accepted by the server on the successful authentication,
                  so they can be reused by the C(opensuse.network.salt) connection plugin (eauth).
                - The file is created readable only by the owner, the directory is accessible only by the owner.
            type: bool
            default: true
        credentials_file:
            description:
                - Path to the file where the credentials are stored, see O(store_credentials).
                - The same default is used by the C(opensuse.network.salt) connection plugin.
            type: path
            default: ~/.ansible/uyuni_credentials.json
            env:
              - name: UYUNI_CREDENTIALS_FILE
        timeout:
            description: Timeout in seconds for the API requests.
            type: int
            default: 60
        threads:
            description:
                - Number of parallel threads used to request C(system/getCustomValues) for the systems.
                - Set to C(1) to request the systems sequentially.
            type: int
            default: 10
        custom_key:
            description: Key of the custom info value holding the comma separated list of the Ansible groups.
            type: str
            default: ansible-group
        ansible_interpreter_python_fallback:
            description:
                - List of the possible Python interpreters.
                - If set, it is assigned to the C(ansible_interpreter_python_fallback) variable of the C(all) group.
            type: list
            elements: str
    extends_documentation_fragment:
        - inventory_cache
    requirements:
        - requests
        - Uyuni Server or SUSE Multi-Linux Manager with the API accessible
"""

EXAMPLES = """
# uyuni.yml
plugin: opensuse.network.uyuni
url: https://uyuni.example.org
username: ansible
# username and password are optional: if not set, they are asked at runtime
# password is read from the file, if neither password nor password_file is set it is asked at runtime
password_file: ~/.uyuni_password
validate_certs: true
ansible_interpreter_python_fallback:
  - /usr/bin/python3.11
  - /usr/bin/python3
cache: true
cache_plugin: jsonfile
cache_connection: /tmp/uyuni_inventory_cache
cache_timeout: 3600
"""


import getpass
import hashlib
import json
import keyword
import os
import re
import requests
import stat
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor

from ansible.errors import AnsibleError
from ansible.module_utils.common.text.converters import to_native
from ansible.plugins.inventory import BaseInventoryPlugin, Cacheable

from urllib3.exceptions import InsecureRequestWarning

# Ansible group names: letters, digits and underscores, not starting with a digit
VALID_GROUP_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

SESSION_COOKIE = "pxt-session-cookie"


class UyuniAuthError(AnsibleError):
    """The server rejected the credentials or the session."""


class InventoryModule(BaseInventoryPlugin, Cacheable):

    NAME = "opensuse.network.uyuni"

    def verify_file(self, path):
        valid = False
        if super(InventoryModule, self).verify_file(path):
            valid = path.endswith(("uyuni.yml", "uyuni.yaml"))
        return valid

    def _api(self, http, method, path, **kwargs):
        """Call the API and return the unwrapped result."""
        url = f"{self._base_url}/{path}"
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InsecureRequestWarning)
                resp = http.request(
                    method,
                    url,
                    verify=self.get_option("validate_certs"),
                    timeout=self.get_option("timeout"),
                    **kwargs,
                )
        except requests.exceptions.RequestException as exc:
            raise AnsibleError(
                f"Request to Uyuni Server failed ({path}): {to_native(exc)}"
            )
        try:
            data = resp.json()
        except ValueError:
            data = {}
        if resp.status_code == 401:
            raise UyuniAuthError(
                f"Uyuni API call {path} failed (HTTP 401): "
                f"{data.get('message') or resp.reason}"
            )
        if resp.status_code != 200 or not data.get("success"):
            raise AnsibleError(
                f"Uyuni API call {path} failed (HTTP {resp.status_code}): "
                f"{data.get('message') or resp.reason}"
            )
        return data.get("result")

    @classmethod
    def parse_groups(cls, value):
        """Split the custom value by ',' and return the unique valid group names."""
        groups = []
        for item in str(value).split(","):
            item = item.strip()
            if (
                item
                and VALID_GROUP_RE.match(item)
                and not keyword.iskeyword(item)
                and item not in groups
            ):
                groups.append(item)
        return groups

    def _get_username(self):
        """Resolve the user name: option/env, then interactive prompt."""
        username = self.get_option("username")
        if username:
            return username

        if not sys.stdin.isatty():
            raise AnsibleError(
                "No Uyuni username configured and no terminal available to ask for it"
            )
        username = input("Uyuni username: ").strip()
        if not username:
            raise AnsibleError("Uyuni username is empty")
        return username

    def _get_password(self):
        """Resolve the password: option/env, then password file, then interactive prompt."""
        if not self.get_option("ask_password"):
            password = self.get_option("password")
            if password:
                return password

            password_file = self.get_option("password_file")
            if password_file:
                try:
                    mode = os.stat(password_file).st_mode
                    if mode & (stat.S_IRWXG | stat.S_IRWXO):
                        self.display.warning(
                            f"Password file {password_file} is accessible by other users"
                        )
                    with open(password_file, "r") as fd:
                        password = fd.read().rstrip("\r\n")
                except OSError as exc:
                    raise AnsibleError(
                        f"Unable to read password file {password_file}: {to_native(exc)}"
                    )
                if not password:
                    raise AnsibleError(f"Password file {password_file} is empty")
                return password

        if not sys.stdin.isatty():
            raise AnsibleError(
                "No Uyuni password configured and no terminal available to ask for it"
            )
        return getpass.getpass("Uyuni password: ")

    def _session_path(self):
        path = self.get_option("session_file")
        if path:
            return path
        digest = hashlib.sha256(self._base_url.encode()).hexdigest()[:16]
        return os.path.join(
            os.path.expanduser("~/.ansible/uyuni_sessions"), f"{digest}.json"
        )

    def _load_session(self):
        """Return the stored session cookie value for the current URL or None."""
        try:
            with open(self._session_path(), "r") as fd:
                data = json.load(fd)
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("url") != self._base_url:
            return None
        return data.get("cookie") or None

    def _save_session(self, cookie):
        path = self._session_path()
        try:
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as fh:
                json.dump({"url": self._base_url, "cookie": cookie}, fh)
            os.replace(tmp, path)
        except OSError as exc:
            self.display.warning(
                f"Unable to store the Uyuni session in {path}: {to_native(exc)}"
            )

    def _drop_session(self):
        try:
            os.unlink(self._session_path())
        except OSError:
            pass

    def _save_credentials(self, username, password):
        """Store the accepted credentials readable only by the owner."""
        path = self.get_option("credentials_file")
        try:
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as fh:
                json.dump({"username": username, "password": password}, fh)
            os.replace(tmp, path)
        except OSError as exc:
            self.display.warning(
                f"Unable to store the Uyuni credentials in {path}: {to_native(exc)}"
            )

    def _login(self, http):
        """Authenticate with the username and password, store the session cookie."""
        username = self._get_username()
        password = self._get_password()
        self._api(
            http,
            "POST",
            "auth/login",
            json={
                "login": username,
                "password": password,
            },
        )
        if self.get_option("store_credentials"):
            self._save_credentials(username, password)
        if self.get_option("store_session"):
            cookie = http.cookies.get(SESSION_COOKIE)
            if cookie:
                self._save_session(cookie)

    def _query_systems(self, http):
        custom_key = self.get_option("custom_key")
        systems = {}
        minion_map = self._api(http, "GET", "system/getMinionIdMap")
        items = sorted(minion_map.items())

        def get_custom_values(item):
            # Errors are returned (not raised) so they are reported from the main thread
            try:
                return self._api(
                    http, "GET", "system/getCustomValues", params={"sid": item[1]}
                )
            except UyuniAuthError:
                raise
            except AnsibleError as exc:
                return exc

        threads = max(1, min(self.get_option("threads"), len(items)))
        if threads == 1:
            results = map(get_custom_values, items)
            executor = None
        else:
            executor = ThreadPoolExecutor(max_workers=threads)
            results = executor.map(get_custom_values, items)

        try:
            for (minion_id, system_id), custom_values in zip(items, results):
                if isinstance(custom_values, AnsibleError):
                    self.display.warning(
                        f"Unable to get custom values of the system {minion_id} "
                        f"({system_id}): {to_native(custom_values)}"
                    )
                    continue
                self._add_system(
                    systems, minion_id, system_id, custom_values, custom_key
                )
        finally:
            if executor is not None:
                # Do not wait for the queued requests if aborting on an error
                executor.shutdown(wait=True, cancel_futures=True)
        return systems

    def _add_system(self, systems, minion_id, system_id, custom_values, custom_key):
        value = (custom_values or {}).get(custom_key)
        if value is None or not str(value).strip():
            return

        systems[minion_id] = {
            "system_id": system_id,
            "groups": self.parse_groups(value),
        }

    def _fetch_data(self):
        """Query the Uyuni Server, return {minion_id: {"system_id": id, "groups": [...]}}."""
        url = self.get_option("url").rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise AnsibleError("Option 'url' must start with http:// or https://")
        if not url.endswith("/rhn/manager/api"):
            url += "/rhn/manager/api"
        self._base_url = url

        store_session = self.get_option("store_session")
        http = requests.Session()
        try:
            if store_session:
                cookie = self._load_session()
                if cookie:
                    # Reuse the stored session, credentials are asked only if it is rejected
                    http.cookies.set(SESSION_COOKIE, cookie)
                    try:
                        return self._query_systems(http)
                    except UyuniAuthError:
                        self._drop_session()
                        http.cookies.clear()

            self._login(http)
            return self._query_systems(http)
        finally:
            if not store_session:
                try:
                    self._api(http, "POST", "auth/logout")
                except Exception:
                    pass
            http.close()

    def parse(self, inventory, loader, path, cache=True):
        super(InventoryModule, self).parse(inventory, loader, path, cache)
        self._read_config_data(path)

        self.load_cache_plugin()
        cache_key = self.get_cache_key(path)

        use_cache = self.get_option("cache")
        read_cache = use_cache and cache
        update_cache = use_cache and not cache

        systems = None
        if read_cache:
            try:
                systems = self._cache[cache_key]
            except KeyError:
                update_cache = True

        if systems is None:
            systems = self._fetch_data()

        if update_cache:
            self._cache[cache_key] = systems

        python_fallback = self.get_option("ansible_interpreter_python_fallback")
        if python_fallback:
            self.inventory.set_variable(
                "all",
                "ansible_interpreter_python_fallback",
                python_fallback,
            )

        for minion_id, info in systems.items():
            self.inventory.add_host(minion_id)
            self.inventory.set_variable(minion_id, "uyuni_system_id", info["system_id"])
            for group in info["groups"]:
                self.inventory.add_group(group)
                self.inventory.add_child(group, minion_id)
