# Single sign-on: step by step

This guide sets up sign-in with an organisation's Google account (or Microsoft, ORCID and others)
for a SAMD_QMS server. It uses **samd.shef.ac.uk under `/qms`** as the example, which is the
production server. Replace the address with yours everywhere.

Read the three rules first, because they decide what SSO does:

1. **Signing in gives no access by itself.** A person sees nothing until a role on a device team
   is assigned. Until then they see "Access pending" and QA is emailed.
2. **A new account is created only for a verified email in an allowed domain** (for example
   `sheffield.ac.uk`), or for an invitation or an approved account request. Anyone else is refused.
3. **On production, only people connected to an institutional provider can sign.** Electronic
   signatures are refused for anyone else, superusers included. Production also requires an
   authenticator app (two-factor sign-in), so the first SSO sign-in asks you to set one up.

## 1. Choose the address and the callback

Each provider sends people back to a **callback address** that you register with the provider. It
must match exactly, character for character:

```
https://<server><url prefix>/accounts/<provider>/login/callback/
```

| Server | Url prefix | Callback to register with Google |
| --- | --- | --- |
| samd.shef.ac.uk (production) | `/qms` | `https://samd.shef.ac.uk/qms/accounts/google/login/callback/` |
| qms.samd.shef.ac.uk, if it is ever used at the root | (empty) | `https://qms.samd.shef.ac.uk/accounts/google/login/callback/` |

The `/qms` part is set by `qms_url_prefix` in the configuration repository. Forget it and sign-in
fails with a redirect error. If you change the address later, register the new callback as well.

## 2. Register the app with Google

Do this once per server address, in the Google Cloud Console, signed in with an account that
administers your organisation's Google Cloud (ask IT if you do not have one). Menu names change
from time to time, so match the labels to what you see.

1. **Create a project**, for example `SAMD_QMS`, or choose an existing one for the organisation.
2. **Configure the consent screen** (sometimes listed as *Google Auth Platform*):
   - App name `SAMD_QMS`; a support email address that a person reads.
   - **Audience:** choose **Internal** if `sheffield.ac.uk` is a Google Workspace domain. Then only
     accounts in your organisation can sign in. Choose **External** only if the people who sign in
     do not all have accounts in that domain, and then publish the app.
   - Scopes: the defaults (`openid`, `email`, `profile`) are all SAMD_QMS needs. They do not
     require Google's verification review.
3. **Create the credentials:** *Create credentials → OAuth client ID*, application type
   **Web application**.
   - Under **Authorised redirect URIs**, add the callback from section 1, exactly.
   - You do not need JavaScript origins.
4. **Copy the Client ID and the Client secret.** The client ID is not secret, but keep it inside
   the configuration repository, not in chat or email. The client secret is. Never paste it into a
   file that is not encrypted.

## 3. Put the values in the configuration

Work in the configuration repository (`../samd_shef_configuration` by default). Two places hold the
values, and the secret is always in the encrypted vault.

| What | Where | Example (not real) |
| --- | --- | --- |
| Google client ID | `group_vars/qms/vars.yml`: `sso_google_client_id` | `1234-abc.apps.googleusercontent.com` |
| Google client secret | `group_vars/qms/vault.yml` (encrypted): `vault_sso_google_secret` | `GOCSPX-...` |
| Accounts created automatically | `group_vars/qms/vars.yml`: `qms_sso_allowed_domains` | `sheffield.ac.uk,shef.ac.uk` |
| Who may sign (production only) | `group_vars/production/vars.yml`: `qms_signer_sso_providers` | `google` |
| Email domains for signing | `qms_signer_email_domains` (defaults to the allowed domains) | |

To set the secret, open the vault. It asks for the vault passphrase (kept in your password manager):

```bash
cd ../samd_shef_configuration
ansible-vault edit group_vars/qms/vault.yml
```

Add or change the line `vault_sso_google_secret: "<the client secret>"`, save, and close. Check
that the file is still encrypted (it starts with `$ANSIBLE_VAULT`).

What the deployment does with these values: it writes `SSO_GOOGLE_CLIENT_ID` and `SSO_GOOGLE_SECRET`
into `/opt/samd_qms/app.env` (mode 0600), together with the allowed and signer domains. The Google
button appears only when both the client ID and the secret are set.

## 4. Deploy

From the repository root, deploy the release as usual. A change to the SSO values needs a deploy,
because the application reads them at start-up:

```bash
make deploy ENV=production VERSION=0.1.1
```

The deploy refuses to run if a provider named in `qms_signer_sso_providers` has no client ID or no
secret. The message names the problem; fix the value in the configuration and deploy again.

## 5. Check that it works

Test in this order. Use a real Google account for each step.

1. **The button.** Open `https://samd.shef.ac.uk/qms/login/`. "Continue with Google" appears.
2. **A new person from an allowed domain.** Sign in with a `@sheffield.ac.uk` account that has no
   SAMD_QMS account yet. The account is created, the person is asked to set up an authenticator
   app, and they see **Access pending**. QA is emailed.
3. **Give the role.** A QA person or a Device admin invites the person to a device team, or adds
   them with a role on a device. Then the person signs in again and sees their devices.
4. **An existing person.** If an account already exists with the same verified email, Google
   sign-in joins it. No new account is made.
5. **Someone outside the allowed domains.** Sign in with a Google account from another domain.
   No account is created. The only other route is the account request form (`/request-access/`),
   which needs a captcha and waits for approval by QA or a Device admin. Test it if you use it.
6. **Signing.** A person without a connected Google account is refused at a signature, with a
   message to connect their organisation account. Under **Connected accounts** they connect it,
   then sign again.

## 6. Accounts that cannot use SSO

- **The first administrator.** Create it with a password from the server, which is not SSO:
  `scripts/remote.sh -e production createsuperuser` (or `manage create_qms_admin` for a QMS admin).
  Then sign in with the password. Make sure the administrator also has a Google account if they
  need to sign electronically on production.
- **ORCID** does not share email addresses, so it cannot create or match an account. A person signs
  in another way and connects their ORCID iD under **Connected accounts**, or requests an account
  and confirms the email address.
- **Local accounts** keep working for administrators and for development. Production password
  sign-in still needs the authenticator app.

## 7. Add or remove a provider

**Add Microsoft** (the same steps, with these differences):

- Register the callback `https://samd.shef.ac.uk/qms/accounts/microsoft/login/callback/` in the
  Microsoft Entra admin centre.
- Set `sso_microsoft_client_id` in `vars.yml`, `vault_sso_microsoft_secret` in the vault, and
  `sso_microsoft_tenant` (`organizations` for any work account, or your tenant ID to allow only your
  organisation).
- Add it to the signer rule if people should sign with it: `qms_signer_sso_providers: google,microsoft`.

**Remove a provider:** blank both its client ID and its secret, and take it out of
`qms_signer_sso_providers`. Then deploy. The deploy refuses a signer rule that names a provider
with no credentials, so the two must agree.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Google shows *redirect_uri_mismatch* or *Error 400* | The callback registered with Google does not match section 1 exactly. Check the scheme, the host, `/qms`, and the trailing slash. |
| No "Continue with Google" button | The client ID or the secret is empty in the configuration, so the provider is off. Set both, then deploy. |
| "Access pending" for a long time | The person has no role on any device team. Ask QA or a Device admin to add them. |
| Sign-in finishes without an account, or the sign-up page appears | The email domain is not in `qms_sso_allowed_domains`, or Google did not report the email as verified. An administrator can create the account, or the person can request one. |
| "You can't sign until your identity is confirmed by Google" | The person has no Google account connected to SAMD_QMS, or its email is not at a signer domain. They connect it under **Connected accounts**. |
| The deploy stops with "Production needs ..." | A provider in `qms_signer_sso_providers` has no client ID or no secret, or the off-site backup is not set. Fix the configuration and deploy again. |
| Works on staging, fails on production | Each server address needs its own callback registered with the provider. Register the production one. |
| Signed in with Google, then asked for an authenticator app | Expected on production. Set up the app, then sign in again if needed. |

Related: [Deploying on a Linux VM](deploy-linux-vm.md) (section 4 covers the callbacks for the first
start), [Deployment guide](deployment.md) (who may sign), and the
[README](../README.md#single-sign-on) for the provider list.
