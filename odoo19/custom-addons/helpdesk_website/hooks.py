def post_init_hook(env):
    """Brand the default website and ensure Support Center menu entries exist."""
    website = env["website"].search([], limit=1)
    if not website:
        return

    website.write({"name": "TechServe Kenya"})
    root = website.menu_id
    if not root:
        return

    Menu = env["website.menu"]
    desired = [
        ("Support", "/support", 15),
        ("Report a problem", "/support/report", 16),
    ]
    for name, url, sequence in desired:
        existing = Menu.search(
            [
                ("website_id", "=", website.id),
                ("url", "=", url),
                ("parent_id", "=", root.id),
            ],
            limit=1,
        )
        if existing:
            existing.write({"name": name, "sequence": sequence})
        else:
            Menu.create(
                {
                    "name": name,
                    "url": url,
                    "parent_id": root.id,
                    "website_id": website.id,
                    "sequence": sequence,
                }
            )
