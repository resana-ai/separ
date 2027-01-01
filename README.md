<p align="center"><img src="apps/web/public/reference/mark.svg" alt="Separ" width="64" height="64"></p>

<h1 align="center">Separ</h1>

<p align="center"><strong>Read the fine print before you say yes</strong></p>

A higher salary might come with longer hours or a shorter notice period. Use Separ to compare up to four offers, flag contract language worth discussing and turn the differences into specific questions for your next conversation.

<p align="center">
<a href="docs/guide/en/features.md"><img src="docs/guide/badges/features.svg" alt="14 Guides" height="28"></a>
<a href="docs/guide/en/interfaces.md#http-operations"><img src="docs/guide/badges/interfaces.svg" alt="107 API" height="28"></a>
<a href="docs/guide/en/agents.md#registered-workflows"><img src="docs/guide/badges/agents.svg" alt="3 Workflows" height="28"></a>
<a href="docs/guide/en/interfaces.md#mcp-tools"><img src="docs/guide/badges/tools.svg" alt="54 MCP tools" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/kubernetes.svg" alt="3 Workloads" height="28"></a>
</p>

<p align="center">
<a href="DEVELOPMENT.md"><img src="docs/guide/badges/python.svg" alt="Python" height="28"></a>
<a href="docs/guide/en/interfaces.md"><img src="docs/guide/badges/fastapi.svg" alt="FastAPI" height="28"></a>
<a href="docs/architecture/system.json"><img src="docs/guide/badges/postgres.svg" alt="PostgreSQL" height="28"></a>
<a href="docs/guide/en/index.md"><img src="docs/guide/badges/web.svg" alt="Next.js" height="28"></a>
</p>

<p align="center">
<a href="docs/guide/en/index.md">Start here</a> · <a href="docs/guide/en/features.md">Features</a> · <a href="docs/guide/en/agents.md">AI agents</a> · <a href="docs/guide/en/deployment.md#deploy-kubernetes">Kubernetes</a> · <a href="docs/guide/en/deployment.md#deploy-infrastructure">OpenTofu &amp; Terraform</a> · <a href="docs/guide/en/interfaces.md">API and MCP</a> · <a href="docs/explore.html">Interactive manual (open from checkout)</a>
</p>

<p align="center">
<a href="docs/guide/en/features.md">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/journey.png">
  <img src="docs/images/journey.gif" alt="Separ workflow. Review a contract → Compare two to four offers → Ask for better pay" width="100%">
</picture>
</a>
</p>

**1** [Review a contract](docs/guide/en/features.md#topic-review-contract) · **2** [Compare two to four offers](docs/guide/en/features.md#topic-compare-offers) · **3** [Ask for better pay](docs/guide/en/features.md#topic-ask-for-more)

### Inside Separ

Find the clause worth asking about before you sign. Review an offer or contract, calculate pay and severance, and learn your labour rights with cited sources.

[![Separ home in dark mode](docs/images/resana-dark.png)](docs/guide/en/index.md)

## Start with a real task

### Find the clause that changed between offers

Compare two offer versions. Highlight a changed notice period and the date it takes effect. Preserve the original wording, draft a clarification and choose exactly what to share with an adviser.

**[Find a saved offer or start a new contract case.](docs/guide/en/features.md#topic-review-contract)**

![Find a saved offer or start a new contract case.](docs/images/workspace.png)

### Follow the workflow

<p align="center"><img src="docs/guide/figures/guide-review-contract.svg" alt="Review a contract" width="624"></p>

| Step | Guide | How to check your work |
| --- | --- | --- |
| 1 | [Review a contract](docs/guide/en/features.md#topic-review-contract) | Open the clause behind a finding. Replace an unreadable page before relying on it. |
| 2 | [Compare two to four offers](docs/guide/en/features.md#topic-compare-offers) | Compare net pay only when the applicable rules have been reviewed. |
| 3 | [Ask for better pay](docs/guide/en/features.md#topic-ask-for-more) | Read the draft for the requested amount and keep your private minimum out of the message. |

**[Select the Fieldstone Books and Northline Maps offers for comparison.](docs/guide/en/features.md#topic-compare-offers)**

![Select the Fieldstone Books and Northline Maps offers for comparison.](docs/images/workflow.png)

> [!TIP]
> **Every claim is traceable to a clause.** Check the clause number and original wording before using a summary. Compare the start date, currency, notice period and conditions. Take unanswered legal questions to a qualified adviser.

**[Check next week’s reminders for the last day to give notice.](docs/guide/en/features.md#topic-reminders)**

![Check next week’s reminders for the last day to give notice.](docs/images/detail.png)

### Turn an offer into a specific request

Enter the hours, gross pay, annual extras and contract length for each offer. Compare them on the same basis, then write down what would change your decision. A draft lets you check the wording before you choose a recipient.

**[Check monthly gross pay and yearly extras. Net pay needs an approved table for the year.](docs/guide/en/features.md#topic-compare-offers)**

![Check monthly gross pay and yearly extras. Net pay needs an approved table for the year.](docs/images/page.png)

## AI agents and human review

<p>
<a href="docs/guide/en/agents.md"><img src="docs/guide/badges/copilot.svg" alt="AI assistant" height="28"></a>
<a href="docs/guide/en/agents.md#access-and-effects"><img src="docs/guide/badges/permissions.svg" alt="Permissions" height="28"></a>
</p>

Open Copilot in the relevant account. Try this request against a record you can inspect.

<p align="center"><img src="docs/guide/figures/ai.svg" alt="Request, assistant and review in Separ" width="624"></p>

> [!NOTE]
> Review the case list I can access in Separ. Group the questions I still need to resolve and flag missing dates. Keep the documents private.

Choose **Review my offer and contract cases** in the workflow guide. The registered agent is `resana.talent_copilot`. This sequence uses registered tools. Compare every cited passage with the uploaded version. An automated note can miss context. Ask a qualified adviser to review unclear terms before making a legal decision.

<details>
<summary>Trace the agent’s tool calls</summary>

```mermaid
sequenceDiagram
    actor Person
    participant Run as Workflow
    participant P0 as Separ
    Person->>Run: separ_cases
    Note over Person,Run: Check account, permissions and inputs
    Run->>P0: list_my_cases
    P0-->>Run: Result or request for review
    Run-->>Person: Inspect the record and any outstanding decision
```

</details>

> [!IMPORTANT]
> Check the active account and workspace before confirming a proposal. If a tool stops at a permission or approval step, inspect the saved record before retrying.

[![The Separ AI guide and example request](docs/images/assistant-guide.png)](docs/guide/en/agents.md)

> [!CAUTION]
> A summary may omit an exception or effective date. Retain both original documents and review the full clause with a qualified person before signing.

**[Draft a request for two remote days a week before choosing a recipient.](docs/guide/en/features.md#topic-letters)**

![Draft a request for two remote days a week before choosing a recipient.](docs/images/context.png)

## System design

Separ keeps the original terms and review notes together. A review is a starting point for questions. Take unresolved contract terms to a qualified adviser. Check the numbers in Shafaf and retain the agreement text in Separ. Use a separate consent step when sharing a case with a reviewer.

[![Separ system architecture, components and data flow](docs/images/system-design.png)](docs/images/system-design.svg)

Open the [architecture explorer](docs/architecture/explore.html) in your checkout. Select a service to follow the request, trace a Copilot review or change replica counts to see how Kubernetes resource requests change.

[Open the vector diagram](docs/images/system-design.svg) · [Diagram source](docs/architecture/system.py) · [Components and data paths](docs/architecture/system.json) · [Rendering instructions](docs/architecture/render.md)

<details>
<summary>Trace an individual request</summary>

```mermaid
flowchart LR
  U["Offer recipient"] --> W["Offer and contract terms"]
  W --> P["Separ API"]
  P --> C["Clause comparison"]
  C --> S[("A negotiation draft")]
  U -. "Connected workflow" .-> A["Resana Copilot"]
  A --> G["Core identity and tool policy"]
  G --> P
  A -. "Optional inference" .-> M["Model router"]
  S --> V["Private cases"]
```

</details>

**107 documented HTTP operations** · **54 MCP tools** · **3 guided workflows** · **14 feature guides**

Use the [interface inventory](docs/guide/en/interfaces.md) to identify the operation and its product. The [interactive reference](apps/web/public/reference/index.html) includes the exported request and response definitions. A registered tool still needs the relevant user's access and an enabled product.

## Install with Docker

<p>
<a href="docs/guide/en/deployment.md#deploy-docker"><img src="docs/guide/badges/docker.svg" alt="Docker Compose" height="28"></a>
</p>

Run these commands in a checkout of this repository with Docker, Compose v2 and Make available. Start Core and copy the development environment template. Use a new data-encryption key, a separate session secret and the client secret issued by Core. Preserve the data key for the lifetime of its records. Rehearse with a fictional contract.

```bash
set -eu
test -f .env || cp .env.example .env
docker compose up --build
```

Open [the development site](http://localhost:3330). Reserve the published host ports `3330`, `9330` when running the complete development stack. Use the same Compose project when reading the logs.

```bash
docker compose ps
docker compose logs --tail=60 web api worker
```

[Deployment guide](docs/guide/en/deployment.md) · [First workflow](docs/guide/en/features.md) · [Developer setup](DEVELOPMENT.md)

## Kubernetes and Helm

<p>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/helm.svg" alt="Helm" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/kubernetes.svg" alt="Separ Helm chart and 3 workloads" width="624"></p>

The [separ chart](deploy/helm/separ/Chart.yaml) describes 3 application components. Inspect its [values](deploy/helm/separ/values.yaml) and render a preview before selecting an environment.

```bash
set -eu
umask 077
chart=deploy/helm/separ
helm lint "$chart"
preview=$(mktemp)
helm template separ "$chart" --namespace resana > "$preview"
grep '^kind:' "$preview" | sort | uniq -c
printf 'Review %s locally\n' "$preview"
```

| Chart key | Enabled | Replicas | CPU request | Memory request | Autoscaling |
| --- | --- | --- | --- | --- | --- |
| `components.web` | Yes | 3 | 100m | 192Mi | HPA 3–10 |
| `components.api` | Yes | 3 | 250m | 256Mi | HPA 3–20 |
| `components.worker` | Yes | 2 | 250m | 256Mi | Off |

At the chart minimum, 8 application pods request 1.55 CPU cores and 1,856 MiB of RAM. [Compare replica counts](docs/explore.html?lang=en#kubernetes) in the downloaded guide and export the estimate as JSON.

The table shows requests per replica and the chart’s autoscaling range. A dash means the value is unspecified. KEDA workloads require its operator and event sources.

> [!WARNING]
> Allow capacity for data services, system pods and overlapping replicas during a rollout. Keep cluster credentials and production values out of the checkout.

Check access to one synthetic case with its owner before and after a worker restart. Confirm an unrelated account sees no document. Keep case content and signed media links out of workload logs.

## Ansible release checks

<p>
<a href="docs/guide/en/deployment.md#deploy-ansible"><img src="docs/guide/badges/ansible.svg" alt="Ansible" height="28"></a>
</p>

Use [the release playbook](deploy/ansible/release.yml) from the product checkout. The initial check leaves the cluster unchanged. Prepare an absolute, private values file for your target environment.

```bash
python3.13 -m venv .release-venv
. .release-venv/bin/activate
python -m pip install ansible==13.8.0
ansible-galaxy collection list kubernetes.core
helm version --short
ansible-playbook -i localhost, deploy/ansible/release.yml --check
```

[Review values, rollout and recovery](docs/guide/en/deployment.md) before enabling an install. Choose a single owner for a release. Check the existing state before switching tools.

## OpenTofu, Terraform and GitOps

<p>
<a href="docs/guide/en/deployment.md#deploy-infrastructure"><img src="docs/guide/badges/tofu.svg" alt="OpenTofu" height="28"></a>
<a href="deploy/cloud/preview/main.tf"><img src="docs/guide/badges/terraform.svg" alt="Terraform" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-vagrant"><img src="docs/guide/badges/vagrant.svg" alt="Vagrant" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-flux"><img src="docs/guide/badges/flux.svg" alt="Flux GitOps" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/infrastructure.svg" alt="OpenTofu, Helm and Terraform" width="624"></p>

Compare a local render of the separ chart with the Helm provider. Install Python 3.10+, Helm 3 and one of the two supported engines. Pick one command and set the preview Kubernetes version to match your target.

```bash
python3 deploy/cloud/run.py preview tofu --kube-version 1.35.0
python3 deploy/cloud/run.py preview terraform --kube-version 1.35.0
```

The sample chart renders **24 Kubernetes objects** without test hooks. Open the [OpenTofu guide](docs/explore.html?lang=en&engine=tofu#infrastructure) or [Terraform guide](docs/explore.html?lang=en&engine=terraform#infrastructure) in the checkout to compare the JSON counts, then review the plan with the release owner.

| Path | What it does |
| --- | --- |
| [OpenTofu and Terraform](deploy/cloud/preview/main.tf) | Compare resources by kind with a provider plan. The preview has no writable release. |
| [Remote state](deploy/cloud/release/main.tf) | Prepare a separate stage, review the Kubernetes namespace and lock state before applying a plan. |
| [Vagrant lab](deploy/cloud/Vagrantfile) | Package the chart at HEAD. Compare both engines in an isolated Ubuntu or Debian guest. |
| [Flux GitOps](deploy/cloud/run.py) | Generate a suspended HelmRelease for a reviewed Git source and a namespace-scoped values Secret. |

### Verify a release from GitHub and GHCR

<p>
<a href="docs/releases.md"><img src="docs/guide/badges/ghcr.svg" alt="GHCR" height="28"></a>
<a href=".github/workflows/release.yml"><img src="docs/guide/badges/signatures.svg" alt="Signatures" height="28"></a>
</p>

[Download the release package](https://github.com/resana-ai/separ/releases) · [Browse GitHub Packages](https://github.com/orgs/resana-ai/packages)

Before rolling out Separ, match the signed container images to the Helm chart and Git commit. The [release guide](docs/releases.md) lists the image paths, checksums and verification commands.

[Follow the release, VM and GitOps instructions](docs/guide/en/deployment.md) · [Explore the interactive guide](docs/explore.html#infrastructure)

## Explore the guides

[![Separ interactive manual in dark mode](docs/images/manual-dark.png)](docs/explore.html)

Open `docs/explore.html` from the checkout in your browser. Select a numbered part of the illustration, search for a feature with **Ctrl+K** and follow its links to the relevant API and agent tools. The Markdown editions work directly in the repository.

[English guides](docs/guide/en/index.md) · [Workflow steps](docs/guide/en/agents.md) · [API inventory](docs/guide/en/interfaces.md)

[Docker Compose](docs/guide/en/deployment.md#deploy-docker) · [Helm](docs/guide/en/deployment.md#deploy-kubernetes) · [Ansible](docs/guide/en/deployment.md#deploy-ansible) · [OpenTofu and Terraform](docs/guide/en/deployment.md#deploy-infrastructure) · [Vagrant](docs/guide/en/deployment.md#deploy-vagrant) · [Flux](docs/guide/en/deployment.md#deploy-flux)
