---
name: odoo19-helpdesk-extension
description: Plan, audit, implement, review, test, or troubleshoot Odoo 19 Community helpdesk extensions built around the third-party support_helpdesk_ticket addon. Use for ticket workflow, SLA, portal, security, multi-company, native Odoo views, Owl dashboards, timesheets and billing, field service, after-sales, knowledge, live chat, telephony, REST APIs, or AI assistance in this helpdesk program.
---

# Odoo 19 Helpdesk Extension

Build a native Odoo 19 Community helpdesk suite without editing the purchased addon.

## Start with project truth

1. Read [references/helpdesk-project-memory.md](references/helpdesk-project-memory.md).
2. Inspect the installed `support_helpdesk_ticket` source before inheriting any model, view, controller, action, group, or record rule.
3. Treat the memory as architectural guidance and the current source/database as runtime truth.
4. Identify whether the task hardens existing vendor functionality or fills a genuine gap. Do not duplicate features already present.

## Preserve the extension boundary

- Keep `support_helpdesk_ticket` as the vendor base.
- Put changes in focused `helpdesk_*` addons under `odoo19/custom-addons`.
- Depend on `support_helpdesk_ticket` and the minimum relevant Community addons.
- Override models, views, controllers, rules, and data through normal Odoo inheritance or stable external IDs.
- Do not copy Enterprise Helpdesk or Field Service code.
- Use migrations for stored-field, workflow, security, and canonical-message changes.

## Follow the implementation order

1. Stabilize compatibility and security.
2. Add the shared core integration layer and native ticket UX.
3. Add timesheets and billing.
4. Add returns, repairs, refunds, and replacements.
5. Add field-service workflows on Community project tasks.
6. Extend the existing knowledge base and Help Center.
7. Integrate live chat and provider-neutral telephony.
8. Add the versioned REST API and webhooks.
9. Add provider-neutral, human-approved AI assistance.

Do not begin a later phase when its data ownership, permissions, or prerequisite links are unresolved.

## Apply Odoo 19 design rules

- Use `<list>` for list view roots.
- Use inherited XML list, form, kanban, calendar, pivot, graph, search, and portal views for standard work.
- Use Owl only for interaction that standard views cannot express well, primarily the overview dashboard.
- Keep `mail.thread` chatter as the canonical conversation; bridge and retire the vendor custom message stream safely.
- Keep workflow actions in the form header, related records in smart buttons, secondary content in tabs, and chatter outside the notebook.
- Use standard Odoo typography, Bootstrap utilities, badges, buttons, icons, SCSS variables, and responsive behavior.
- Make every dashboard KPI or chart open its underlying records.

## Enforce security before convenience

- Add `company_id`, company consistency, and company-aware rules to operational models.
- Default portal contacts to their own tickets; grant company-wide access only through explicit delegation.
- Require authenticated portal submission unless a task explicitly introduces a hardened anonymous flow.
- Avoid broad `sudo()`. Verify identity, ownership, company, access token, and operation before narrowly scoped elevation.
- Separate agent, team leader, manager, billing, API, portal, and administrator capabilities.
- Restrict internal notes, costs, timesheets, escalation details, and financial actions by role.
- Validate attachments by size, MIME type, ownership, and access path.

## Preserve canonical business records

- Use project tasks and analytic timesheets for work and time.
- Use sale order lines for delivered-hour billing and link any support entitlement layer to them.
- Use stock return wizards, repair orders, account move reversal flows, and standard deliveries.
- Require explicit approvals for refunds and other financial actions.
- Extend `helpdesk.knowledge.article`; do not create a parallel article engine.
- Keep AI advisory and require human confirmation for messages, closure, escalation, refunds, and fulfillment.

## Verify proportionately

- Add Python tests for models, rules, SLA calculations, migrations, and business flows.
- Add HTTP tests for portal, API, webhooks, tokens, attachments, and idempotency.
- Add JavaScript tests for Owl services/components and tours for critical user journeys.
- Test at least two companies, two unrelated customers, every security role, working calendars, holidays, paused/reopened tickets, and duplicate external requests.
- Run module installation and upgrade tests in a disposable Odoo 19 database.
- Report vendor defects separately from extension defects and never hide a failing prerequisite.
