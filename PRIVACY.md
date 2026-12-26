# Privacy

EchoDesk Open is software that you install and run yourself. This page explains what the software does with personal data, and who is responsible for what.

## Who is responsible

**The organisation that runs the software** decides what it collects, why, and for how long. Under laws such as the GDPR it is the data controller.

**The people who publish this code** do not receive your data. The software sends us no usage data, and it contains no analytics or advertising trackers. The fonts are served from your own server. We offer a separate hosted service. It has its own privacy policy, and this page does not cover it.

## What the software can store

| Group | Examples |
|---|---|
| Staff and volunteers | Name, e-mail, phone, role, availability, sign-in sessions |
| Households and beneficiaries | Names, contact details, address, year of birth, family relations, income, housing, support received |
| Children | The child's file, consents, documents, home visits, wellbeing checks |
| Special categories | Health, disability, migration or legal status, protection concerns |
| Files | Documents and photos that people upload |
| Activity | Change history, and a log of who opened special-category data in a child file or an assessment |

You decide which fields to use. Leave a question out if you will not act on the answer.

## Where the data goes

- **Database and files:** the server and storage that you choose.
- **E-mail:** the mail server that you set up, for invitations, password resets and reminders.
- **AI provider:** only if you switch on photo import. Page images then go to Anthropic's Claude API with your own key. Location data is removed from photos first. The feature is off by default, and everything else works without it.
- **Error reports:** only if you set a Sentry address. It is empty by default.
- **Phones:** a form filled in without a connection waits in the phone's browser until it is sent. The app does not encrypt it there. See [`docs/CHILD-DATA.md`](docs/CHILD-DATA.md#forms-waiting-on-a-phone).

## Cookies and browser storage

The software sets one cookie, which keeps a person signed in. Scripts on the page cannot read it, and it is not sent to other sites. The browser also stores display settings, unfinished forms and forms that wait to be sent. There are no tracking cookies.

## How long data is kept

- A sign-in ends 7 days after its last use, unless you change the setting.
- Photo drafts that nobody approves are deleted after 30 days, as long as the scheduler runs. Rejecting a draft deletes its values and pages at once.
- **Assessments, child files and protection concerns are not deleted automatically.** Set your own retention periods and delete records by hand.

## Requests from people

The software helps you answer requests, but it has no single button for them.

| Request | How |
|---|---|
| See or receive their data | Open the record, or use an export. See [`docs/DATA.md`](docs/DATA.md) |
| Correct it | Edit the record. The change history shows what changed; sensitive answers are not copied into it |
| Withdraw consent | Update the consent in the child file or assessment |
| Delete it | A person with the permission deletes the record. Backups keep a copy until you replace them |

## Laws

You must follow the law where you work. We designed the software with the principles of these laws in mind: purpose limitation, data minimisation, access control, consent and security.

- [General Data Protection Regulation (GDPR)](https://eur-lex.europa.eu/eli/reg/2016/679/oj), European Union
- [Law No. 6698 on the Protection of Personal Data (KVKK)](https://www.kvkk.gov.tr/), Türkiye
- [Children's Online Privacy Protection Act (COPPA)](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-312), United States. The software is made for staff and is not meant to be used by children.

**This is not a certificate, and no outside body has audited the software.** Installing it does not make an organisation compliant. Ask a lawyer about your legal basis, your consent texts, transfers to another country and your agreement with an AI provider.

## Contact

For a leak or a security problem, follow [`SECURITY.md`](SECURITY.md). For a question about this page, open an issue without any personal data in it.
