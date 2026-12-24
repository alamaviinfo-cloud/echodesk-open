# Working safely with children's data

This software can hold some of the most sensitive information an organisation has. The code reduces risk, but it cannot replace good practice. Read this page before you enter real data.

## Before you start

1. **Name a person responsible for child protection.** Only give the protection permission to people in that role. The owner of the organisation always has it, so choose the owner with the same care.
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

Someone who may not open child files is not told which person in the register a household member on an assessment is. The names on the form stay visible to people with the permission for household members, but no row shows whether it belongs to a child with a file. When they assess the household again, every row keeps its person. A row that is unclear waits for a decision, whether it is about a child with a file, a sibling or someone who has left the household.

This protects against finding out by accident or in daily work. Someone who may edit assessments and tries many variations on purpose may still learn that a person has a hidden record. Give that permission only to people you would trust with this.

This table describes assessments and child files. Two other places need attention:

- **A person's general record** can hold an ID number and a type of disability. People who can view sensitive person data see both, and opening them is not logged.
- **Surveys** can ask anything. Free-text answers are always treated as sensitive. Mark choice questions about health, religion and similar topics as sensitive yourself.

Child files also have a lock of their own: they ask for the password or a two-factor code again, and close after 15 minutes without use.

Sensitive and special-category answers are not written to the general change history.

### Exports

| Export | Sensitive columns |
|---|---|
| Assessments | Left out, unless the person has a separate permission and gives a reason. Logged. |
| Child list | Identity only, with two permissions and a reason. Health and protection are never included. Logged. |
| People | ID number, phone and vulnerability, only for people who can view sensitive person data. Not logged. |
| Surveys | Included for people who can see sensitive answers. |

## Consent and assent

- The assessment form refuses identity and health answers until consent is ticked. A spreadsheet import or an approved photo draft keeps them and shows a warning instead.
- A child file records each consent separately. A missing one is shown as a gap and stops the sharing of images. It does not stop staff from saving data, so check the gaps regularly.
- From age 12, a consent in a child file only counts with the child's own assent.
- When a child turns 12, a consent recorded without their assent stops counting until someone asks them.
- If a child refuses, the consent is not in force, whatever an adult has said.
- A protection concern never needs consent.

## Protection concerns

A concern is a sealed record. It does not appear in the child's file, lists, search, exports or notifications. People without access receive the same reply whether or not a record exists, so the software does not reveal a suspicion.

Protection officers get a neutral notice with no name, number or type.

The household assessment also has one question about a protection concern. It is less closed than the sealed record: people with the assessment's own protection permission can see the answer, filter by it and export it. Its opening is logged.

**The software does not contact the authorities.** Reporting stays with your protection officer. Closing a concern requires recording whether it was reported and why.

## Forms waiting on a phone

A form filled in without a connection waits in the phone's browser until it is sent. It holds what was typed, including names and health answers, and the app does not encrypt it.

- Protect each phone with a screen lock and disk encryption.
- On a phone that several people use, switch on **Shared device** in the profile. Forms are then kept only in the open tab and never stored on the phone. Send them before closing it.
- Signing out deletes waiting forms, so send them first. If a session only expires, they stay until the same person signs in again. If someone else signs in first, they are deleted.
- If a phone is lost, treat the forms on it as lost data.

## If you switch on photo import

Page images go to an external AI provider. The software removes location data from photos and stores a fingerprint of each page it sends. It cannot remove a name written on the paper, and it sends whatever is on the page.

- Agree on data processing terms with the provider first.
- Tell families how their form will be read.
- Leave the feature off if a leak could put a community at risk. Everything else still works.

Unapproved drafts and their images are deleted after 30 days by default, as long as the scheduler runs. Rejecting a draft deletes its values and pages at once. When a draft is approved, the scan is kept as the source of the record until the import is rolled back.

## How long data is kept

The software does not delete assessments, child files or protection concerns by itself. Decide how long you need them and delete them by hand.

## If something goes wrong

1. Remove the affected person's access.
2. Keep the access logs.
3. Tell your protection and data protection leads.
4. If the cause is in this software, follow [`SECURITY.md`](../SECURITY.md).
