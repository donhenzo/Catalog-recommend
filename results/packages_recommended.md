# Access Package Implementation Guide
Generated: 2026-06-30 | Source: offline | Policy validation: Active

## Summary

| | |
|---|---|
| Standard packages to create | 21 |
| Optional sub-packages | 6 |
| Entitlements requiring business review | 8 |
| Policy violations to remediate | 1 |
| Resources excluded from packages | 14 |
| Cohorts skipped (too small) | 10 |

---

## AP_Corporate_Standard

**Corporate Standard**  
Baseline entitlements shared across the entire tenant. Create this package first — all departmental packages inherit from it.

**Why this was proposed:** Entitlements appearing across 17 cohorts spanning 14 departments: Customer Success, Cybersecurity, Data Engineering, Data Science, Facilities, Finance, HR, Legal, Marketing, Operations, Product, QA, Sales, Software Engineering.

**Add these groups:**

✓ `GRP_All_Staff`
✓ `GRP_Company_Email`
✓ `GRP_MFA_Required`
✓ `GRP_VPN_Access`

**Referenced by:**

• `AP_Customer Success_Contractor`
• `AP_Customer Success_Employee`
• `AP_Cybersecurity_Employee`
• `AP_Data Engineering_Employee`
• `AP_Data Science_Employee`
• `AP_Facilities_Employee`
• `AP_Finance_Employee`
• `AP_HR_Employee`
• `AP_Legal_Employee`
• `AP_Marketing_Employee`
• `AP_Operations_Employee`
• `AP_Product_Employee`
• `AP_QA_Employee`
• `AP_Sales_Contractor`
• `AP_Sales_Employee`
• `AP_Software Engineering_Contractor`
• `AP_Software Engineering_Employee`

---

## AP_Shared_Cluster_1

**Shared Cluster 1**  
Rename this package to reflect its business purpose when creating it in Entra Entitlement Management.

**Why this was proposed:** Entitlements appearing across 6 cohorts spanning 6 departments: Cybersecurity, Data Engineering, Data Science, Product, QA, Software Engineering.

**Add these groups:**

✓ `GRP_Confluence_Users`
✓ `GRP_GitHub_Enterprise`
✓ `GRP_Jira_Users`

**Referenced by:**

• `AP_Cybersecurity_Employee`
• `AP_Data Engineering_Employee`
• `AP_Data Science_Employee`
• `AP_Product_Employee`
• `AP_QA_Employee`
• `AP_Software Engineering_Employee`

---

## AP_Shared_Cluster_2

**Shared Cluster 2**  
Rename this package to reflect its business purpose when creating it in Entra Entitlement Management.

**Why this was proposed:** Entitlements appearing across 4 cohorts spanning 4 departments: Customer Success, Finance, Marketing, Sales.

**Add these groups:**

✓ `GRP_PowerBI_Viewers`
✓ `GRP_Salesforce_Users`

**Referenced by:**

• `AP_Customer Success_Employee`
• `AP_Finance_Employee`
• `AP_Marketing_Employee`
• `AP_Sales_Employee`

---

## AP_Shared_Cluster_3

**Shared Cluster 3**  
Rename this package to reflect its business purpose when creating it in Entra Entitlement Management.

**Why this was proposed:** Entitlements appearing across 4 cohorts spanning 4 departments: Facilities, HR, Legal, Operations.

**Add these groups:**

✓ `GRP_DocuSign_Users`
✓ `GRP_Workday_Users`

**Referenced by:**

• `AP_Facilities_Employee`
• `AP_HR_Employee`
• `AP_Legal_Employee`
• `AP_Operations_Employee`

---

## AP_Customer Success_Contractor

**Customer Success Contractor Standard**  
Peer group: 5 contractors in Customer Success

No direct entitlements are recommended.
This cohort is fully covered by the shared packages above.

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`


---

## AP_Customer Success_Employee

**Customer Success Employee Standard**  
Peer group: 24 employees in Customer Success

**Add these groups:**

✓ `GRP_CustomerSuccess_Users`

**Confirm with business owner before adding:**

• `GRP_CS_Tier2_Support` — present in 62% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_2`
↳ `GRP_Salesforce_Users`
↳ `GRP_PowerBI_Viewers`


---

## AP_Cybersecurity_Employee

**Cybersecurity Employee Standard**  
Peer group: 11 employees in Cybersecurity

**Add these groups:**

✓ `GRP_Cybersecurity_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`

**Not included:**

✗ `GRP_Cyber_Admin` — Privileged resource


---

## AP_Data Engineering_Employee

**Data Engineering Employee Standard**  
Peer group: 15 employees in Data Engineering

**Add these groups:**

✓ `GRP_DataEngineering_Users`

**Confirm with business owner before adding:**

• `GRP_DataEng_Pipelines_Core` — present in 60% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`


---

## AP_Data Science_Employee

**Data Science Employee Standard**  
Peer group: 13 employees in Data Science

**Add these groups:**

✓ `GRP_DataScience_Users`

**Confirm with business owner before adding:**

• `GRP_DataSci_ModelOps` — present in 62% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`

**Not included:**

✗ `GRP_Office365_2018` — Legacy naming pattern


---

## AP_Facilities_Employee

**Facilities Employee Standard**  
Peer group: 5 employees in Facilities

**Add these groups:**

✓ `GRP_Facilities_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_3`
↳ `GRP_Workday_Users`
↳ `GRP_DocuSign_Users`


---

## AP_Finance_Employee

**Finance Employee Standard**  
Peer group: 12 employees in Finance

**Add these groups:**

✓ `GRP_Finance_Users`

**Confirm with business owner before adding:**

• `GRP_Finance_Reporting` — present in 58% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_2`
↳ `GRP_Salesforce_Users`
↳ `GRP_PowerBI_Viewers`

**Not included:**

✗ `GRP_Finance_Admin` — Privileged resource


---

## AP_HR_Employee

**HR Employee Standard**  
Peer group: 10 employees in HR

**Add these groups:**

✓ `GRP_HR_Users`

**Confirm with business owner before adding:**

• `GRP_HR_HRIS` — present in 60% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_3`
↳ `GRP_Workday_Users`
↳ `GRP_DocuSign_Users`

**Not included:**

✗ `GRP_HR_Admin` — Privileged resource


---

## AP_Legal_Employee

**Legal Employee Standard**  
Peer group: 6 employees in Legal

**Add these groups:**

✓ `GRP_Legal_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_3`
↳ `GRP_Workday_Users`
↳ `GRP_DocuSign_Users`

**Not included:**

✗ `GRP_OldVPN_Legacy` — Legacy naming pattern


---

## AP_Marketing_Employee

**Marketing Employee Standard**  
Peer group: 16 employees in Marketing

**Add these groups:**

✓ `GRP_Marketing_Users`

**Confirm with business owner before adding:**

• `GRP_Marketing_Analytics` — present in 62% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_2`
↳ `GRP_Salesforce_Users`
↳ `GRP_PowerBI_Viewers`

**Not included:**

✗ `GRP_Deprecated_Slack` — Legacy naming pattern


---

## AP_Operations_Employee

**Operations Employee Standard**  
Peer group: 14 employees in Operations

**Add these groups:**

✓ `GRP_Operations_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_3`
↳ `GRP_Workday_Users`
↳ `GRP_DocuSign_Users`


---

## AP_Product_Employee

**Product Employee Standard**  
Peer group: 13 employees in Product

**Add these groups:**

✓ `GRP_Product_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`

**Not included:**

✗ `GRP_AllEngineers_2020` — Legacy naming pattern


---

## AP_QA_Employee

**QA Employee Standard**  
Peer group: 11 employees in QA

**Add these groups:**

✓ `GRP_QA_Users`

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`

**Not included:**

✗ `GRP_AllEngineers_2020` — Legacy naming pattern


---

## AP_Sales_Contractor

**Sales Contractor Standard**  
Peer group: 7 contractors in Sales

No direct entitlements are recommended.
This cohort is fully covered by the shared packages above.

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`


---

## AP_Sales_Employee

**Sales Employee Standard**  
Peer group: 27 employees in Sales

**Add these groups:**

✓ `GRP_Sales_Users`

**Confirm with business owner before adding:**

• `GRP_Sales_CRM_Core` — present in 63% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_2`
↳ `GRP_Salesforce_Users`
↳ `GRP_PowerBI_Viewers`


---

## AP_Software Engineering_Contractor

**Software Engineering Contractor Standard**  
Peer group: 6 contractors in Software Engineering

No direct entitlements are recommended.
This cohort is fully covered by the shared packages above.

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`


---

## AP_Software Engineering_Employee

**Software Engineering Employee Standard**  
Peer group: 32 employees in Software Engineering

**Add these groups:**

✓ `GRP_SoftwareEngineering_Users`

**Confirm with business owner before adding:**

• `GRP_SWE_ProdDeploy` — present in 62% of peers

**Inherited from:**

`AP_Corporate_Standard`
↳ `GRP_All_Staff`
↳ `GRP_MFA_Required`
↳ `GRP_Company_Email`
↳ `GRP_VPN_Access`
`AP_Shared_Cluster_1`
↳ `GRP_GitHub_Enterprise`
↳ `GRP_Jira_Users`
↳ `GRP_Confluence_Users`

**Not included:**

✗ `GRP_IT_Admin` — Privileged resource
✗ `GRP_Office365_2018` — Legacy naming pattern
✗ `GRP_AllEngineers_2020` — Legacy naming pattern


---

## Policy Violations

The following entitlements conflict with your governance policy. Verify whether each assignment is intentional before taking action.

### Sales Contractor

**Entitlement:** `GRP_Sales_Users`  
**Affected users:** 4 (57% of this cohort)  

**Finding**  
Rejected by entitlement model: Contractor cohort cannot hold 'GRP_Sales_Users' (Sales department — Employee only). Permitted for: Employee.

**Recommended action**  
Verify whether this assignment is intentional. If not, remove `GRP_Sales_Users` from contractors in Sales. Otherwise update the entitlement model to permit it.


---

## Optional Sub-Packages

These entitlements are held by a consistent subset of users within a larger cohort. Consider creating dedicated packages rather than including them in the standard department package.

### AP_Cybersecurity_Cyber

**Cybersecurity Cyber**  
**Add:** `GRP_Cyber_SOC`  
**Why:** 36% of Cybersecurity employees (4 users) consistently hold this group, suggesting a distinct sub-team.

### AP_Data Science_Datasci

**Data Science Datasci**  
**Add:** `GRP_DataSci_MLPlatform`  
**Why:** 38% of Data Science employees (5 users) consistently hold this group, suggesting a distinct sub-team.

### AP_Marketing_Paid

**Marketing Paid**  
**Add:** `GRP_Marketing_Paid`  
**Why:** 38% of Marketing employees (6 users) consistently hold this group, suggesting a distinct sub-team.

### AP_Operations_Ops

**Operations Ops**  
**Add:** `GRP_Ops_Logistics`  
**Why:** 36% of Operations employees (5 users) consistently hold this group, suggesting a distinct sub-team.

### AP_Product_Design

**Product Design**  
**Add:** `GRP_Product_Design`  
**Why:** 38% of Product employees (5 users) consistently hold this group, suggesting a distinct sub-team.

### AP_QA_Automation

**QA Automation**  
**Add:** `GRP_QA_Automation`  
**Why:** 36% of QA employees (4 users) consistently hold this group, suggesting a distinct sub-team.


---

## Resources Excluded from Standard Packages

The following groups were not included in any standard access package.

### 1. Privileged Resources

These groups require elevated access management. Do not include them in standard packages.

**GRP_Cyber_Admin**  
Reason: Assignable to an Azure AD directory role.

**GRP_Finance_Admin**  
Reason: Assignable to an Azure AD directory role.

**GRP_HR_Admin**  
Reason: Matches privileged group naming pattern: GRP_*_Admin*

**GRP_IT_Admin**  
Reason: Matches privileged group naming pattern: GRP_*_Admin*

### 2. Specialist Resources

These groups are held consistently by a subset of a cohort. Create dedicated packages rather than including them in the standard department package.

**GRP_Cyber_SOC**  
Frequency: 36% of Cybersecurity Employee (4 users)  
Recommendation: Create `AP_Cybersecurity_Cyber`

**GRP_DataSci_MLPlatform**  
Frequency: 38% of Data Science Employee (5 users)  
Recommendation: Create `AP_Data Science_Datasci`

**GRP_Marketing_Paid**  
Frequency: 38% of Marketing Employee (6 users)  
Recommendation: Create `AP_Marketing_Paid`

**GRP_Ops_Logistics**  
Frequency: 36% of Operations Employee (5 users)  
Recommendation: Create `AP_Operations_Ops`

**GRP_Product_Design**  
Frequency: 38% of Product Employee (5 users)  
Recommendation: Create `AP_Product_Design`

**GRP_QA_Automation**  
Frequency: 36% of QA Employee (4 users)  
Recommendation: Create `AP_QA_Automation`

### 3. Legacy Resources

These groups follow a naming pattern that suggests an older or deprecated resource — a year stamp, or an explicit legacy or deprecated marker. Review whether the group is still required.

**GRP_AllEngineers_2020**  
Holders: 3 (1.2% tenant-wide) | Departments: Product, QA, Software Engineering

**GRP_Deprecated_Slack**  
Holders: 1 (0.4% tenant-wide) | Departments: Marketing

**GRP_Office365_2018**  
Holders: 2 (0.8% tenant-wide) | Departments: Data Science, Software Engineering

**GRP_OldVPN_Legacy**  
Holders: 1 (0.4% tenant-wide) | Departments: Legal


---

## Deployment Checklist

Complete these steps in order.

☐ Create `AP_Corporate_Standard`
☐ Create `AP_Shared_Cluster_1`
☐ Create `AP_Shared_Cluster_2`
☐ Create `AP_Shared_Cluster_3`
☐ Create `AP_Customer Success_Contractor`
☐ Create `AP_Customer Success_Employee`
☐ Create `AP_Cybersecurity_Employee`
☐ Create `AP_Data Engineering_Employee`
☐ Create `AP_Data Science_Employee`
☐ Create `AP_Facilities_Employee`
☐ Create `AP_Finance_Employee`
☐ Create `AP_HR_Employee`
☐ Create `AP_Legal_Employee`
☐ Create `AP_Marketing_Employee`
☐ Create `AP_Operations_Employee`
☐ Create `AP_Product_Employee`
☐ Create `AP_QA_Employee`
☐ Create `AP_Sales_Contractor`
☐ Create `AP_Sales_Employee`
☐ Create `AP_Software Engineering_Contractor`
☐ Create `AP_Software Engineering_Employee`
☐ Review 8 entitlement(s) with business owners before publishing
☐ Investigate 1 policy violation(s) — see Policy Violations section
☐ Consider creating `AP_Cybersecurity_Cyber` (optional)
☐ Consider creating `AP_Data Science_Datasci` (optional)
☐ Consider creating `AP_Marketing_Paid` (optional)
☐ Consider creating `AP_Operations_Ops` (optional)
☐ Consider creating `AP_Product_Design` (optional)
☐ Consider creating `AP_QA_Automation` (optional)

---

## Technical Appendix

### Scoring Configuration

| Setting | Value | Meaning |
|---|---|---|
| High confidence threshold | ≥ 80% | Included directly |
| Review threshold | ≥ 50% | Requires business owner confirmation |
| Minimum holders | 3 | Minimum users for any recommendation |
| Minimum cohort size | 5 | Cohorts smaller than this are skipped |
| Adoption threshold | < 4% | Groups below this are not recommended |

### Skipped Cohorts

These cohorts had too few members to produce reliable recommendations.

| Cohort | Size |
|---|---|
| Data Engineering · Contractor | 3 |
| Data Science · Contractor | 3 |
| Facilities · Vendor | 2 |
| Finance · Contractor | 3 |
| Marketing · Contractor | 3 |
| Operations · Contractor | 2 |
| Operations · Vendor | 1 |
| Product · Contractor | 2 |
| QA · Contractor | 2 |
| Software Engineering · Intern | 2 |

### Known Limitations

Policy violations are only detected within valid cohorts. Groups held by members of skipped cohorts are not evaluated against the entitlement model. Lower `--min-cohort-size` to include smaller cohorts in policy evaluation.

### Deferred Resource Types

| Type | Prerequisite |
|---|---|
| App roles | App registrations with defined roles in tenant |
| Enterprise apps | Application provisioning setup |
| Azure roles | ARM subscription access |