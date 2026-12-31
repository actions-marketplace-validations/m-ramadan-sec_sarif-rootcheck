#!/usr/bin/env bash
# Run from the repository root. The only targets are the two supplied dummy files.
set -euo pipefail
here="$PWD"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
export PYTHONPATH="$here"
for scope in nested root;do
  cd "$here/cases/demo"
  if [[ $scope == nested ]];then cd services/api;fi
  trivy fs --quiet --offline-scan --skip-version-check --disable-telemetry --scanners secret \
    --secret-config "$here/cases/trivy.yaml" -f sarif -o "$out/trivy-$scope.sarif" .
  python3 "$here/cases/path_results.py" "$out/trivy-$scope.sarif"
  semgrep scan --metrics=off --disable-version-check --no-git-ignore --quiet \
    --config "$here/cases/semgrep.yaml" --sarif --output "$out/semgrep-$scope.sarif" .
  python3 "$here/cases/path_results.py" "$out/semgrep-$scope.sarif"
done
