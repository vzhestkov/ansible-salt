#!/bin/bash

UYUNI_ANSIBLE_IMAGE=registry.opensuse.org/home/vizhestkov/ansible-image/containerfile/uyuni/server-ansible

TZ=$(timedatectl show --va -p Timezone)

/usr/bin/podman run --rm -d \
    --cgroups=no-conmon \
    --sdnotify=conmon \
    --security-opt label=type:container_init_t \
    --name uyuni-ansible \
    --hostname uyuni-ansible.mgr.internal \
    --network-alias ansible \
    --network uyuni \
    -v etc-salt:/etc/salt-server \
    -v srv-salt:/srv/salt \
    -v run-salt-master:/run/salt/master \
    -v cache-salt:/var/cache/salt \
    -v ansible-playbooks:/home/ansible/playbooks \
    -e TZ=${TZ} \
    ${UYUNI_ANSIBLE_IMAGE}
