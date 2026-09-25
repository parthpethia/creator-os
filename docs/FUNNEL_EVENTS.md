# CreatorOS funnel events

The public funnel uses `POST /api/funnel` and emits structured deployment logs. It does not send script text, email addresses, passwords, tokens, IP-derived profile fields, or user identifiers.

| Event | Meaning |
| --- | --- |
| `homepage_cta_clicked` | A visitor chose the preview from the homepage. |
| `preview_started` / `preview_completed` | A visitor opened or completed the labeled sample preview. |
| `signup_started` / `signup_completed` | An account creation attempt began or a session was created. |
| `first_content_added` | A signed-in creator submitted their first content item. |
| `first_script_produced` | A signed-in creator produced their first script. |
| `return_visit` | A signed-in creator returned to the dashboard. |

The route accepts only this allowlist and only the optional `surface` and `method` fields. Connect the structured logs to the team’s approved analytics or observability destination before using these events for reporting. No conversion numbers are displayed in-product.
