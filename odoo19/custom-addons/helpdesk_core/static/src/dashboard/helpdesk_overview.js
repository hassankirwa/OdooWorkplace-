/** @odoo-module **/

import { loadBundle } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";

const CHART_COLORS = [
    "#0d6efd",
    "#198754",
    "#ffc107",
    "#dc3545",
    "#6f42c1",
    "#0dcaf0",
    "#fd7e14",
    "#6c757d",
];

export class HelpdeskOverviewDashboard extends Component {
    static template = "helpdesk_core.OverviewDashboard";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = useState({
            loading: true,
            data: {
                kpis: [],
                stage_distribution: [],
                team_workload: [],
                trend: [],
                work_queue: [],
            },
        });
        this.stageCanvasRef = useRef("stageChart");
        this.trendCanvasRef = useRef("trendChart");
        this.stageChart = null;
        this.trendChart = null;

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.loadDashboard();
        });
        onMounted(() => this.renderCharts());
        onWillUnmount(() => this.destroyCharts());
    }

    async loadDashboard() {
        this.state.loading = true;
        try {
            const data = await this.orm.call("helpdesk.ticket", "get_overview_dashboard", []);
            this.state.data = data || {
                kpis: [],
                stage_distribution: [],
                team_workload: [],
                trend: [],
                work_queue: [],
            };
        } catch (error) {
            this.notification.add(_t("Could not load Helpdesk Overview."), { type: "danger" });
            throw error;
        } finally {
            this.state.loading = false;
        }
    }

    async refresh() {
        await this.loadDashboard();
        this.renderCharts();
    }

    destroyCharts() {
        if (this.stageChart) {
            this.stageChart.destroy();
            this.stageChart = null;
        }
        if (this.trendChart) {
            this.trendChart.destroy();
            this.trendChart = null;
        }
    }

    renderCharts() {
        this.destroyCharts();
        const Chart = window.Chart;
        if (!Chart) {
            return;
        }
        this.renderStageChart(Chart);
        this.renderTrendChart(Chart);
    }

    renderStageChart(Chart) {
        const canvas = this.stageCanvasRef.el;
        if (!canvas) {
            return;
        }
        const rows = this.state.data.stage_distribution || [];
        this.stageChart = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: rows.map((row) => row.label),
                datasets: [
                    {
                        data: rows.map((row) => row.count),
                        backgroundColor: rows.map((_, index) => CHART_COLORS[index % CHART_COLORS.length]),
                        borderWidth: 0,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "bottom" },
                },
                onClick: (_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const row = rows[elements[0].index];
                    if (row) {
                        this.openDomain(row.label, row.domain);
                    }
                },
            },
        });
    }

    renderTrendChart(Chart) {
        const canvas = this.trendCanvasRef.el;
        if (!canvas) {
            return;
        }
        const rows = this.state.data.trend || [];
        this.trendChart = new Chart(canvas, {
            type: "bar",
            data: {
                labels: rows.map((row) => row.label),
                datasets: [
                    {
                        label: _t("Received"),
                        data: rows.map((row) => row.received),
                        backgroundColor: "#0d6efd",
                    },
                    {
                        label: _t("Resolved"),
                        data: rows.map((row) => row.resolved),
                        backgroundColor: "#198754",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "bottom" },
                },
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0 } },
                },
                onClick: (_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const { datasetIndex, index } = elements[0];
                    const row = rows[index];
                    if (!row) {
                        return;
                    }
                    if (datasetIndex === 0) {
                        this.openDomain(_t("Received %s", row.date), row.received_domain);
                    } else {
                        this.openDomain(_t("Resolved %s", row.date), row.resolved_domain);
                    }
                },
            },
        });
    }

    openDomain(name, domain) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            name: name || _t("Tickets"),
            res_model: "helpdesk.ticket",
            views: [
                [false, "list"],
                [false, "kanban"],
                [false, "form"],
            ],
            domain: domain || [],
            target: "current",
        });
    }

    onKpiClick(kpi) {
        return this.openDomain(kpi.label, kpi.domain);
    }

    onTeamClick(team) {
        return this.openDomain(team.label, team.domain);
    }

    onTicketClick(ticket) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "helpdesk.ticket",
            res_id: ticket.id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    maxTeamCount() {
        const counts = (this.state.data.team_workload || []).map((row) => row.count || 0);
        return Math.max(1, ...counts);
    }

    teamWidth(team) {
        return `${Math.round(((team.count || 0) / this.maxTeamCount()) * 100)}%`;
    }

    slaClass(sla) {
        if (sla === "breached") {
            return "text-bg-danger";
        }
        if (sla === "at_risk") {
            return "text-bg-warning";
        }
        if (sla === "paused") {
            return "text-bg-secondary";
        }
        return "text-bg-success";
    }
}

registry.category("actions").add("helpdesk_core.overview", HelpdeskOverviewDashboard);
