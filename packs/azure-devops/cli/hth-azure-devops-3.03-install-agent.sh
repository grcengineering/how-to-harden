#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: azure-devops-3.3
#   guide: https://howtoharden.com/guides/azure-devops/#33-secure-agent-pool-configuration
#   profile: L1
#   mode: mutating
#   requires: Windows Git Bash, approved agent distribution and service identity, agent-pool registration permission; VSTS_AGENT_INPUT_* below
# Windows Git Bash. Run inside a verified, unpacked Microsoft Pipelines agent.
# https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/windows-agent
set -euo pipefail

# HTH Guide Excerpt: begin cli-install-agent
# Supply VSTS_AGENT_INPUT_WINDOWSLOGONPASSWORD if the approved account needs it.
if [[ ${1:-} != register-service || $# != 1 ]]; then
  echo 'To register a Windows service, explicitly select register-service.' >&2; exit 2
fi
[[ ${OS:-} == Windows_NT && -f ./config.cmd ]] || { echo 'Windows agent directory required' >&2; exit 2; }
[[ ${VSTS_AGENT_INPUT_URL:-} =~ ^https://dev\.azure\.com/[a-zA-Z0-9-]+/?$ ]] || exit 2
: "${VSTS_AGENT_INPUT_POOL:?approved pool required}" "${VSTS_AGENT_INPUT_AGENT:?agent name required}"
: "${VSTS_AGENT_INPUT_WINDOWSLOGONACCOUNT:?dedicated service account required}" "${VSTS_AGENT_INPUT_TOKEN:?registration PAT required}"
export VSTS_AGENT_INPUT_AUTH=pat
MSYS2_ARG_CONV_EXCL='*' cmd.exe /d /c '.\config.cmd --unattended --runAsService'
# HTH Guide Excerpt: end cli-install-agent
