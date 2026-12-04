# -*- coding: utf-8 -*-
# Copyright (c) 2025, Victor Zhestkov <vzhestkov@gmail.com>

DOCUMENTATION = """
    name: salt
    author:
      - Victor Zhestkov (@vzhestkov)
    short_description: Salt connection plugin
    description:
        - This plugin leverages the ZeroMQ transport of the local salt-master
          to communicate with managed hosts derived from the opensuse.network.salt inventory plugin.
        - The plugin has its own configuration (the options below), the C(ansible_connector) section
          of the salt-master config is not used anymore.
    options:
        file_root:
            description:
                - Directory of the Salt file server used for temporary files which should be pulled by the minions.
                - It must be the root directory of the file environment in use (see O(file_env)).
            type: path
            required: true
            vars:
              - name: ansible_salt_file_root
            env:
              - name: ANSIBLE_SALT_FILE_ROOT
            ini:
              - section: salt_connection
                key: file_root
        file_env:
            description:
                - Salt file environment used to get the temporary files from, instead of C(base).
                - When not set, the default environment (C(base)) is used.
            type: str
            vars:
              - name: ansible_salt_file_env
            env:
              - name: ANSIBLE_SALT_FILE_ENV
            ini:
              - section: salt_connection
                key: file_env
        temp_dir:
            description:
                - Directory name inside of O(file_root) used to store the temporary files for the minions.
                - The user running Ansible must be allowed to create files there.
            type: str
            default: ""
            vars:
              - name: ansible_salt_temp_dir
            env:
              - name: ANSIBLE_SALT_TEMP_DIR
            ini:
              - section: salt_connection
                key: temp_dir
        temp_owner:
            description: Owner (name or numeric id) enforced for the temporary files.
            type: str
            vars:
              - name: ansible_salt_temp_owner
            env:
              - name: ANSIBLE_SALT_TEMP_OWNER
            ini:
              - section: salt_connection
                key: temp_owner
        temp_group:
            description: Group (name or numeric id) enforced for the temporary files.
            type: str
            vars:
              - name: ansible_salt_temp_group
            env:
              - name: ANSIBLE_SALT_TEMP_GROUP
            ini:
              - section: salt_connection
                key: temp_group
        temp_mode:
            description: Octal permissions mode enforced for the temporary files, for example C(0640).
            type: str
            vars:
              - name: ansible_salt_temp_mode
            env:
              - name: ANSIBLE_SALT_TEMP_MODE
            ini:
              - section: salt_connection
                key: temp_mode
        compress:
            description:
                - Use C(gzip) compression on transferring the files in both directions.
            type: bool
            default: false
            vars:
              - name: ansible_salt_compress
            env:
              - name: ANSIBLE_SALT_COMPRESS
            ini:
              - section: salt_connection
                key: compress
        chunk_size:
            description:
                - Size of the chunk used on getting large files from the minion when O(file_recv) is disabled.
            type: int
            default: 100000
            vars:
              - name: ansible_salt_chunk_size
            env:
              - name: ANSIBLE_SALT_CHUNK_SIZE
            ini:
              - section: salt_connection
                key: chunk_size
        file_recv:
            description:
                - Get files from the minions using C(cp.push). Requires C(file_recv) enabled in the salt-master config.
            type: bool
            default: false
            vars:
              - name: ansible_salt_file_recv
            env:
              - name: ANSIBLE_SALT_FILE_RECV
            ini:
              - section: salt_connection
                key: file_recv
        eauth_module:
            description:
                - Salt external authentication module (for example C(pam) or C(file)) used to authenticate to the salt-master.
                - Required when Ansible runs in a different container or under a user which is not allowed to read
                  the salt-master key (otherwise C(salt.exceptions.AuthenticationError) is raised).
                - When not set, the local salt-master key authentication is used.
                - The credentials are taken from O(username) and O(password) (or O(password_file)),
                  the same as used by the C(opensuse.network.uyuni) inventory plugin.
            type: str
            vars:
              - name: ansible_salt_eauth_module
            env:
              - name: ANSIBLE_SALT_EAUTH_MODULE
            ini:
              - section: salt_connection
                key: eauth_module
        username:
            description:
                - User name used for the external authentication, see O(eauth_module).
                - By default the same user as for the C(opensuse.network.uyuni) inventory plugin is used.
            type: str
            vars:
              - name: ansible_salt_username
            env:
              - name: ANSIBLE_SALT_USERNAME
              - name: UYUNI_USER
            ini:
              - section: salt_connection
                key: username
        password:
            description:
                - Password used for the external authentication, see O(eauth_module).
                - By default the same password as for the C(opensuse.network.uyuni) inventory plugin is used.
            type: str
            vars:
              - name: ansible_salt_password
            env:
              - name: ANSIBLE_SALT_PASSWORD
              - name: UYUNI_PASSWORD
            ini:
              - section: salt_connection
                key: password
        password_file:
            description:
                - Path to the file containing the password for the external authentication (trailing newline is ignored).
                - Used when O(password) is not set.
            type: path
            vars:
              - name: ansible_salt_password_file
            env:
              - name: ANSIBLE_SALT_PASSWORD_FILE
              - name: UYUNI_PASSWORD_FILE
            ini:
              - section: salt_connection
                key: password_file
        credentials_file:
            description:
                - Path to the file with the user name and the password stored by the C(opensuse.network.uyuni)
                  inventory plugin after the successful authentication.
                - Used for the external authentication when O(username) and O(password) or O(password_file) are not set.
                - The file must not be accessible by other users.
            type: path
            default: ~/.ansible/uyuni_credentials.json
            vars:
              - name: ansible_salt_credentials_file
            env:
              - name: ANSIBLE_SALT_CREDENTIALS_FILE
              - name: UYUNI_CREDENTIALS_FILE
            ini:
              - section: salt_connection
                key: credentials_file
        token_file:
            description:
                - Path to the file where the salt-master eauth token is stored and reused until it expires.
                - The file is created readable only by the owner.
            type: path
            default: ~/.ansible/salt_eauth_token.json
            vars:
              - name: ansible_salt_token_file
            env:
              - name: ANSIBLE_SALT_TOKEN_FILE
            ini:
              - section: salt_connection
                key: token_file
        master_config:
            description:
                - Path to the salt-master config file used only to connect to the local salt-master.
                - Defaults to the C(master) file in the Salt config directory.
            type: path
            vars:
              - name: ansible_salt_master_config
            env:
              - name: ANSIBLE_SALT_MASTER_CONFIG
            ini:
              - section: salt_connection
                key: master_config
        cache_dir:
            description:
                - Salt master cache directory used to receive the files from the minions.
                - Defaults to C(cachedir) of the salt-master config.
            type: path
            vars:
              - name: ansible_salt_cache_dir
            env:
              - name: ANSIBLE_SALT_CACHE_DIR
            ini:
              - section: salt_connection
                key: cache_dir
    requirements:
        - salt
"""

EXAMPLES = """
# ansible.cfg
[salt_connection]
file_root = /srv/salt
file_env = ansible
temp_dir = .actmp
compress = true
# authenticate with eauth when salt-master key is not readable
eauth_module = pam
username = ansible
password_file = ~/.uyuni_password
"""


import base64
import json
import os
import stat
import time
import tempfile

from ansible import errors
from ansible.plugins.connection import ConnectionBase
from shutil import chown, copyfileobj, move as move_file

HAS_SALT = False
try:
    import salt.client
    import salt.config
    import salt.syspaths
    import salt.utils.gzip_util

    HAS_SALT = True
except ImportError:
    pass


class Connection(ConnectionBase):
    """
    Salt Minion Connection using connection established to Salt Master
    """

    has_pipelining = True
    transport = "opensuse.network.salt"

    def __init__(self, play_context, new_stdin, *args, **kwargs):
        if not HAS_SALT:
            raise errors.AnsibleError("Salt is not available")
        super(Connection, self).__init__(play_context, new_stdin, *args, **kwargs)
        self.host = self._play_context.remote_addr

    @staticmethod
    def _parse_mode(mode):
        if mode is None or mode == "":
            return None
        try:
            return int(str(mode), 8)
        except ValueError:
            raise errors.AnsibleError(
                f"Invalid `temp_mode` option: {mode!r}, octal value expected"
            )

    def _apply_temp_file_attrs(self, path):
        """
        Enforce the configured owner, group and mode (each one is optional)
        """
        owner = self.salt_temp_owner or None
        group = self.salt_temp_group or None
        if owner is not None or group is not None:
            try:
                chown(path, user=owner, group=group)
            except (LookupError, OSError) as exc:
                raise errors.AnsibleError(
                    f"Unable to change owner/group of '{path}': {exc}"
                )
        if self.salt_temp_mode is not None:
            try:
                os.chmod(path, self.salt_temp_mode)
            except OSError as exc:
                raise errors.AnsibleError(f"Unable to change mode of '{path}': {exc}")

    def _load_stored_credentials(self):
        """
        Read the credentials stored by the uyuni inventory plugin
        """
        path = self.get_option("credentials_file")
        try:
            mode = os.stat(path).st_mode
            if mode & (stat.S_IRWXG | stat.S_IRWXO):
                self._display.warning(
                    f"Ignoring credentials file {path}: accessible by other users"
                )
                return None, None
            with open(path, "r", encoding="utf-8") as fd:
                data = json.load(fd)
        except (OSError, ValueError):
            return None, None
        if not isinstance(data, dict):
            return None, None
        return data.get("username"), data.get("password")

    def _load_token(self, eauth):
        """
        Return the stored eauth token if it is still valid
        """
        try:
            with open(self.get_option("token_file"), "r", encoding="utf-8") as fd:
                data = json.load(fd)
        except (OSError, ValueError):
            return None
        if (
            not isinstance(data, dict)
            or data.get("eauth") != eauth
            or data.get("master") != self.salt_opts.get("id", "")
            or not data.get("token")
            or float(data.get("expire") or 0) < time.time() + 60
        ):
            return None
        return data["token"]

    def _save_token(self, eauth, tdata):
        path = self.get_option("token_file")
        try:
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as fh:
                json.dump(
                    {
                        "eauth": eauth,
                        "master": self.salt_opts.get("id", ""),
                        "token": tdata["token"],
                        "expire": tdata.get("expire", 0),
                    },
                    fh,
                )
            os.replace(tmp, path)
        except OSError as exc:
            self._display.warning(f"Unable to store the eauth token in {path}: {exc}")

    def _get_eauth_kwargs(self):
        """
        Build the external authentication arguments for the salt-master calls
        """
        eauth = self.get_option("eauth_module")
        if not eauth:
            return {}

        token = self._load_token(eauth)
        if token:
            return {"token": token}

        username = self.get_option("username")
        password = self.get_option("password")
        password_file = self.get_option("password_file")
        if not password and password_file:
            try:
                with open(password_file, "r", encoding="utf-8") as fd:
                    password = fd.read().rstrip("\r\n")
            except OSError as exc:
                raise errors.AnsibleError(
                    f"Unable to read password file {password_file}: {exc}"
                )
        if not username or not password:
            stored_user, stored_password = self._load_stored_credentials()
            if not username:
                username = stored_user
            if not password and stored_user == username:
                password = stored_password
        if not username:
            raise errors.AnsibleError(
                "`username` option is required when `eauth_module` is set"
            )
        if not password:
            raise errors.AnsibleError(
                "`password` or `password_file` option is required when `eauth_module` is set"
            )

        try:
            import salt.auth

            tdata = salt.auth.Resolver(self.salt_opts).mk_token(
                {"eauth": eauth, "username": username, "password": password}
            )
        except Exception as exc:
            self._display.vvv(f"Unable to get the eauth token: {exc}")
            tdata = None
        if isinstance(tdata, dict) and tdata.get("token"):
            self._save_token(eauth, tdata)
            return {"token": tdata["token"]}
        # Token is not available, authenticate on every call
        return {"eauth": eauth, "username": username, "password": password}

    def _salt_cmd(self, *args, **kwargs):
        """
        Run salt_client.cmd enforcing the external authentication if configured
        """
        kwargs.update(self.salt_eauth_kwargs)
        return self.salt_client.cmd(*args, **kwargs)

    def _connect(self):
        if not HAS_SALT:
            raise errors.AnsibleError("Salt is not available")

        conf_path = self.get_option("master_config") or os.path.join(
            salt.syspaths.CONFIG_DIR, "master"
        )
        self.salt_opts = salt.config.client_config(conf_path)
        self.salt_cache_dir = self.get_option("cache_dir") or self.salt_opts["cachedir"]
        self.salt_file_env = self.get_option("file_env") or None
        self.salt_file_root = (
            self.get_option("file_root")
            or self.salt_opts.get("file_roots", {}).get(
                self.salt_file_env if self.salt_file_env is not None else "base", [None]
            )[0]
        )
        if not self.salt_file_root:
            raise errors.AnsibleError(
                "`file_root` option is required for the opensuse.network.salt connection"
            )
        self.salt_temp_dir = self.get_option("temp_dir") or ""
        self.salt_temp_owner = self.get_option("temp_owner")
        self.salt_temp_group = self.get_option("temp_group")
        self.salt_temp_mode = self._parse_mode(self.get_option("temp_mode"))
        self.salt_compress_files = self.get_option("compress")
        self.salt_pull_chunk_size = self.get_option("chunk_size")
        self.salt_file_recv = (
            self.get_option("file_recv") or self.salt_opts["file_recv"]
        )
        self.salt_eauth_kwargs = self._get_eauth_kwargs()
        self.salt_client = salt.client.LocalClient(mopts=self.salt_opts)
        self._connected = True
        return self

    def exec_command(self, cmd, in_data=None, sudoable=False):
        """
        Run a command on the minion
        """
        super(Connection, self).exec_command(cmd, in_data=in_data, sudoable=sudoable)

        self._display.vvv(f"  EXEC: {cmd} | {in_data}", host=self.host)

        kwarg = None
        if in_data is not None:
            kwarg = {"stdin": in_data}

        ret = self._salt_cmd(self.host, "cmd.run_all", [cmd], kwarg=kwarg)
        if self.host not in ret:
            raise errors.AnsibleError(
                f"Minion {self.host} didn't respond! Check if it's online"
            )

        ret = ret.get(self.host)

        self._display.vvv(f"RETURN: {ret}", host=self.host)

        if not isinstance(ret, dict) or (
            "retcode" not in ret and "stdout" not in ret and "stderr" not in ret
        ):
            raise errors.AnsibleError(
                f"Minion {self.host} didn't respond! Check if it's online"
            )

        return ret["retcode"], ret["stdout"], ret["stderr"]

    def _pull_file(self, src, dst):
        with open(src, "rb") as src_file, tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=".ansible-",
            suffix=".tmp",
            dir=os.path.join(self.salt_file_root, self.salt_temp_dir),
            delete_on_close=False,
            delete=True,
        ) as tmp_file:
            copyfileobj(src_file, tmp_file)
            tmp_file.flush()
            kwarg = {}
            if self.salt_file_env:
                kwarg["saltenv"] = self.salt_file_env
            if self.salt_compress_files:
                kwarg["gzip"] = True
                salt.utils.gzip_util.compress_file(tmp_file)
            else:
                tmp_file.close()
            self._apply_temp_file_attrs(tmp_file.name)
            salt_source_file = os.path.join(
                "salt://", self.salt_temp_dir, os.path.basename(tmp_file.name)
            )
            self._display.vvv(
                f"_PULL_FILE: {tmp_file.name} AS {salt_source_file}", host=self.host
            )
            ret = self._salt_cmd(
                self.host,
                "cp.get_file",
                [
                    salt_source_file,
                    dst,
                ],
                kwarg=kwarg or None,
            )
            if ret.get(self.host) == dst:
                return True
            return False

    def put_file(self, in_path, out_path):
        """
        Transfer a file from local to minion
        """

        super(Connection, self).put_file(in_path, out_path)

        self._display.vvv(f"PUT_FILE: {in_path} TO {out_path}", host=self.host)
        self._pull_file(in_path, out_path)

    def fetch_file(self, in_path, out_path):
        """
        Fetch a file from minion to local
        """

        super(Connection, self).fetch_file(in_path, out_path)

        self._display.vvv(f"FETCH_FILE: {in_path} TO {out_path}", host=self.host)

        minion_cache_file_dir = os.path.join(
            self.salt_cache_dir, "minions", self.host, "files"
        )

        if not os.path.isdir(minion_cache_file_dir):
            os.makedirs(minion_cache_file_dir)

        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=".ansible-",
            suffix=".tmp",
            dir=minion_cache_file_dir,
            delete_on_close=False,
            delete=True,
        ) as tmp_file, open(out_path, "wb") as dst_file:
            tmp_file_name = os.path.basename(tmp_file.name)
            if self.salt_file_recv:
                tmp_file.close()
                ret = self._salt_cmd(
                    self.host,
                    "cp.push",
                    [in_path],
                    kwarg={"upload_path": tmp_file_name},
                )
                self._display.vvv(f"FETCH_FILE: cp.push RETURN: {ret}", host=self.host)
                if ret.get(self.host) is True:
                    tmp_file = open(os.path.realpath(tmp_file.name), "rb")
                    copyfileobj(tmp_file, dst_file)
                    tmp_file.close()
                else:
                    pull_file = True
            else:
                ret = self._salt_cmd(
                    self.host, "hashutil.base64_encodefile", [in_path]
                )
                ret = ret.get(self.host)
                if ret.startswith("VALUE_TRIMMED"):
                    ret = self._salt_cmd(self.host, "file.stats", [in_path])
                    file_stats = ret.get(self.host)
                    self._display.vvv(
                        f"FETCH_FILE: file.stats RETURN: {file_stats}", host=self.host
                    )
                    self._fetch_chunked(
                        file_stats["target"], file_stats["size"], dst_file, tmp_file
                    )
                else:
                    self._display.vvv(
                        f"FETCH_FILE: hashutil.base64_encodefile RETURN SIZE: {len(ret)}",
                        host=self.host,
                    )
                    try:
                        dst_file.write(base64.b64decode(ret))
                    except Exception as exc:  # pylint: disable=broad-except
                        self._display.vvv(
                            f"FETCH_FILE: hashutil.base64_encodefile EXCEPTION: {exc}",
                            host=self.host,
                        )
                        raise errors.AnsibleError(
                            f"Exception while getting file '{in_path}' from {self.host}: {exc}"
                        )

    def _fetch_chunked(self, src_file_path, file_size, dst_file, tmp_file):
        self._display.vvv(
            f"FETCH_CHUNKED: {src_file_path} size: {file_size}", host=self.host
        )
        ret = self._salt_cmd(
            self.host, "temp.file", [], kwarg={"prefix": ".ansible-", "suffix": ".tmp"}
        )
        remote_temp_file = ret.get(self.host)
        self._display.vvv(f"FETCH_CHUNKED: temp.file RETURN: {ret}", host=self.host)
        ret = self._salt_cmd(
            self.host,
            "cmd.run_all",
            [
                (
                    f"gzip -c -k {src_file_path} | base64 - > {remote_temp_file}"
                    if self.salt_compress_files
                    else f"base64 {src_file_path} > {remote_temp_file}"
                )
            ],
        )
        ret = ret.get(self.host)
        self._display.vvv(
            f"FETCH_CHUNKED: ({'compress & ' if self.salt_compress_files else ''}base64) RETURN: {ret}",
            host=self.host,
        )
        ret = self._salt_cmd(self.host, "file.stats", [remote_temp_file])
        temp_file_stats = ret.get(self.host)
        self._display.vvv(
            f"FETCH_CHUNKED: file.stats RETURN: {temp_file_stats}", host=self.host
        )
        temp_file_size = temp_file_stats["size"]
        fetched = 0
        idx = 0
        while fetched < temp_file_size:
            to_request = (
                self.salt_pull_chunk_size
                if (temp_file_size - fetched) > self.salt_pull_chunk_size
                else temp_file_size - fetched
            )
            ret = self._salt_cmd(
                self.host,
                "cmd.run_all",
                [
                    f"dd status=none if={remote_temp_file} count=1 "
                    f"bs={self.salt_pull_chunk_size} skip={idx}"
                ],
            )
            content = ret.get(self.host).get("stdout")
            tmp_file.write(content.encode("utf-8"))
            idx += 1
            fetched += to_request
        tmp_file.flush()
        tmp_file.close()
        local_tmp_file_name = os.path.realpath(tmp_file.name)
        self._display.vvv(
            f"FETCH_CHUNKED: TMP FILE RECEIVED: {local_tmp_file_name}", host=self.host
        )
        tmp_file = open(local_tmp_file_name, "rb")
        base64.decode(tmp_file, dst_file)
        dst_file.flush()
        if self.salt_compress_files:
            real_dst_file_path = os.path.realpath(dst_file.name)
            dst_file.close()
            tmp_file.close()
            dst_file = salt.utils.gzip_util.open(real_dst_file_path)
            tmp_file = open(local_tmp_file_name, "wb")
            copyfileobj(dst_file, tmp_file)
            tmp_file.flush()
            tmp_file.close()
            move_file(local_tmp_file_name, real_dst_file_path)

    def close(self):
        """
        Terminate the connection
        """
        self._connected = False
        self.salt_client.destroy()
        self.salt_client = None
        self.salt_opts = None
        self.salt_eauth_kwargs = {}
