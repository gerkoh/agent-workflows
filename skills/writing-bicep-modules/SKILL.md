---
name: writing-bicep-modules
description: Use when writing, editing, or reviewing .bicep files in a modular Azure deployment repo — implementing a stubbed module, adding resources, wiring module outputs into main.bicep, or reviewing Bicep for clean/modular structure and correct parameterization
---

# Writing Bicep Modules

## Overview

Every module should trace back to a design source: a plan doc, an ADR, or an
architecture diagram. That source is the truth for resource names, config, and
scope — write the resource, don't invent it. Clean Bicep is small,
single-purpose modules with symbolic names that read like code, not
ARM-decompiler output.

## Design Sources: Diagram and Plan Docs

If the repo keeps an architecture diagram, treat its **latest** version as the
gold standard: resources, subnets/network boundaries, managed identities, data
flow, and which components talk to which external APIs. Older diagram versions
are history — don't design or validate against them.

Before writing or reviewing a module:
1. Check the resource against the current diagram — its subnet placement,
   managed identity, and up/downstream connections must match.
2. Every plan doc's resource list, network topology, and identity wiring must
   agree with the diagram. If they disagree, the diagram wins — flag or update
   the doc rather than silently following stale text.
3. If a new resource, subnet, or connection isn't on the diagram at all,
   confirm scope before building it — the diagram should be updated (or the
   addition questioned) rather than the module quietly diverging from it.

## Before Writing Any Module

1. Read the matching plan doc end-to-end — exact resource names (e.g.
   `kv-contoso-prod-001`), SKUs, and what is in scope. Don't guess names or
   config the doc already specifies.
2. Apply the parameter rule: only promote a value to a `param` if it varies
   per environment, isn't knowable until another module deploys, or is
   Azure-generated. Everything else (fixed resource names, pinned SKUs) is a
   `param ... = 'default'` with the doc's value as default, or a literal if
   truly invariant.
3. Check for an existing resource the doc says to *carry over* (e.g. a
   storage account) — use the `existing` keyword, never recreate it.

## Naming: Symbolic Names vs Resource Names

Two different things, don't conflate them:

| | Example | Rule |
|---|---|---|
| Bicep symbolic name (left of `resource X 'type@ver'`) | `keyVault`, `acaEnvironment` | camelCase, short, describes the resource's role in *this* module — never includes the type or a `_resource` suffix |
| Azure resource name (the `name:` property) | `kv-contoso-prod-001` | kebab-case, taken verbatim from the plan doc, exposed as a `param` with that value as default |

**Anti-pattern — ARM-portal-export output:** names like
`virtualNetworks_subnets_apps_name_resource`, and subnets declared *twice* —
once inline in `properties.subnets[]` and again as standalone
`Microsoft.Network/virtualNetworks/subnets` child resources. That duplication
either silently no-ops or fights itself on redeploy, and the export-style name
says nothing about the resource's role. When you touch such a file, fix it:
keep subnets in exactly one place (prefer standalone `.../subnets` child
resources when other modules need to reference a specific subnet; inline is
fine only if nothing else depends on an individual subnet).

## Naming Paired/Related Params So They Read Together

When two or more params describe the same concept from different angles
(e.g. a subset of items that get a policy, plus a setting for that policy),
name them so the relationship is obvious from the names alone — don't just
prefix each with a shared adjective.

**Anti-pattern:** `shortRetentionBlobContainerNames` + `shortRetentionDays`.
`shortRetention` reads as an adjective bolted onto two unrelated nouns — it
doesn't say *which* containers this is a subset of, or that `Days` is the
retention window rather than some other duration (age, delay, TTL).

**Fix:** `blobContainerNamesWithRetentionPolicy` + `retentionDays`.
- `blobContainerNamesWithRetentionPolicy` reads as a sentence and tells you it
  is a subset of the module's `blobContainerNames`, and *why*.
- `retentionDays` needs no prefix: the module has one retention policy, so it
  unambiguously pairs with the container-list param next to it.

Rule of thumb: read the param name back as a short English phrase. If it
doesn't say what the value *is* and, for a paired param, how it relates to its
sibling, rename it.

## Module Structure

```bicep
// docs/plan/storage.md
// <one-line summary of what this module owns and why>

@description('...')
param location string

@description('...')
param keyVaultName string = 'kv-contoso-prod-001'   // literal from the plan doc

resource keyVault 'Microsoft.KeyVault/vaults@<latest-stable>' = {   // the version the linter accepts
  name: keyVaultName
  location: location
  properties: { ... }
}

output keyVaultName string = keyVault.name
```

Rules:
- **Header comment citing the source doc** — it's how a reader finds the
  design rationale. Don't skip it.
- **One module = one concern** (storage, key vault, DNS zones, private
  endpoints are separate files even though they're related). Don't merge two
  docs' worth of resources into one file.
- **`@description()` on every param** — except a repetitive,
  self-explanatory group (e.g. one `<app>ContainerName` + `<app>ImageTag` pair
  per sibling resource). For those, put one grouped comment above the block
  instead: a dozen near-identical descriptions that restate the param name add
  noise, not clarity. Every conceptually distinct param (location, resource
  IDs, single-purpose flags) still gets its own `@description()`.
- **Output what downstream modules/`main.bicep` need** (name, ID, URI,
  connection values). Check `main.bicep` and sibling modules for `.outputs.`
  references you need to satisfy.
- **Don't add an output nothing consumes.** Outputs added "just in case" bloat
  the module and hide which ones matter. Before finishing, grep `main.bicep`
  and sibling modules for `<moduleName>.outputs.<thing>`; delete any output
  with no reference. A typical case: a new param mirrored straight into an
  output (`output retentionDays int = retentionDays`) when the value only ever
  flows *into* the module from `main.bicep`, never back out.
- **In `main.bicep`, don't give a param a default if its value must come
  from the environment's `.bicepparam` file.** A default silently masks a
  forgotten value in `dev.bicepparam` or `prod.bicepparam` — the deployment
  "succeeds" with the default instead of failing loudly. Declare it bare in
  `main.bicep` and set it in every `.bicepparam`:
  ```bicep
  // main.bicep — no default; every .bicepparam must set these
  param blobContainerNamesWithRetentionPolicy array
  param retentionDays int
  ```
  ```bicep
  // parameters/dev.bicepparam and parameters/prod.bicepparam
  param blobContainerNamesWithRetentionPolicy = [
    'uploads'
    'exports'
  ]
  param retentionDays = 7
  ```
  A `.bicepparam` that omits a bare param fails `az bicep build-params` with
  BCP258 — which is the point: a missing per-environment value surfaces at
  build time instead of a stale default deploying silently.

  **Leaf modules may keep a default only if they are also deployed
  standalone.** If a leaf-module param exists *solely* as a pass-through for a
  value `main.bicep` already threads in from `.bicepparam`, a module default is
  a second source of truth that drifts from the `.bicepparam` values and only
  fires in a case that never happens. Make it bare too:
  ```bicep
  // modules/apim.bicep — only ever deployed via main.bicep
  @description('Rate limit and quota per API, keyed like backendUrls. Set per environment in .bicepparam.')
  param rateLimits object
  ```
- **Don't parameterize a toggle the doc says must stay sequenced.** If the
  plan says public-access lockdown is a *later deployment* (after private
  endpoints exist), hardcode `publicNetworkAccess: 'Enabled'` today with a
  comment citing the doc, rather than a `param disablePublicAccess bool` that
  lets someone skip the private-endpoint step.
- **API versions come from the linter, never from memory** — see
  "API Versions: Latest Stable, Checked by the Linter" below.
- **A short comment per resource block**, e.g.
  `//! <Resource type> <resource-name from the plan doc>`.

## API Versions: Latest Stable, Checked by the Linter

Production Bicep uses the newest **stable** API version of every resource type
— new, child and `existing` resources alike. Never write a version from memory
or copy one from an example or another resource type; they go stale. Never use
a `-preview` version unless the user asks for a feature that only exists in
preview.

The Bicep linter enforces this, but its rule is off by default:

1. **Make sure the rule is on.** If the repo has no `bicepconfig.json`, create
   one at the repo root with exactly this. If one exists, add only this rule
   and keep everything else. Tell the user either way.
   ```json
   {
     "analyzers": {
       "core": {
         "rules": {
           "use-recent-api-versions": { "level": "error", "maxAgeInDays": 0 }
         }
       }
     }
   }
   ```
   `maxAgeInDays: 0` accepts only the most recent stable version, and rejects
   previews when a stable version exists. The default (730) lets versions
   up to two years old, and recent previews, through.
2. **Lint every file you touched** before calling the module done:
   `az bicep lint --file <file>` (or `bicep lint --pattern './**/*.bicep'`).
   It exits 1 on any of these errors, and so does `az bicep build`.
3. **Fix each `use-recent-api-versions` error** with the version the message
   lists under "Acceptable versions".
4. **Treat a BCP081 warning as a failure too** ("Resource type ... does not
   have types available"). That is how a mistyped or made-up version shows up:
   the recency rule skips it and lint still exits 0. Replace it with the
   version the linter accepts.

"Most recent" comes from the type data shipped with the Bicep CLI, so an old
CLI accepts old versions: run `az bicep upgrade` first.

## Repeated, Near-Identical Resources — Config Array + `for` Loop

If the plan describes N ≥ 3 sibling resources of the same type that differ
only in a handful of fields (per-app identity, image tag, cpu/memory, scale,
ingress — e.g. a set of Container Apps), do not copy-paste N blocks.
Copy-pasted blocks drift (one app's scale rule gets tweaked, the rest don't)
and bury the real differences in boilerplate.

Instead:
1. Declare one `var <name>Config = [ { key: ..., ... }, ... ]` near the top,
   one object per resource, holding exactly the fields that differ or are
   worth tweaking later. This array *is* where a future editor changes scale
   or resources; everything below it is mechanical.
2. Declare the resource once with `= [for item in <name>Config: { ... }]`.
3. For optional per-resource blocks (e.g. ingress on only one app), branch
   with `item.someField != null ? { ... } : null` inside the loop rather than
   a separate resource block for the exception.
4. Outputs from a resource loop must not assume array order. Build
   `var <name>Keys = [for item in <name>Config: item.key]` and index with
   `indexOf(<name>Keys, 'theKey')`, so reordering the config can't silently
   swap which output points at which resource.

The params-vs-vars rule still holds: identity IDs and image tags stay
`param`s (they vary per environment); cpu/memory/scale defaults the doc says
to "adjust once measured" are `var`s in the config array.

## Many-to-Many Grants (App × Role) — Keyed Maps + `flatten`/`map`

RBAC modules eventually need N apps each granted M roles, possibly a
different M per app. Don't model this as a flat list with a repeated row per
extra role — adding a role means duplicating the app's principal ID on a new
line, which is easy to typo or desync.

Keep two small **objects keyed by the same app key** used in the sibling
modules, and combine them:

```bicep
// Built-in role definition IDs, keyed by the role name used in *RolesByApp below.
var roleDefinitionIds = {
  AcrPull: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-...')
  SecretsUser: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-...')
}

// Principal ID per app — the one place that maps app -> identity.
var principalIdsByApp = {
  api: apiIdentityPrincipalId
  worker: workerIdentityPrincipalId
}

// Roles each app needs on THIS scope target. Add a role name to grant it.
var acrRolesByApp = {
  api: ['AcrPull', 'SecretsUser']
  worker: ['AcrPull']
}

// Flatten {app: [roles]} into one row per (app, role) grant.
// A nested `for` is rejected (BCP138: "For-expressions are not supported in
// this context"), even split across two vars, so use map() + lambda for the
// inner loop and flatten() the array-of-arrays.
var acrRoleAssignments = flatten(map(items(acrRolesByApp), app => map(app.value, role => {
  principalId: principalIdsByApp[app.key]
  roleDefinitionId: roleDefinitionIds[role]
})))

resource acrRoleAssignmentsRes 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for assignment in acrRoleAssignments: {
    name: guid(acr.id, assignment.principalId, assignment.roleDefinitionId)
    scope: acr
    properties: {
      roleDefinitionId: assignment.roleDefinitionId
      principalId: assignment.principalId
      principalType: 'ServicePrincipal'
    }
  }
]
```

Why two objects instead of one list: *which identity* and *which roles*
change for different reasons at different times. Adding a role never touches
the principal lookup, and onboarding an app's identity never touches its
roles. A reviewer can audit "what can `api` do" from the roles object alone.

**One flatten + loop per scope target.** `scope:` on an extension resource
must resolve to a single resource symbol per loop. You cannot mix roles
scoped to the registry and roles scoped to Key Vault in one loop. Split by
target — `acrRolesByApp` → loop scoped to `acr`, `keyVaultRolesByApp` → loop
scoped to `keyVault` — reusing the same `principalIdsByApp` and
`roleDefinitionIds` maps.

## Wiring Modules Together

`main.bicep` composes modules by passing one module's `outputs` as another's
`params` — never by hardcoding a resource ID a module already outputs. Follow
a dependency order such as: networking → identity → storage/Key Vault →
DNS/private endpoints → monitoring → app environment → apps. When a param is
manual today only because an upstream module is still a stub, say so in a
comment next to it, and remove the param once that module is implemented and
wired.

## Quick Reference — Before Marking a Module Done

- [ ] Placement and wiring match the current architecture diagram; doc
      updated if it disagreed
- [ ] Header comment cites the source doc
- [ ] Resource names match the doc exactly (no invented names)
- [ ] Symbolic names are camelCase and role-based, not `Type_name_resource`
- [ ] No resource declared twice (inline + standalone)
- [ ] Every distinct param has `@description()`; repetitive groups get one
      grouped comment
- [ ] Only environment-varying / not-yet-knowable values are `param`s
- [ ] `existing` used for carried-over resources, never recreated
- [ ] Outputs cover what consumers need — and nothing unconsumed (grep
      `.outputs.` for this module)
- [ ] Per-environment params in `main.bicep` have no default and are set in
      every `.bicepparam`
- [ ] A leaf module deployed only via `main.bicep` doesn't duplicate a
      `.bicepparam`-driven param with its own default
- [ ] `bicepconfig.json` has `use-recent-api-versions` at `error` with
      `maxAgeInDays: 0`, and `az bicep lint` passes with no BCP081 warnings
- [ ] 3+ near-identical sibling resources use a config array + `for` loop
- [ ] App × role grants use keyed `principalIdsByApp` / `*RolesByApp` maps +
      `flatten(map(...))`; one loop per scope target
- [ ] Paired params read as a coherent phrase

## Common Mistakes

| Mistake | Fix |
|---|---|
| Copying ARM-export symbolic names (`resource_type_name_resource`) | Rename to a short camelCase role name (`keyVault`, `natGateway`) |
| Declaring a child resource both inline and standalone | Pick one location; delete the other |
| Hardcoding a resource name instead of reading the plan doc | Grep the docs for the resource before naming it |
| Adding a param for something the doc says must be sequenced, not toggled | Hardcode the value; comment why, citing the doc |
| Forgetting outputs a sibling module/`main.bicep` needs | Grep for `.outputs.` on this module |
| Recreating a carried-over resource | `resource x '...' existing = { name: ... }` |
| Copy-pasting a resource block N times | Config array + `[for item in config: {...}]`; index outputs via `indexOf(keys, ...)` |
| Near-identical `@description()` on every param in a per-app group | One grouped comment above the block |
| App × role grants as a flat list with a duplicated principal per role | Two keyed maps + `flatten(map(...))`; nested `for` hits BCP138 |
| An output that mirrors a value nothing downstream reads | Delete it if grep finds no consumer |
| A `main.bicep` default for a per-environment value | Bare param; set it in every `.bicepparam` so a gap fails with BCP258 |
| A leaf-module default for a value only ever supplied via `.bicepparam` | Bare param, so `.bicepparam` is the single source of truth |
| API version from memory or copied from an example | Lint with `use-recent-api-versions` (`maxAgeInDays: 0`); use the version it lists |
| A `-preview` API version in production Bicep | The latest stable one, unless the user asked for a preview-only feature |
| Paired params sharing only an adjective prefix | Names that read as a phrase (`blobContainerNamesWithRetentionPolicy` + `retentionDays`) |
