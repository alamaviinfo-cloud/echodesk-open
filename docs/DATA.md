# Getting data in and out

Your data belongs to your organisation. You can take it out in open formats, and nothing in the software locks it in.

## Exports in the app

| What | Format | Sensitive columns |
|---|---|---|
| Household assessments | CSV or XLSX | Left out, unless the person has a separate permission and gives a reason |
| Child list | XLSX | Identity only, with two permissions and a reason. Health and protection are never included |
| People and households | CSV or XLSX | ID number, phone and vulnerability, only for people who may see sensitive person data |
| Volunteers | CSV | Only for people with permission |
| Applications | CSV | Follows the person's permissions |
| Tasks | iCalendar | None |
| Survey answers | CSV or XLSX | Only for people who may see sensitive answers |

[`CHILD-DATA.md`](CHILD-DATA.md#exports) says which exports are logged.

## Imports

Household assessments and child files can be imported from a spreadsheet. The app offers an empty template, shows a preview before anything is saved, and can roll an import back. A list of people can be imported too.

## Everything else

- **API.** The web app uses a JSON API under `/api/v1`. The same permissions apply. With `DEBUG=true` the server describes it in the OpenAPI format at `/openapi.json`. The description is switched off on a server with real data.
- **Database.** All records are in a PostgreSQL database that you control. `pg_dump` exports all of it, and each table can be written to CSV.
- **Files.** Uploaded files are ordinary files in the folder or the S3-compatible storage that you choose.

## Data without personal details

For reports, use the needs map in the app, which shows counts of people and households by need and by region. A small count can still point to one family, so check small numbers before you share them.
