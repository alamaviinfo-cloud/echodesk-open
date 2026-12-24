<div align="center">

# EchoDesk Open

**From a paper form to a child who gets help.**

Open-source case management for organisations that support vulnerable children and their families.<br>
Field teams collect household data on paper or on a phone without a signal. AI reads the paper. People decide.<br>
Install it on your own server. The data stays with your organisation.

[Why](#why) · [What it does](#what-it-does) · [How the AI works](#how-the-ai-works) · [Child safety](#child-safety-by-design) · [Quick start](#quick-start) · [Türkçe](#türkçe)

MIT licensed · Django, FastAPI and Nuxt · English, Turkish, Arabic

</div>

> [!NOTE]
> **Status: early stage.** EchoDesk Open was separated from a larger private codebase. The backend and the web app are here and work together. The table shows what is still missing.

| Part | Status |
|---|---|
| Documentation | Available, may still change |
| Backend | Available, first version |
| Web app | Available, first version |
| Demo data | Available, invented people and places |
| Screenshots and sample paper forms | Planned |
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
| **4. Find** | Ready-made filters answer practical questions, such as which children need support or which households need monthly food. |
| **5. Follow up** | Home visits, a wellbeing check and tasks keep each child in view after the first contact. |
| **6. Protect** | A worry about a child's safety goes into a sealed record that only protection officers can open. |

### Modules in the first release

- **Households and people:** families, members, support records and feedback
- **Household assessment:** collection rounds, a new version of the record at each visit, spreadsheet import with preview and rollback
- **Photo import:** AI reading of forms, lists and documents, with human approval
- **Child files:** consent, documents, home visits, wellbeing checks and protection concerns
- **Surveys and applications:** public forms, conditions and review
- **Tasks and teams:** who does what, by when
- **Volunteers:** profiles, roles and availability
- **Foundation:** members and invitations, roles and permissions, file storage, change history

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
- **Text on a page is data.** The model is told to ignore instructions written on a form. If it followed one anyway, it could only change the draft: other output is discarded, it has no tools, and a person checks the result.
- **It is off by default**, with monthly spending limits per organisation and per server. Everything else works without it.

> [!IMPORTANT]
> Photo import sends page images to an external AI provider (Anthropic's Claude API). Those pages can contain names and health data. Decide whether this is right for your organisation before you switch it on.

### What the AI does not do

It does not score children, accept or refuse them, recognise faces, or read protection records. The waiting list has a priority score, but no AI is involved: it is a fixed list of criteria ([`scoring.py`](backend/apps/orphans/scoring.py)), and each organisation sets the weights. It suggests an order. It cannot accept or refuse a child.

## Child safety by design

| Risk | What the software does |
|---|---|
| Too many people can read a child's record | In child files and assessments, identity, health and protection data each need their own permission. |
| Someone finds an unlocked computer | Child files ask for the password or a two-factor code again, and lock after 15 minutes without use. |
| Someone looks without a reason | Opening special-category data in a child file or an assessment is logged. The log holds who, when and which record, never the values. |
| A suspicion of abuse spreads | Protection concerns are sealed. People without access get the same answer whether or not a record exists. |
| A child appears elsewhere by accident | Child files are hidden from general lists, search and exports unless the person has access. |
| Consent is missing or out of date | The assessment form refuses identity and health answers without consent. In a child file, consent from age 12 only counts with the child's own assent, and images cannot be shared without it. |
| A family refuses, but a worker is worried | A protection concern can still be raised without consent. |

Read [`docs/CHILD-DATA.md`](docs/CHILD-DATA.md) before you store real data.

## Quick start

EchoDesk Open runs on your own server, for your own organisation. These steps start it on your computer for trying things out, not for real data.

### With Docker

You need Git and [Docker](https://docs.docker.com/get-docker/) with Compose. The first build takes several minutes and needs about 8 GB of memory.

```bash
git clone <this repository> echodesk-open
cd echodesk-open
docker compose up -d --build
docker compose exec api uv run python manage.py create_organization --name "Example Aid" --owner-email owner@example.org
```

The last command creates your organisation and prints an invitation link for its first owner. Open the link, choose a password and you are in, at `http://localhost:8080`. The command never asks for a password or prints one.

### Load the demo data

An empty system says little. This script fills your new organisation with invented households, children's files, surveys, applications, tasks and volunteers. It asks for the password you just chose. It needs Python 3.9 or later.

```bash
python3 demo/create_demo_data.py --api http://localhost:8080/api/v1 --email owner@example.org
```

### Without Docker, for development

You need [uv](https://docs.astral.sh/uv/) and [Bun](https://bun.sh). Start the backend; it keeps its data in a local SQLite file:

```bash
cd backend
cp .env.example .env
uv sync
uv run python manage.py migrate
uv run python manage.py seed_currencies
uv run python manage.py seed_permissions
uv run python manage.py create_organization --name "Example Aid" --owner-email owner@example.org
uv run uvicorn api.main:app --reload
```

Then start the web app in a second terminal and open the invitation link at `http://localhost:3000`:

```bash
cd frontend
bun install
bun run dev
```

The API describes itself at `http://localhost:8000/api/v1/docs`.

### Good to know

Child files, applications and volunteers are switched off in a new organisation. The owner switches them on in the settings; the demo script does it for you. Everyone else joins by invitation; there is no public sign-up.

**One server, one organisation.** The server refuses to create a second organisation. An umbrella organisation that wants to host several on one server can set `MULTIPLE_ORGANIZATIONS=true`. Each one then sees only its own data.

**Running it for real** needs more than this. Read [`docs/RUNNING.md`](docs/RUNNING.md) first.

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
| `frontend/i18n` | Texts in English, Turkish and Arabic |
| `demo` | A script that creates the invented organisation |
| `docs` | Working with children's data, running a server |

## Tests

```bash
cd backend && uv run pytest -n auto
cd frontend && bun run test
```

Tests check that one organisation cannot read another's data, and that people without permission cannot read a child's record. Pull requests that touch these areas need a test.

## Known limits

- We have not measured how accurately the AI reads forms. We plan to publish results on synthetic forms with the first release.
- While offline, a phone cannot search for a household that is already registered.
- The assessment asks its disability questions once per household, not per person.
- The web app is complete in English, Turkish and Arabic. A child protection specialist who reads Arabic has not reviewed the Arabic texts yet. Some e-mails and exports from the server are in English and Turkish only.
- A person's general record has an ID number and a disability field. They need a permission, but opening them is not logged as it is in a child file.
- Photo import currently supports one AI provider. When it is on, page images leave your server.

## Roadmap

- [x] Backend, web app and demo data in one repository
- [ ] First public release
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
- Kurum yazılımı kendi sunucusuna kurar, veriler kurumda kalır. Fotoğraf okuma açılırsa sayfa görüntüleri yapay zekâ sağlayıcısına gider; bu özellik kapalı gelir.
- Çocuğun kimlik, sağlık ve koruma bilgilerinin her biri ayrı izin ister.

Sunucu ve web arayüzü burada, birlikte çalışır. Neyin eksik olduğunu sayfanın başındaki tabloda görebilirsiniz. Denemek için [Quick start](#quick-start) adımlarını izleyin.

## Licence

[MIT](LICENSE). Third-party packages keep their own licences.

The licence covers the code. It does not cover the EchoDesk name and logo: if you publish your own version, give it your own name and icons. `NUXT_PUBLIC_APP_NAME` changes the name in the app.
