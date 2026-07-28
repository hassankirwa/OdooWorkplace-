import logging


_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """Backfill company/stage values and wire TechServe type→team defaults."""
    companies = env["res.company"].search([])
    default_company = env.company

    # Rename the main company on a fresh TechServe database.
    if default_company.name in ("My Company", "YourCompany", "Company"):
        default_company.write(
            {
                "name": "TechServe Kenya Ltd",
                "email": "support@techserve.ke",
                "phone": "+254 700 000 000",
            }
        )
        kenya = env["res.country"].search([("code", "=", "KE")], limit=1)
        if kenya:
            default_company.country_id = kenya.id

    company_models = (
        "helpdesk.team",
        "helpdesk.sla.policy",
        "helpdesk.knowledge.article",
        "helpdesk.call.log",
        "helpdesk.category",
        "helpdesk.tag",
        "helpdesk.ticket.type",
        "helpdesk.channel",
        "helpdesk.workflow.rule",
    )
    for model_name in company_models:
        model = env[model_name].with_context(active_test=False)
        records = model.search([("company_id", "=", False)])
        if records:
            records.write({"company_id": default_company.id})

    _link_type_default_teams(env, default_company)

    tickets = env["helpdesk.ticket"].with_context(active_test=False).search([])
    for company in companies:
        company_tickets = tickets.filtered(
            lambda ticket: not ticket.company_id or ticket.company_id == company
        )
        company_tickets.filtered(lambda ticket: not ticket.company_id).write(
            {"company_id": company.id}
        )
        for state in set(company_tickets.mapped("state")):
            stage = env["helpdesk.ticket.stage"].search(
                [
                    ("legacy_state", "=", state),
                    ("company_id", "in", [False, company.id]),
                ],
                order="company_id desc, sequence, id",
                limit=1,
            )
            if stage:
                company_tickets.filtered(
                    lambda ticket: ticket.state == state and not ticket.stage_id
                ).with_context(helpdesk_skip_stage_sync=True).write(
                    {"stage_id": stage.id}
                )
            else:
                _logger.warning(
                    "No helpdesk stage found for legacy state %s in company %s",
                    state,
                    company.display_name,
                )


def _link_type_default_teams(env, company):
    mapping = {
        "helpdesk_core.ticket_type_incident": "helpdesk_core.team_service_desk_l1",
        "helpdesk_core.ticket_type_service_request": "helpdesk_core.team_service_desk_l1",
        "helpdesk_core.ticket_type_access_request": "helpdesk_core.team_service_desk_l1",
        "helpdesk_core.ticket_type_complaint": "helpdesk_core.team_service_desk_l1",
        "helpdesk_core.ticket_type_billing_query": "helpdesk_core.team_billing",
        "helpdesk_core.ticket_type_change_request": "helpdesk_core.team_projects",
        "helpdesk_core.ticket_type_preventive_maintenance": "helpdesk_core.team_field_nairobi",
        "helpdesk_core.ticket_type_warranty_claim": "helpdesk_core.team_security_systems",
    }
    for type_xmlid, team_xmlid in mapping.items():
        try:
            ticket_type = env.ref(type_xmlid)
            team = env.ref(team_xmlid)
        except ValueError:
            continue
        if not ticket_type.default_team_id:
            ticket_type.default_team_id = team.id
        if not ticket_type.company_id:
            ticket_type.company_id = company.id
