/** @odoo-module **/

import { Component, onMounted, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

/**
 * Home action: open the real MuK / Odoo Apps switcher (fullscreen grid).
 * App icons are already filtered by menu security groups (role).
 */
export class HelpdeskAppsHome extends Component {
    static template = xml`
        <div class="o_helpdesk_apps_home_host"/>
    `;
    static props = { ...standardActionServiceProps };

    setup() {
        onMounted(() => {
            // Let the navbar finish rendering, then open MuK AppsMenu.
            setTimeout(() => this._openMukAppsMenu(), 50);
            setTimeout(() => this._openMukAppsMenu(), 300);
        });
    }

    _openMukAppsMenu() {
        if (document.querySelector(".mk_app_menu.dropdown-menu, .o_navbar_apps_menu .dropdown-menu")) {
            return;
        }
        const toggle = document.querySelector(
            '.o_navbar_apps_menu button[title="Home Menu"], .o_navbar_apps_menu button[data-hotkey="h"], .o_navbar_apps_menu button'
        );
        toggle?.click();
    }
}

registry.category("actions").add("helpdesk_core.apps_home", HelpdeskAppsHome);
