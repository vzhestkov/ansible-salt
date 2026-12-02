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
        timeout:
            description: Timeout in seconds for the API requests.
            type: int
            default: 60
        custom_key:
            description: Key of the custom info value holding the comma separated list of the Ansible groups.
            type: str
            default: ansible-group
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
cache: true
cache_plugin: jsonfile
cache_connection: /tmp/uyuni_inventory_cache
cache_timeout: 3600
"""


import getpass
import keyword
import os
import re
import requests
import stat
import sys
import warnings

from ansible.errors import AnsibleError
from ansible.module_utils.common.text.converters import to_native
from ansible.plugins.inventory import BaseInventoryPlugin, Cacheable

from urllib3.exceptions import InsecureRequestWarning

# Ansible group names: letters, digits and underscores, not starting with a digit
VALID_GROUP_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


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

    def _fetch_data(self):
        """Query the Uyuni Server, return {minion_id: {"system_id": id, "groups": [...]}}."""
        url = self.get_option("url").rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise AnsibleError("Option 'url' must start with http:// or https://")
        if not url.endswith("/rhn/manager/api"):
            url += "/rhn/manager/api"
        self._base_url = url

        custom_key = self.get_option("custom_key")
        systems = {}

        username = self._get_username()
        password = self._get_password()

        # The session cookie returned by auth/login is kept by the requests session
        http = requests.Session()
        self._api(
            http,
            "POST",
            "auth/login",
            json={
                "login": username,
                "password": password,
            },
        )

        try:
            minion_map = self._api(http, "GET", "system/getMinionIdMap")

            for minion_id, system_id in sorted(minion_map.items()):
                try:
                    custom_values = self._api(
                        http, "GET", "system/getCustomValues", params={"sid": system_id}
                    )
                except AnsibleError as exc:
                    self.display.warning(
                        f"Unable to get custom values of the system {minion_id} "
                        f"({system_id}): {to_native(exc)}"
                    )
                    continue

                value = (custom_values or {}).get(custom_key)
                if value is None or not str(value).strip():
                    continue

                systems[minion_id] = {
                    "system_id": system_id,
                    "groups": self.parse_groups(value),
                }
        finally:
            try:
                self._api(http, "POST", "auth/logout")
            except Exception:
                pass
            http.close()

        return systems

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

        for minion_id, info in systems.items():
            self.inventory.add_host(minion_id)
            self.inventory.set_variable(minion_id, "uyuni_system_id", info["system_id"])
            for group in info["groups"]:
                self.inventory.add_group(group)
                self.inventory.add_child(group, minion_id)
