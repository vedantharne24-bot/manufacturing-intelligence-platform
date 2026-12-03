# Free deployment: Vercel and Neon

1. Sign in: `npx vercel login`
2. From the project folder: `npx vercel link` (accept the defaults).
3. In the Vercel dashboard open the project, then Storage, create a **Neon** Postgres database on the free plan, region Singapore, and connect it to the project. This sets `DATABASE_URL`.
4. In Settings, Environment Variables (Production), add
   - `MIP_SECRET_KEY`: output of `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   - `MIP_SETUP_CODE`: your own secret, at least 12 characters
   - `MIP_DEFAULT_ROLE`: `engineer`
5. `npx vercel --prod`
6. Open the address, create the administrator account with the setup code, then share the link.

Limits: uploads up to 4 MB; the first request after a quiet period is slow; Vercel's Hobby plan is for personal, non-commercial use.
