# clerk-production: receipts

Each heading is a rule from `SKILL.md`, with the case that taught it.

## Where Clerk's defaults or quickstarts contradict this skill, this skill wins.

- `Undated`: They were learned on Next.js (App Router, Next 16, where middleware is `proxy.ts`) + Clerk Core 3 (`@clerk/nextjs` v7) + Supabase + Netlify, building several products with coding agents. Among them were a live Q&A product with organizations, a moderator role and paid plans, and a monitoring product with paid plans and API tokens, named here only by kind.

## Authorization lives with the data, not in a path list.

- `2026-08-27`, building the first slice with sign-in and data.

## Never attach a feature to a Clerk permission.

- `2026-09-03`, building plans for a live Q&A product.

## Clerk's wording is not part of your contract.

- `2026-09-20`, a vendor rewording broke six specs at once.

## Read the gotchas before touching Clerk.

- `Undated`: Each failed silently, or looked like a different problem, the first time.

## Install Clerk's current skills for the frameworks the product uses.

- `2026-12-03`, `npx skills add clerk/skills` installed skills for all Clerk frameworks in an e-signature product.

## Require first and last names when creating the first organization automatically.

- `2026-12-03`, an e-signature product's development instance produced `My Organization` with `{{user.first_name}} {{user.last_name}}`.

## The agent can make four setup changes through the Backend API.

- `2026-10-31`, an evals product updated admin deletion, its second role and Test mode this way while its owner was away from the machine.
- `2026-12-03`, an e-signature product set `organization_creation_defaults` on its development instance through the organization settings endpoint. Requiring names at sign-up and disabling account self-deletion were dashboard settings.

## A screenshot records intended configuration, not the live value.

- `2026-10-21` to `2026-10-24`, a monitoring product recorded its organization, sign-in and OAuth settings on both instances as read-backs.
