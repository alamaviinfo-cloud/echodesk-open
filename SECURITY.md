# Security policy

This software can hold data about children. We treat a leak between organisations, or to a person without permission, as the most serious kind of bug.

## Reporting a problem

Please do not open a public issue. Use **Security → Report a vulnerability** on GitHub.

Include the version, the steps to reproduce the problem and what someone could see or change. **Use invented data only.** If you came across real personal data, tell us where it is, but do not copy or send it.

## What helps us most

- One organisation reading or changing another's data
- Reading identity, health or protection data without permission
- Learning that a protection record exists without access to it
- Text on a photographed page changing what the AI does
- File links that work for the wrong person or for too long

## Supported versions

Security fixes go into the latest release.

## For people running a server

- Create your own secrets. Never use the values from `.env.example`.
- Keep `.env` and database backups out of Git.
- Put the server behind HTTPS and do not expose the database.
- Update regularly and test that your backups restore.
