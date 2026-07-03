# CatalogRecommend

CatalogRecommend analyzes a Microsoft Entra ID identity snapshot and recommends access packages for Microsoft Entra Identity Governance. Instead of manually analyzing thousands of groups and memberships, it discovers baseline access, department-specific entitlements, shared packages, specialist sub-teams, governance policy violations, and resources that should remain outside standard access packages.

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

CatalogRecommend is a recommendation engine, not an automation engine. It never provisions access automatically. Every recommendation is intended for review by identity administrators and business owners before implementation.

## Why this exists

Designing access packages is one of the most time-consuming parts of implementing Microsoft Entra Identity Governance. Organizations often begin with hundreds or thousands of existing groups but little documentation explaining which ones belong together.

CatalogRecommend accelerates that process by analyzing existing identity data and proposing a governance model that administrators can review, refine, and publish. The goal is not to replace governance decisions. It is to reduce the manual effort required to reach them.

## What it produces

Given a CSV export of users, groups, and group memberships, the engine outputs two files:

- `packages_recommended.json`, a machine-readable payload suitable for downstream automation
- `packages_recommended.md`, a deployment guide a human can read top to bottom and act on directly

The guide tells an administrator exactly what to create: which packages, which groups go in each one, which entitlements need business sign-off before publishing, and which existing assignments violate governance policy and need investigation.

## How it thinks about access

Rather than relying on predefined roles or group names, the engine analyzes how entitlements are distributed across peer cohorts and classifies them into governance recommendations. Identities are separated into peer cohorts by department and employment type, then one question is asked of every group in the tenant: how consistently is this group held within each cohort?

That single question, answered at different frequency bands, produces six distinct categories of finding.

**Baseline access.** A group held by nearly everyone in a cohort becomes a core entitlement in that cohort's standard package.

**Shared access.** A group held consistently across multiple departments, not just one, is pulled into its own shared package rather than duplicated everywhere it appears. The engine clusters these by similarity, so a tenant might end up with one corporate-wide baseline package and several smaller shared clusters, such as a set of engineering tools used by every technical team, without anyone hand-coding that boundary.

**Department-specific access.** A group held consistently within one cohort but nowhere else becomes part of that cohort's standard package.

**Specialist sub-teams.** A group held by a real, recurring subset of a cohort, too small to be baseline access but too consistent to be noise, is flagged as a candidate for its own dedicated package rather than folded into the department standard. A four-person SOC team inside an eleven-person security department is a typical example.

**Policy violations.** Every recommended entitlement is checked against a governance rules file before it is suggested. An assignment that exists in the tenant today but contradicts that policy, such as a contractor holding an employee-only group, is reported as a violation rather than silently included.

**Privileged and legacy resources.** Groups that grant directory roles, match a known privileged naming pattern, or follow a legacy naming convention are excluded from every standard recommendation and listed separately with the reason for exclusion.

> **Design principle:** Recommendations are based on observed identity relationships, not manually encoded business roles or descriptive group names.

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

## Status

Offline CSV mode is complete and tested against three synthetic datasets ranging from 26 to 250 users. Online mode, which would read directly from Microsoft Graph, is designed but not yet built.

See [ARCHITECTURE.docx](./ARCHITECTURE.docx) for the full system design.