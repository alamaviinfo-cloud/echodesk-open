# Installing on Railway

[Railway](https://railway.com) runs software in the cloud and charges you for what it uses. The template installs EchoDesk Open in your own Railway account, with HTTPS. Railway pays us a share of the usage of installations made from the template.

Your records and files are then stored by Railway, not on a server in your office. Decide whether this is right for your organisation before you store data about children, and choose the region in the project settings.

The template is not in Railway's marketplace yet. We will link it here once a trial installation has passed.

## Install

1. Open the template and enter the name of your organisation and the e-mail address of its first owner.
2. Wait until all four services run. The virus scanner needs a few minutes on its first start.
3. Open the **EchoDesk** service, then its latest deployment and the deploy log. Find the link that contains `/invite/` and open it. Choose a password, and you are in.
4. Switch on two-factor sign-in for your account.

The invitation link opens the owner's account. Do not share the log before you have used it. If you set up a mail server before the first start, the link arrives by e-mail and is not in the log.

## Before you store real data

- **E-mail.** Without a mail server, invitations and password links are written to the log, and anyone who can open the Railway project can use them. Set `EMAIL__BACKEND` to `smtp` and fill in the other `EMAIL__*` variables. Railway allows this from its Pro plan.
- **Backups.** Switch on backups for the disks of **Postgres** and **EchoDesk**, and keep a copy outside Railway. You need both: one holds the records, the other the files. After you restore an older database, delete the file `/data/.build` in EchoDesk and restart it, so that the roles are brought up to date.
- **People.** Everyone in your Railway project can reach the database and the files. Railway's own request log can also show them the addresses of invitations and files. Invite only those who run the server.
- **Roles.** An update puts the built-in roles back to their standard permissions. If a role should be allowed less, make your own role.
- **Pictures.** Anyone who has the link to a logo or a volunteer's photo can open it without signing in. All other files need permission.
- **The rest.** [`RUNNING.md`](RUNNING.md) explains every setting.

## Good to know

- **Your own domain.** Add it to the EchoDesk service in Railway, then change `APP_DOMAIN` to it.
- **Lost invitation link.** Run this with the [Railway CLI](https://docs.railway.com/cli/ssh). The slug is the name in small letters with hyphens; the first deploy log shows it. The earlier link stops working.

  ```bash
  railway ssh -s EchoDesk -- /app/.venv/bin/python /app/manage.py create_organization --slug example-aid --owner-email owner@example.org
  ```

- **Updates.** Back up first, then redeploy EchoDesk and Web. The server updates its database when it starts and is away for a short time.
- **Costs.** The virus scanner uses the most memory. Without it everything works except uploads, which are then refused.
