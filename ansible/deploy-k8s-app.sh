#!/bin/bash
# NOT USED by the pipeline since M0-13 (no EC2/Kubernetes deploy). Kept only as a record; nothing runs it.
set -e

APP="web-project"
IMAGE="${1:-rhamzax/web-project:v1}"   # Jenkins passes the image it just pushed
CONTAINER_PORT=3000                     # frontend image listens on 3000 (80 for the combined image)
SECRET="backend-env"
ENV_FILE="/root/backend.env"

# Setup: Minikube (--driver=none) stores its kubeconfig under root
if [ -f /root/.kube/config ]; then
  export KUBECONFIG=/root/.kube/config
fi
if command -v kubectl >/dev/null 2>&1; then
  KUBECTL="kubectl"
else
  KUBECTL="minikube kubectl --"
fi

# 1. Verify cluster connectivity and display node status
echo "=== 1. Cluster connectivity ==="
$KUBECTL cluster-info
$KUBECTL get nodes

# 2. Create the application deployment using the Docker Hub image
echo "=== 2. Create deployment ==="
# Load backend API keys into a Kubernetes Secret (kept out of the image)
if [ -f "$ENV_FILE" ]; then
  $KUBECTL create secret generic "$SECRET" --from-env-file="$ENV_FILE" \
    --dry-run=client -o yaml | $KUBECTL apply -f -
  rm -f "$ENV_FILE"
fi
if $KUBECTL get deployment "$APP" >/dev/null 2>&1; then
  echo "Deployment $APP already exists, updating image"
  $KUBECTL set image deployment/"$APP" "*=$IMAGE"
else
  $KUBECTL create deployment "$APP" --image="$IMAGE"
fi
if $KUBECTL get secret "$SECRET" >/dev/null 2>&1; then
  $KUBECTL set env deployment/"$APP" --from=secret/"$SECRET"
fi

# 3. Expose the deployment externally as a NodePort service
echo "=== 3. Expose as NodePort ==="
if $KUBECTL get service "$APP" >/dev/null 2>&1; then
  echo "Service $APP already exists"
else
  $KUBECTL expose deployment "$APP" --type=NodePort --port=80 --target-port=$CONTAINER_PORT
fi

# 4. Scale the deployment to 3 replicas
echo "=== 4. Scale to 3 replicas ==="
$KUBECTL scale deployment "$APP" --replicas=3
$KUBECTL rollout status deployment/"$APP" --timeout=600s

# 5. Display execution verification
echo "=== 5. Verification ==="
$KUBECTL get pods -o wide
$KUBECTL get deployments -o wide
$KUBECTL get services
