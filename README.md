<div align="center">

# EchoDesk Open

**From a paper form to a child who gets help.**

Open-source case management for organisations that support vulnerable children and their families.<br>
Field teams collect household data on paper or on a phone without a signal. AI reads the paper. People decide.

[Why](#why) · [What it does](#what-it-does) · [How the AI works](#how-the-ai-works) · [Child safety](#child-safety-by-design) · [Quick start](#quick-start) · [Türkçe](#türkçe)

MIT licensed · Django + FastAPI · Nuxt · English, Turkish, Arabic

</div>

> [!NOTE]
> **Status: early stage, code on its way.** EchoDesk Open is being separated from a larger private codebase, and it arrives here part by part. This page describes the first release. The table shows what is already in this repository.

| Part | Status |
|---|---|
| Documentation | Available, may still change |
| Backend | In progress |
| Web app | Planned next |
| Demo data and screenshots | Planned |
| Reading accuracy on synthetic forms | Not measured yet |

The larger product is in an internal trial. We have not published field results, and this page will say so until we do.

## Why

Small organisations often meet a family for the first time with a clipboard. The form holds what matters: a child who left school, a mother without income, a home that is not safe. Then the paper goes into a folder.

Typing it up takes time that field teams do not have. When the data does reach a computer, it often lands in a shared spreadsheet where everyone can read a child's health record.

EchoDesk Open closes both gaps. It gets paper into structured records quickly, and it limits who can see each part of them.

## What it does

| Step | What happens |
|---|---|
| **1. Collect** | A worker fills in the household assessment on a phone, online or offline. Forms filled in offline wait on the device and are sent when the network returns. |
| **2. Or photograph** | Paper forms, hand-written lists and documents are photographed. AI turns them into a draft. |
| **3. Check** | A person compares the draft with the photo, field by field, and approves or rejects it. |
| **4. Find** | Ready-made filters answer practical questions, such as which children need sponsorship or which households need monthly food. |
| **5. Follow up** | Home visits, a wellbeing check and tasks keep each child in view after the first contact. |
| **6. Protect** | A worry about a child's safety goes into a sealed record that only protection officers can open. |

### Modules in the first release

- **Households and people:** families, members, support records and feedback
- **Household assessment:** versioned forms, collection rounds, spreadsheet import with preview and rollback
- **Photo import:** AI reading of forms, lists and documents, with human approval
- **Child files:** consent, documents, home visits, wellbeing checks and protection concerns
- **Surveys and applications:** public forms, conditions and review
- **Tasks and teams:** who does what, by when
- **Volunteers:** profiles, roles and availability
- **Foundation:** several organisations on one server, roles and permissions, file storage, change history

## How the AI works

```mermaid
flowchart LR
    A[Photo of a paper form] --> B[Checks: virus scan,<br>location data removed]
    B --> C[AI reads the page]
    C --> D[Draft: value, position<br>on the page, unsure or not]
    D --> E{A person reviews}
    E -->|approves| F[Record is saved]
    E -->|rejects| G[Draft values and<br>pages are deleted]
```

The AI has one job here: read a page and fill in a draft. These rules are enforced in code, not left to a policy document:

- **Nothing is saved without a person's approval.** Every value marked unsure must be confirmed or cleared first.
- **Each value points to its source.** The reviewer sees the exact area of the page it came from.
- **Critical values are always confirmed by a person**, however sure the model is. In a child's documents these include the date of birth, the ID number and a parent's date of death.
- **The model never decides who a person is.** Ordinary rules look for duplicates and matching households.
- **The model sees only the page.** The prompt contains nothing from the database, and the call has no tools.
- **Text on a page is data.** An instruction written on a form is not followed.
- **It is off by default**, with a monthly spending limit. Everything else works without it.

> [!IMPORTANT]
> Photo import sends page images to an external AI provider (Anthropic's Claude API). Those pages can contain names and health data. Decide whether this is right for your organisation before you switch it on.

### What the AI does not do

It does not score children, accept or refuse them, recognise faces, or read protection records. The waiting list has a priority score, but it is a fixed and documented calculation that suggests an order. It cannot accept or refuse a child.

## Child safety by design

| Risk | What the software does |
|---|---|
| Too many people can read a child's record | Identity, health and protection data each need their own permission. |
| Someone looks without a reason | Opening special-category data is logged. The log holds who and when, never the values. |
| A suspicion of abuse spreads | Protection concerns are sealed. People without access get the same answer whether or not a record exists. |
| A child appears elsewhere by accident | Child files are hidden from general lists, search and exports unless the person has access. |
| Consent is missing or out of date | Identity and health answers need recorded consent. From age 12, the child's own assent is needed too. |
| A family refuses, but a worker is worried | A protection concern can still be raised without consent. |

Read [`docs/CHILD-DATA.md`](docs/CHILD-DATA.md) before you store real data.

## Quick start

> [!IMPORTANT]
> These steps will work once the backend and the web app are in this repository. See the status table at the top.

You need Docker, Node.js 24 and [Bun](https://bun.sh). Start the backend:

```bash
git clone <this repository> echodesk-open
cd echodesk-open/backend
cp .env.example .env
docker compose up -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_permissions
docker compose exec web python manage.py createsuperuser
```

In a second terminal, start the web app:

```bash
cd echodesk-open/frontend
bun install
bun run dev
```

Then open `http://localhost:3000`.

The first release will also include an invented organisation with households, children and sample paper forms, so you can try everything without real data.

## Architecture

```mermaid
flowchart TB
    subgraph Browser
      UI[Nuxt web app<br>installable on a phone]
      Q[(Offline queue)]
      UI --- Q
    end
    UI --> API[FastAPI<br>permissions checked on each request]
    API --> ORM[Django models]
    ORM --> DB[(PostgreSQL)]
    API --> FS[(Private file storage)]
    JOB[Scheduler] --> ORM
    JOB -. optional .-> AI[AI provider]
```

| Folder | What is inside |
|---|---|
| `backend/api` | HTTP routes and business rules |
| `backend/apps` | Data models and background jobs |
| `backend/tests` | Behaviour, permission and tenant-isolation tests |
| `frontend/app` | Screens and components |
| `docs` | Guides for users, administrators and developers |

## Tests

```bash
cd backend && uv run pytest -n auto
cd frontend && bunx vitest run
```

Tests check that one organisation cannot read another's data, and that people without permission cannot read a child's record. Pull requests that touch these areas need a test.

## Known limits

- We have not measured how accurately the AI reads forms. We plan to publish results on synthetic forms with the first release.
- While offline, a phone cannot search for a household that is already registered.
- Disability questions are asked once per household, not per person.
- Photo import currently supports one AI provider.

## Roadmap

- [ ] First public release with demo data
- [ ] Reading accuracy on synthetic forms, with the test set published
- [ ] Projects, events and partner modules
- [ ] A self-hosted model option for photo import
- [ ] Application to the [Digital Public Goods registry](https://digitalpublicgoods.net/standard)

## Contributing

Translations, field experience and code are all welcome. Start with [`CONTRIBUTING.md`](CONTRIBUTING.md). **Never put real personal data in an issue, a test or a screenshot.**

Found a security problem? Please do not open an issue. See [`SECURITY.md`](SECURITY.md).

## Open source and the hosted service

The first release will be complete and usable on its own under the MIT licence. We also sell EchoDesk, a hosted service with more modules, such as accounting and donations. Income from it pays for work on this project.

## Türkçe

EchoDesk Open, ihtiyaç sahibi çocukları ve ailelerini destekleyen kurumlar için açık kaynak bir takip yazılımıdır.

- Saha ekibi hane formunu telefonda, internet yokken de doldurur.
- Kâğıt formun fotoğrafını yapay zekâ okur ve taslak çıkarır. Bir insan onaylamadan hiçbir şey kaydedilmez.
- Çocuğun kimlik, sağlık ve koruma bilgilerinin her biri ayrı izin ister.

Arayüz Türkçe, İngilizce ve Arapçadır. Kod bu repoya parça parça ekleniyor; hangi kısmın hazır olduğunu sayfanın başındaki tabloda görebilirsiniz.

## Licence

[MIT](LICENSE). Third-party packages keep their own licences.
