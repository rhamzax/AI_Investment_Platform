#!/bin/sh
# NOT USED by the pipeline since M0-13 (no EC2/Kubernetes deploy). Kept only as a record; nothing runs it.
set -e
apt-get update -qq && apt-get install -y -qq openssh-client > /dev/null
pip install -q ansible-core
cp /work/key.pem /tmp/key.pem && chmod 600 /tmp/key.pem
printf "[test]\nansible-node2 ansible_host=%s ansible_ssh_user=ubuntu ansible_ssh_private_key_file=/tmp/key.pem\n" "$SERVER_IP" > /tmp/hosts
export ANSIBLE_HOST_KEY_CHECKING=False
cd /work
for i in $(seq 1 30); do
  ansible -i /tmp/hosts test -m ping && break
  echo "Waiting for SSH on new server... ($i/30)"; sleep 10
done
ansible-playbook -i /tmp/hosts "$1" -e "image=$IMAGE backend_image=$BACKEND_IMAGE"
