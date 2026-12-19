#!/usr/bin/env bash
set -euo pipefail
store=/home/tan/store
shutdown_node() {
  trap - TERM INT EXIT
  yarn --daemon stop nodemanager || true
  yarn --daemon stop resourcemanager || true
  hdfs --daemon stop datanode || true
  hdfs --daemon stop namenode || true
}
trap 'exit 0' TERM INT
trap shutdown_node EXIT
if [[ ! -f "$store/name/current/VERSION" ]]; then
  if [[ -n "$(ls -A "$store/name")" || -n "$(ls -A "$store/data")" ]]; then
    echo "Refusing to format existing HDFS files. Inspect the volume." >&2
    exit 1
  fi
  hdfs namenode -format -nonInteractive
fi
hdfs --daemon start namenode
hdfs --daemon start datanode
timeout 140 hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /user/tan /tan65 /tmp
hdfs dfs -chmod 1777 /tmp
yarn --daemon start resourcemanager
yarn --daemon start nodemanager
echo 'Hadoop started. Waiting for one live DataNode and one running NodeManager.'
while true; do
  sleep 10 &
  wait $!
done
