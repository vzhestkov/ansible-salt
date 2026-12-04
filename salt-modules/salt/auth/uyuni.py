"""
Provide authentication against an Uyuni / SUSE Multi-Linux Manager server.

Credentials are validated with a direct web request to the ``auth.login``
method of the server's HTTP JSON API (``/rhn/manager/api/auth/login``).
The session created by the login is closed again with ``auth.logout`` as
soon as it is not needed any more.

Users are only allowed to run Salt functions on the minions they are able to
reach in Uyuni. When a user is authorized, the module logs in to Uyuni with the
credentials of that user and asks for the systems visible to this user
(``system.getMinionIdMap``). The resulting minion IDs become the target of the
eauth permissions, so a command aimed at any other minion is refused by the
master.

The module is configured in the master configuration:

.. code-block:: yaml

    external_auth:
      uyuni:
        ^url: https://uyuni.example.com
        ^verify_ssl: True
        ^ca_bundle: /etc/pki/trust/anchors/uyuni-ca.pem
        ^timeout: 10
        ^cache_ttl: 60
        ^functions:
          - test.ping
          - pkg.*
          - service.status
        ^user_functions:
          admin:
            - .*
            - '@runner'

``^url``
    Base URL of the Uyuni Server (required).

``^verify_ssl``
    Verify the server certificate. Defaults to ``True``.

``^ca_bundle``
    Path to a CA bundle (or directory) used to verify the server certificate.

``^timeout``
    Request timeout in seconds. Defaults to ``10``.

``^cache_ttl``
    For how many seconds the list of systems visible to a user is cached, to
    avoid querying Uyuni on every request. Defaults to ``60``, ``0`` disables
    the cache.

``^functions``
    Salt functions every authenticated user may run on the systems visible to
    that user in Uyuni. Entries use the usual eauth syntax, including
    functions with ``args``/``kwargs`` restrictions.

``^user_functions``
    Per-user lists replacing ``^functions`` for the given user.

A user without any function list gets no access at all.

Entries of the function lists starting with ``@`` (``@runner``, ``@wheel``,
``@jobs``) are not tied to minions and are passed through unchanged, so grant
them with care: they are not limited to the systems visible in Uyuni.

.. note::
    Do not add user entries directly below ``external_auth:uyuni``. Such
    entries are not limited to the systems visible in Uyuni and are applied
    when a request is authorized with a token and ``keep_acl_in_token`` is not
    enabled on the master. Use ``^functions`` and ``^user_functions`` only.

.. note::
    If Uyuni cannot be queried when the permissions are computed, the user
    gets no permissions. With token authentication the password is not
    available, so set ``keep_acl_in_token: True`` on the master to keep the
    permissions computed at login in the token.

.. note::
    The credentials are sent to the Uyuni Server, so always use an ``https``
    URL.

.. versionadded:: 3006.0
"""

import contextlib
import logging
import time

import requests

log = logging.getLogger(__name__)

__virtualname__ = "uyuni"

API_ROOT = "/rhn/manager/api"
DEFAULT_TIMEOUT = 10
DEFAULT_CACHE_TTL = 60

# Characters which have a meaning in the glob/regex matching Salt applies to
# the keys of the external_auth configuration.
_FORBIDDEN_USERNAME_CHARS = frozenset("*?[]()\\^$|+{}")

_MINIONS_CACHE = {}


class UyuniError(Exception):
    """
    Raised when Uyuni cannot be queried.
    """


def __virtual__():
    return __virtualname__


def _config():
    return __opts__.get("external_auth", {}).get(__virtualname__, {}) or {}


def _valid_username(username):
    return bool(username) and not _FORBIDDEN_USERNAME_CHARS.intersection(username)


class _Client:
    """
    Minimal Uyuni API client keeping one web session.
    """

    def __init__(self, config):
        url = config.get("^url")
        if not url:
            raise UyuniError("'^url' is not configured in external_auth:uyuni")
        self.base_url = url.rstrip("/") + API_ROOT
        self.timeout = config.get("^timeout", DEFAULT_TIMEOUT)
        if not config.get("^verify_ssl", True):
            self.verify = False
        else:
            self.verify = config.get("^ca_bundle") or True
        self.session = requests.Session()

    def request(self, method, path, **kwargs):
        try:
            return self.session.request(
                method,
                self.base_url + path,
                verify=self.verify,
                timeout=self.timeout,
                **kwargs,
            )
        except requests.exceptions.RequestException as exc:
            raise UyuniError(f"request to {self.base_url}{path} failed: {exc}")

    def login(self, username, password):
        """
        Return ``True`` when Uyuni accepts the credentials.
        """
        response = self.request(
            "POST", "/auth/login", json={"login": username, "password": password}
        )
        if response.status_code != 200:
            log.debug(
                "eauth uyuni: login of user %s rejected with HTTP status %s",
                username,
                response.status_code,
            )
            return False
        try:
            return bool(response.json().get("success"))
        except (ValueError, AttributeError):
            return False

    def logout(self):
        try:
            self.request("GET", "/auth/logout")
        except UyuniError as exc:
            log.debug("eauth uyuni: logout failed: %s", exc)

    def minion_ids(self):
        """
        Return the IDs of the minions visible to the logged in user.
        """
        response = self.request("GET", "/system/getMinionIdMap")
        if response.status_code != 200:
            raise UyuniError(
                f"system.getMinionIdMap returned HTTP status {response.status_code}"
            )
        try:
            body = response.json()
            result = body["result"] if body.get("success") else None
        except (ValueError, AttributeError, KeyError, TypeError):
            result = None
        if not isinstance(result, dict):
            raise UyuniError("unexpected reply of system.getMinionIdMap")
        return sorted(result)

    def close(self):
        self.session.close()


@contextlib.contextmanager
def _client(config):
    client = _Client(config)
    try:
        yield client
    finally:
        client.close()


def auth(username, password, **kwargs):  # pylint: disable=unused-argument
    """
    Authenticate ``username`` against the Uyuni Server.

    Returns ``True`` when the server accepts the credentials, ``False``
    otherwise (including any communication error).
    """
    if not _valid_username(username) or not password:
        return False

    try:
        with _client(_config()) as client:
            if not client.login(username, password):
                log.debug("eauth uyuni: login of user %s failed", username)
                return False
            client.logout()
    except UyuniError as exc:
        log.error("eauth uyuni: %s", exc)
        return False

    log.debug("eauth uyuni: user %s authenticated", username)
    return True


def _visible_minions(config, username, password):
    ttl = config.get("^cache_ttl", DEFAULT_CACHE_TTL)
    cached = _MINIONS_CACHE.get(username)
    if ttl and cached and time.monotonic() - cached[0] < ttl:
        return cached[1]

    with _client(config) as client:
        if not client.login(username, password):
            raise UyuniError(f"login of user {username} failed")
        try:
            minions = client.minion_ids()
        finally:
            client.logout()

    if ttl:
        _MINIONS_CACHE[username] = (time.monotonic(), minions)
    return minions


def _is_unrestricted(entry):
    """
    ``@runner``, ``@wheel`` and similar entries are not bound to minions.
    """
    if isinstance(entry, dict):
        return all(str(key).startswith("@") for key in entry)
    return isinstance(entry, str) and entry.startswith("@")


def acl(username, **kwargs):
    """
    Return the permissions of ``username``: the configured functions, limited
    to the minions the user is able to reach in Uyuni.

    An empty list (no access) is returned whenever the permissions cannot be
    determined.
    """
    if not _valid_username(username):
        return []

    config = _config()
    functions = (config.get("^user_functions") or {}).get(username)
    if functions is None:
        functions = config.get("^functions")
    if not functions:
        return []

    password = kwargs.get("password")
    if not password:
        log.debug("eauth uyuni: no password for user %s, access denied", username)
        return []

    try:
        minions = _visible_minions(config, username, password)
    except UyuniError as exc:
        log.error("eauth uyuni: cannot get the systems of user %s: %s", username, exc)
        return []

    result = [entry for entry in functions if _is_unrestricted(entry)]
    targeted = [entry for entry in functions if not _is_unrestricted(entry)]
    if minions and targeted:
        result.insert(0, {"L@" + ",".join(minions): targeted})
    log.debug("eauth uyuni: user %s may reach %d minion(s)", username, len(minions))
    return result
