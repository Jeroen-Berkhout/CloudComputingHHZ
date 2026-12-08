# Distributed HZZ Analysis

Requires Docker Desktop with Kubernetes enabled.

## Install KEDA (once)
```bash
# KEDA scales the workers on the RabbitMQ queue length
kubectl apply --server-side -f https://github.com/kedacore/keda/releases/download/v2.21.1/keda-2.21.1.yaml
# block until KEDA is running
kubectl wait -n keda --for=condition=Available deployment --all --timeout=180s
```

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
kubectl apply -f worker/deployment.yaml
# autoscaler for the workers (1-8 pods, one waiting task per worker)
kubectl apply -f scaledobject.yaml
```

```bash
kubectl apply -f queue_gen/job.yaml -f aggregate/job.yaml
```

```bash
kubectl logs -f job/aggregate
```

Note: the workers scale on the number of tasks waiting in the `datafiles` queue, checked about every 15 s.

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

## Tear down
```bash
kubectl delete -f scaledobject.yaml -f worker/deployment.yaml -f aggregate/job.yaml -f queue_gen/job.yaml -f rabbitmq.yaml
```
