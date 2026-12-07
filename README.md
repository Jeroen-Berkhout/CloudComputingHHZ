# Distributed HZZ Analysis
---

Requires Docker Desktop with Kubernetes enabled.
Run this in the dir with the files. 
## Build
```bash
docker context use desktop-linux
docker build -t hzz-queue-gen queue_gen/
docker build -t hzz-worker worker/
docker build -t hzz-aggregate aggregate/
```

## Run
```bash
kubectl apply -f rabbitmq.yaml
kubectl apply -f worker/deployment.yaml
kubectl apply -f queue_gen/job.yaml -f aggregate/job.yaml
kubectl logs -f job/aggregate
```

## Get the plot
```bash
kubectl cp $(kubectl get pod -l job-name=aggregate -o jsonpath='{.items[0].metadata.name}'):/HZZ_mass.png ./HZZ_mass.png
```

## Run again
```bash
kubectl delete -f queue_gen/job.yaml -f aggregate/job.yaml
kubectl apply -f queue_gen/job.yaml -f aggregate/job.yaml
```

## Tear down
```bash
kubectl delete -f worker/deployment.yaml -f aggregate/job.yaml -f queue_gen/job.yaml -f rabbitmq.yaml
```
