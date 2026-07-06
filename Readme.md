# CatalogRecommend

## What This Project Is

Microsoft Entra Identity Governance requires an administrator to define access packages before anyone can request or be assigned to them. In a tenant with years of accumulated groups and no documentation explaining which ones belong together, deciding what those packages should contain is normally a manual exercise that takes weeks.

CatalogRecommend reads an identity snapshot, an export of users, groups, and group memberships, and produces a governance recommendation instead. It analyzes how consistently each group is held across peer cohorts and turns that pattern into a deployment guide an administrator can review and act on.

## Why This Matters

Organizations adopting Entra Identity Governance usually already have thousands of groups and no record of which ones were designed to work together, which were provisioned as one-off exceptions, and which nobody remembers the purpose of. That gap is not a technical problem. It is the reason IGA rollouts stall, because someone has to manually reconstruct years of undocumented access decisions before a single access package can be published with any confidence. CatalogRecommend exists to do that reconstruction from data that already sits in the tenant, rather than from institutional memory that may no longer exist.

## How It Thinks About Access

The engine asks one question of every group in the tenant: how consistently is this group held by people who share a department and an employment type? That single signal, measured at different frequency bands, produces six categories of finding.

**Baseline access.** A group held by nearly everyone in a cohort becomes a core entitlement in that cohort's standard package.

**Shared access.** A group held consistently across multiple departments is pulled into its own shared package instead of being duplicated in every department package that would otherwise need it.

**Department-specific access.** A group held consistently within one cohort and nowhere else becomes part of that cohort's standard package.

**Specialist sub-teams.** A group held by a real, recurring subset of a cohort, too small to be baseline access but too consistent to be noise, is flagged as a candidate for its own dedicated package. A four-person SOC team inside an eleven-person security department is exactly this case: 36% of the department, well past the noise floor, but nowhere near the majority a standard package would require.

**Policy violations.** Every recommended entitlement is checked against a governance rules file before it is suggested. An assignment that already exists in the tenant but contradicts that policy, a contractor holding an employee-only group, is reported as a violation rather than silently included.

**Privileged and legacy resources.** Groups that grant directory roles, match a known privileged naming pattern, or follow a legacy naming convention are excluded from every standard recommendation and listed separately with the reason.

Nothing in that list is inferred from a group's name alone. Every category is derived from how the group is actually held across real identities.

## Architecture

```
Identity Snapshot (CSV / Microsoft Graph)
                │
                ▼
        Cohort Builder
                │
                ▼
      Frequency Scoring
                │
      ┌─────────┼──────────┐
      ▼         ▼          ▼
 Specialist   Shared     Policy
 Discovery   Package   Validation
              Discovery
      └─────────┼──────────┘
                ▼
    Resource Classification
                │
                ▼
      Deployment Guide (.md)
      Machine Output (.json)
```

See [ARCHITECTURE.docx](./ARCHITECTURE.docx) for the full system design, including why each stage exists and the tradeoffs behind every threshold.

## What It Produces

Every run writes two files from the same result:

- `packages_recommended.json`, a stable, machine-readable payload
- `packages_recommended.md`, a deployment guide a person can read top to bottom and act on directly

CatalogRecommend is a recommendation engine, not an automation engine. It never provisions access automatically, and it never writes to Entra. That boundary is deliberate, not a limitation waiting to be removed. A frequency pattern is evidence that access should exist a certain way, not proof of it, and the decision to publish a package belongs to an identity administrator and a business owner, not to the engine.

## Testing Arc

The engine was tested against three synthetic datasets of increasing size, each one built to validate something the previous size could not exercise.

**23 users, single-department focus.** This dataset validated the full pipeline end to end for the first time: cohort building, frequency scoring, policy validation, and report generation all producing correct output on a small, hand-checkable dataset. At this scale, a naming bug surfaced in how the engine derived suggested package names for specialist sub-teams: the function stripped a group's prefix but did not correctly strip the department name from what remained, producing a garbled suggestion instead of a clean one. The fix corrected how the department token is identified and removed before the remaining group name is used as the suggestion.

**120 users, multiple departments.** This scale introduced cohorts small enough to be realistic but large enough that a privileged group could exist without being one of the most frequently held groups in its cohort. That exposed a real detection gap: privilege classification only ran on groups that had already cleared the frequency scoring thresholds, so a privileged group held by very few people never reached the check at all and was silently miscategorized as low adoption instead of privileged. The fix added an independent privilege re-check that runs against every group in the tenant, not just the ones that survived cohort scoring.

This scale also exposed a deeper structural problem, not just a missed check. The noise filter that excludes groups with too few holders, and the frequency threshold that identifies a specialist sub-team, were implemented as a single combined condition. That made the specialist category mathematically unreachable once a cohort grew past roughly five or six people, because a holder count high enough to represent a real sub-team was also high enough to fail the same check meant to admit it. The fix separated the noise filter from the frequency classification into two independent gates, so a four-person sub-team inside an eleven-person department, or a fourteen-person department, can now be identified correctly regardless of the cohort's overall size.

**250 users, fourteen departments.** This scale was used to deliberately verify both fixes above under conditions closer to a real enterprise tenant, and to exercise shared package discovery against a tenant large enough to produce more than one genuine cluster. Six specialist sub-teams were built into the dataset at varying department sizes, and all six were correctly identified as specialist candidates rather than outliers, confirming the threshold fix held at this scale. Shared package discovery, which clusters groups by how similar their consuming cohorts are rather than by department name, correctly separated one tenant-wide baseline package from three additional clusters, an engineering tooling cluster, a revenue-facing cluster, and an operations-facing cluster, with no overlap between them and no department names given to the engine as a hint.

Each dataset changed the engine, not just the test data. The fixes above are the reason the current thresholds and the two-gate design in the frequency scorer exist.

## Status

Offline CSV mode is complete and tested at all three scales described above. Online mode, which would read the identity snapshot directly from Microsoft Graph instead of a CSV export, is designed with a defined data contract and required permissions already specified, but not yet implemented.

## Non-goals

- Does not automatically grant or revoke access
- Does not replace access reviews
- Does not override business ownership of a package
- Does not infer business intent from group names alone
- Does not recommend privileged groups as standard entitlements
- Does not modify Microsoft Entra directly in offline mode
- Does not attempt to replace role engineering or business governance committees

## Roadmap

- Offline CSV analysis
- Policy validation
- Shared package discovery
- Specialist package recommendations
- Microsoft Graph integration
- Automated access package creation
- JML workflow integration
- AI-assisted entitlement recommendations