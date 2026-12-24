# Working safely with children's data

This software can hold some of the most sensitive information an organisation has. The code reduces risk, but it cannot replace good practice. Read this page before you enter real data.

## Before you start

1. **Name a person responsible for child protection.** Only give the protection permission to people in that role.
2. **Check the law where you work.** You are responsible for the legal basis, consent wording and retention periods.
3. **Collect less.** If you will not act on an answer, do not ask the question.
4. **Use HTTPS, encrypted disks and tested backups.** The software does not set these up for you.
5. **Practise with invented data first.**

## Who can see what

| Level | Examples | Access |
|---|---|---|
| Normal | Region, assessment code, support needed | People who can view assessments |
| Sensitive | Household members, income, location, signature | A separate permission |
| Identity | Migration and legal status | Its own permission, and each opening is logged |
| Health | Chronic illness, medication, functional difficulties | Its own permission, and each opening is logged |
| Protection | A concern about a child's safety | Its own permission, and each opening is logged |

Sensitive and special-category answers are not written to the general change history. Exports leave them out unless the person has a separate export permission and gives a reason.

## Consent and assent

- Identity and health answers need recorded consent.
- From age 12, the child's own assent is needed as well.
- When a child turns 12, a consent recorded without their assent stops counting until someone asks them.
- If a child refuses, the consent is not in force, whatever an adult has said.
- A protection concern never needs consent.

## Protection concerns

A concern is sealed. It does not appear in the child's file, lists, search, exports or notifications. People without access receive the same reply whether or not a record exists, so the software does not reveal a suspicion.

Protection officers get a neutral notice with no name, number or type.

**The software does not contact the authorities.** Reporting stays with your protection officer. Closing a concern requires recording whether it was reported and why.

## If you switch on photo import

Page images go to an external AI provider. The software removes location data from photos and stores a fingerprint of each page it sends. It cannot remove a name written on the paper.

- Agree on data processing terms with the provider first.
- Tell families how their form will be read.
- Leave the feature off if a leak could put a community at risk. Everything else still works.

Unapproved drafts and their images are deleted after 30 days by default. Rejecting a draft deletes its values and pages at once.

## If something goes wrong

1. Remove the affected person's access.
2. Keep the access logs.
3. Tell your protection and data protection leads.
4. If the cause is in this software, follow [`SECURITY.md`](../SECURITY.md).
