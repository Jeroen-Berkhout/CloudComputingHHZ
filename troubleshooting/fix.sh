#!/bin/sh
# Workaround for Docker Desktop Kubernetes in kind mode, when kube-proxy crash-loops
# with "NodeIPs changed for the node".
#
# Cause: Docker Desktop's cloud-provider-kind sets each node's addresses to IPv4 + IPv6,
# while the node's kubelet sets them to IPv4 only. They keep overwriting each other and
# kube-proxy restarts every time the addresses change.
# Fix: give the kubelet both addresses too, so the node's addresses stop changing.
# Needs re-running if the cluster is reset or recreated.

for node in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do
  docker exec "$node" sh -c '
    v4=$(ip -4 -o addr show eth0 | awk "{print \$4}" | cut -d/ -f1)
    v6=$(ip -6 -o addr show eth0 scope global | awk "{print \$4}" | cut -d/ -f1)
    if [ -z "$v6" ]; then echo "$(hostname): no IPv6 address, skipped"; exit 0; fi
    sed -i "s|--node-ip=[^ \"]*|--node-ip=$v4,$v6|" /var/lib/kubelet/kubeadm-flags.env
    systemctl restart kubelet
    echo "$(hostname): kubelet node-ip set to $v4,$v6"'
done

# restart kube-proxy so it starts with the now stable addresses
kubectl -n kube-system delete pod -l k8s-app=kube-proxy

# Generated fix (instant), this can be fixed more regularly with the kind-cli and a config.yaml, but needs kind-cli installation to run