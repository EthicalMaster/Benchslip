# Enable GitHub accounts on the Vercel edition

The app owner registers one public GitHub App. Each visitor signs in with their own GitHub account and grants access to selected repositories. Public URL audits and public check listings work without registration.

1. Open https://github.com/settings/apps/new and choose an available name. Use https://benchslip.vercel.app for the homepage and https://benchslip.vercel.app/api/github?op=callback for the callback URL.
2. Disable webhooks. Choose **Any account** for installation. Request read-only **Contents** and **Checks** repository permissions. GitHub includes read-only metadata. Leave all other permissions unset.
3. In the Vercel project's Production environment variables, set GITHUB_APP_CLIENT_ID, GITHUB_APP_CLIENT_SECRET and GITHUB_APP_SLUG. The slug is the last part of the app's github.com/apps/ address. Enter the secret directly in Vercel. BENCHSLIP_ORIGIN and BENCHSLIP_SESSION_KEY are also required for self-hosted copies.
4. Redeploy production. Sign in, choose **Grant repository access**, select repositories on GitHub, and reopen the dashboard. Organization-owned repositories can require owner approval.

A session lasts at most eight hours. Signing out clears its encrypted HttpOnly cookie. GitHub controls installation permissions. The check picker displays check runs GitHub already recorded on the selected commit. Select a check to inspect its result and logs. This action does not dispatch a workflow. The separate audit-purpose picker opens the relevant Benchslip evidence or review.
