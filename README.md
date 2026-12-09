# Distributed HZZ Analysis

Requires Docker Desktop with Kubernetes enabled in kind mode with 4 nodes.

## Build
```bash
# build images into Docker Desktop so the cluster can use them without a registry
docker context use desktop-linux
docker build -t hzz-queue-gen queue_gen/
docker build -t hzz-worker worker/
docker build -t hzz-aggregate aggregate/
```

## Run
```bash
# message broker
kubectl apply -f rabbitmq.yaml
```
Encouraged to wait until RabbitMQ is running before continuing.
```bash
# 8 workers, spread over the nodes by the scheduler
kubectl apply -f worker/deployment.yaml
```

```bash
kubectl apply -f queue_gen/job.yaml -f aggregate/job.yaml
```

```bash
kubectl logs -f job/aggregate
```

## Get the plot
```bash
# copy the png out of the aggregate pod (it stays alive for an hour after plotting)
kubectl cp $(kubectl get pod -l job-name=aggregate -o jsonpath='{.items[0].metadata.name}'):/HZZ_mass.png ./HZZ_mass.png
```

## Run again
```bash
kubectl delete -f queue_gen/job.yaml -f aggregate/job.yaml
kubectl apply -f queue_gen/job.yaml -f aggregate/job.yaml
```

## Troubleshooting
If the workers can't reach RabbitMQ, check kube-proxy:
```bash
kubectl get pods -n kube-system -l k8s-app=kube-proxy
```
If it shows `CrashLoopBackOff` (logs say "NodeIPs changed for the node"), run:
```bash
sh troubleshooting/fix.sh
```
Re-run it after the cluster is reset.

## Tear down
```bash
kubectl delete -f worker/deployment.yaml -f aggregate/job.yaml -f queue_gen/job.yaml -f rabbitmq.yaml
```

### Test
Double check the python env locations
```bash
/home/{youruser}/.venvs/global/bin/python -m pytest aggregate/test_totals.py -q
```
