# Draw cloud and hybrid architectures

Use a `cloud` view when the question is where workloads run on AWS, Azure, Google Cloud, an on-premises site, or a combination of them. Use [`deployment`](diagrams.md) for UML execution nodes that are not organized by a cloud provider. Render with the same [local diagram command](diagrams.md).

Draw only confirmed or explicitly proposed topology. Put proposed scope, omitted layers and the reading key in `subtitle`. Include a provider, account, region, network or service only with evidence or a stated design choice. Omit hostnames, addresses, account numbers, tenant identifiers and secrets. Split a large estate by environment, trust boundary or user journey.

The renderer uses labeled boundaries and resources. It does not embed vendor icon packs.

## Source

Write UTF-8 JSON with `type` `cloud`, `title`, nested `nodes` and `edges`. Groups contain `children`. Resources are leaves. Keep stable IDs across views. Use the reader's language for labels.

```json
{
  "type": "cloud",
  "title": "Checkout on AWS",
  "subtitle": "Proposed production path",
  "nodes": [
    {"id": "users", "label": "Customers", "kind": "external", "children": [
      {"id": "browser", "label": "Browser", "kind": "client"}
    ]},
    {"id": "aws", "label": "Production", "kind": "provider", "provider": "aws", "children": [
      {"id": "use1", "label": "us-east-1", "kind": "region", "children": [
        {"id": "vpc", "label": "checkout", "kind": "network", "children": [
          {"id": "alb", "label": "Public entry", "kind": "gateway", "service": "Elastic Load Balancing"},
          {"id": "app", "label": "Private subnet", "kind": "subnet", "children": [
            {"id": "api", "label": "Checkout API", "kind": "service", "service": "Amazon ECS"},
            {"id": "db", "label": "Orders", "kind": "store", "service": "Amazon RDS"}
          ]}
        ]}
      ]}
    ]}
  ],
  "edges": [
    {"from": "browser", "to": "alb", "kind": "public", "label": "HTTPS"},
    {"from": "alb", "to": "api", "label": "HTTP"},
    {"from": "api", "to": "db", "label": "SQL"}
  ]
}
```

Use 1–48 groups and resources, at most 48 edges and at most seven nested levels. Give every sibling either no coordinates or both `row` and `col` from 0 through 15. Omit coordinates to let the renderer place siblings in reading order. Top-level sites stay in one row so on-premises, cloud and partner boundaries remain comparable.

### Groups

| Kind | Use |
| --- | --- |
| `provider` | AWS, Azure or Google Cloud. Requires `provider` of `aws`, `azure` or `gcp`. |
| `account` | AWS account. Only inside AWS. |
| `subscription` | Azure subscription. Only inside Azure. |
| `resource-group` | Azure resource group. Only inside Azure. |
| `project` | Google Cloud project. Only inside Google Cloud. |
| `region` | Provider region. |
| `zone` | Availability zone or Google Cloud zone. |
| `network` | VPC or Azure virtual network. Drawn with a dashed boundary. |
| `subnet` | Subnet. Must sit inside a `network`. |
| `onprem` | Data center, office or other customer-operated site. Keep it outside a provider. |
| `external` | Users, internet, SaaS or a partner system. Keep it outside a provider. |

Skip a layer when it is unknown or irrelevant. Do not invent an account, subscription, project, region or CIDR to fill the nest. A `provider` group cannot sit inside another provider. Place shared identity, DNS or monitoring in the provider that actually hosts it, or in `external` when it is a third party.

### Resources

Every leaf needs `id`, `label` and `kind`:

- `client` — a person, device or external caller
- `gateway` — load balancer, API front door, VPN or interconnect gateway
- `service` — compute, integration or platform runtime
- `store` — database, object store, cache, queue or warehouse treated as persistence

Add optional `service` for the product name, such as `Amazon ECS`, `Azure App Service` or `Cloud Run`. Add optional `provider` only when it matches the enclosing cloud. Keep the resource label as the role in this architecture.

### Links

Each edge connects two distinct resources with `from` and `to`. Optional `label` names the protocol, purpose or interconnect. Optional `kind`:

- `traffic` — default application or platform call, solid arrow
- `public` — internet or public endpoint, solid arrow
- `private` — VPN, dedicated interconnect or other private path, dashed arrow

Connect resources, not groups. Show the direction of the dependency or request. Use a separate sequence diagram when message order matters.

## Provider names

Use the provider's own boundary names.

| Concern | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Tenancy | Account | Subscription, then resource group | Project |
| Network | VPC, subnet | Virtual network, subnet | VPC, subnet |
| Private site link | Site-to-Site VPN, Direct Connect | VPN Gateway, ExpressRoute | Cloud VPN, Cloud Interconnect |
| Typical edge | CloudFront, API Gateway, Elastic Load Balancing | Front Door, Application Gateway, API Management | Cloud Load Balancing, API Gateway |

Name the actual service when it is known. Do not substitute an equivalent from another provider. For a hybrid view, keep the on-premises systems in `onprem`, put each cloud in its own `provider` group, and label the private or public path that joins them. For multi-cloud, draw one `provider` group per cloud and show only the confirmed exchange.

## Review

Inspect the SVG at reading size. Check that each resource sits inside the correct boundary, private links are dashed, labels remain readable and the common path is traceable from the caller to the store. Shorten labels or set `row` and `col` if a nest is crowded. Hand over both JSON and SVG.
