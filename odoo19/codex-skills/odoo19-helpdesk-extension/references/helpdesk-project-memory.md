# Odoo 19 Community Helpdesk Project Memory

## Purpose

Use the purchased `support_helpdesk_ticket` addon as the base and extend only what is missing. Keep its source untouched so vendor upgrades remain possible.

## Environment and source

- Workspace: `C:\Users\hassan.kirwa\OdooWorkplace`
- Odoo: `odoo19`
- Custom addon path: `odoo19/custom-addons`
- Vendor archive: `C:\Users\hassan.kirwa\Downloads\support_helpdesk_ticket-19.0.1.0.1.zip`
- Vendor version: `19.0.1.0.1`
- Custom addon prefix selected by the user: `helpdesk_`

Before implementation, extract the vendor addon to the configured custom addon path or a clearly separated vendor addon path. Never edit it in place.

## Verified vendor inventory

Primary models:

- Ticket: `helpdesk.ticket`
- Team: `helpdesk.team`
- SLA policy: `helpdesk.sla.policy`
- Knowledge article: `helpdesk.knowledge.article`
- Call log: `helpdesk.call.log`
- Workflow rule: `helpdesk.workflow.rule`
- Custom discussion message: `helpdesk.ticket.message`

Primary ticket XML IDs:

- Search: `support_helpdesk_ticket.view_helpdesk_ticket_search`
- List: `support_helpdesk_ticket.view_helpdesk_ticket_tree`
- Form: `support_helpdesk_ticket.view_helpdesk_ticket_form`
- Kanban: `support_helpdesk_ticket.view_helpdesk_ticket_kanban`
- Calendar: `support_helpdesk_ticket.view_helpdesk_ticket_calendar`
- Pivot: `support_helpdesk_ticket.view_helpdesk_ticket_pivot`
- Graph: `support_helpdesk_ticket.view_helpdesk_ticket_graph`
- Main action: `support_helpdesk_ticket.action_helpdesk_ticket`

Existing vendor capabilities include:

- Staff dashboards and team dashboards
- Portal and public ticket intake
- Email-to-ticket
- Fixed ticket states, assignment, escalation, reminders, and automation
- SLA policies, monitoring, escalation, and reports
- Knowledge articles, FAQ search, ratings, and suggestions
- Call logs and social-media intake
- Ticket templates, merge/split, parent/child tickets, and generic model links
- Reporting and customer satisfaction
- A partial REST API limited mainly to custom ticket messages and attachments

Do not recreate these capabilities. Harden or extend them.

## Audit findings to address first

- The addon compiles under Python but ships no automated tests.
- Ticket workflow is a fixed `state` selection; there is no configurable stage model.
- Operational helpdesk models lack `company_id`, despite some code assuming company-aware records.
- Portal and public controllers contain broad `sudo()` use.
- Portal/company-contact domains are inconsistent between record rules and controllers.
- The same team-dashboard HTTP route is declared six times.
- Native chatter and `helpdesk.ticket.message` create competing conversation sources.
- The API is unversioned, session-authenticated, and incomplete.
- Static marketplace text still says Odoo 17.
- The manifest says LGPL-3 while source headers refer to a separate proprietary agreement; preserve vendor source and verify license terms before redistribution.

## Locked architectural decisions

- Add configurable `helpdesk.ticket.stage` records.
- Migrate legacy states to stages while retaining a compatibility field or mapping for vendor code during transition.
- Stage metadata owns sequence, fold state, closed/resolved meaning, SLA pause behavior, and allowed team usage.
- Use native `mail.message` chatter as the canonical conversation.
- Migrate or bridge legacy `helpdesk.ticket.message` data and temporarily preserve old message endpoints through a compatibility layer.
- Use explicit customer-company delegation rather than automatically exposing all commercial-partner tickets.
- Require authenticated portal ticket submission by default.
- Use generic telephony webhooks and provider adapters.
- Use a provider-neutral AI adapter.
- Use an Owl overview dashboard and standard Odoo views for operational work.

## Target addon architecture

- `helpdesk_core`: compatibility, stages, company fields, shared links, groups/rules, portal hardening, chatter canonicalization, native ticket UX, audit history, settings, and dashboard corrections.
- `helpdesk_timesheet`: project task linkage, timers, analytic timesheets, support entitlements, prepaid balances, sale order lines, approvals, and delivered-hour billing.
- `helpdesk_after_sales`: return, repair, credit-note request/approval, replacement delivery, warranty, serial/lot, and ticket links.
- `helpdesk_field_service`: field-service project tasks, dispatch, technician schedule, travel/arrival/work timestamps, materials, photos, completion report, and signature.
- `helpdesk_knowledge`: article review lifecycle, products/ticket types, review and expiry, agent insertion/linking, resolution-to-article, portal Help Center, and deflection.
- `helpdesk_livechat`: manual or policy-based conversion of unresolved live chats with transcript, attachments, customer, operator, source page, and ticket reference.
- `helpdesk_telephony`: providers, calls, signed inbound webhooks, caller matching, open-ticket lookup, click-to-call hook, recording URL, duration, and outcomes.
- `helpdesk_api`: `/api/v1/helpdesk` lifecycle API, bearer authentication, pagination, filters, deterministic sorting, idempotency, attachment controls, request logs, rate limits, and webhooks.
- `helpdesk_ai`: provider settings, queued requests, audit trail, summaries, classification, priority/team/article suggestions, response drafts, action items, resolution summaries, and trend analysis.

## Delivery sequence

1. Vendor baseline installation, source inventory, Odoo 19 compatibility, security tests, and regression characterization.
2. `helpdesk_core`, including stage migration, multi-company isolation, portal security, chatter migration, native UX, and corrected dashboard routes.
3. `helpdesk_timesheet`.
4. `helpdesk_after_sales`.
5. `helpdesk_field_service`.
6. `helpdesk_knowledge`.
7. `helpdesk_livechat` and `helpdesk_telephony`.
8. `helpdesk_api`.
9. `helpdesk_ai`.

Each phase must be independently installable and testable. Do not make optional feature addons dependencies of `helpdesk_core`.

## Native UI memory

Backend menu:

- Overview
- Tickets: My Work, All, Unassigned, Waiting for Customer, SLA At Risk, SLA Breached
- Operations: Field Visits, Returns, Repairs, Timesheets, Calls
- Knowledge: Articles, Categories, Suggested Articles
- Reporting: Ticket, SLA, Agent, Satisfaction
- Configuration: Teams, Stages, Types, Categories, SLA, Automation, Channels

Ticket form:

- Header: Assign to Me, Start Work, Escalate, Resolve, Close, Reopen, stage statusbar
- Smart buttons: Timesheets, Visits, Sales, Invoices, Returns, Repairs, Articles, Calls, Related Tickets, Attachments
- Main identity: subject, reference, customer/contact, product, team, assignee, priority, channel, category, type, visible SLA status
- Tabs: Details; SLA & Escalation; Work & Time; After-Sales; Knowledge; Audit
- Native chatter remains visible below the form, not inside a tab

Dashboard:

- Compact KPI cards: Open, Unassigned, Due Today, SLA At Risk, SLA Breached
- Received versus resolved, stage distribution, work queue, team SLA, escalations, repeated incidents, articles, waiting tickets, and workload
- Every figure drills into standard record actions

Portal:

- Simple Support Center, ticket creation, ticket list, conversation, attachments, related articles, resolution, and rating
- Never expose internal notes, escalation reasons, agent performance, internal SLA configuration, costs, timesheets, or unauthorized contacts' tickets

## Critical acceptance tests

- Customer A cannot read Customer B's ticket, message, or attachment.
- A company-wide portal delegate sees only the delegated company's allowed tickets.
- Company A users cannot access Company B helpdesk records.
- Internal notes never reach portal/API customer responses.
- SLA calendars honor work hours, holidays, pause stages, reopening, and first public response.
- Legacy states and messages migrate without losing history or URLs.
- Duplicate idempotency keys and webhooks do not duplicate records.
- Non-billable time is excluded; prepaid balances and delivered hours remain reconcilable.
- Returns cannot exceed delivered quantities; serials flow into repairs.
- Refunds require approval and finance authorization.
- AI never sends, closes, escalates, refunds, or fulfills without human confirmation.
