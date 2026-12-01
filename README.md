# Invoice Generator

A Python-based invoice generator that creates professional PDF invoices from configuration files, with support for Clockify to automatically fill tracked hours.

## Features

- Generate professional invoices in PDF format
- Markdown-based templating system
- Automatic hours tracking via the Clockify API
- Support for expenses and multiple services
- Configurable business and client information
- Automatic date-based file naming

## Installation

This project uses Pipenv for dependency management. To install dependencies:

```bash
pipenv install
```

## Configuration

Create a configuration JSON file (or use `sample.config.json` as a template) with the following structure:

```json
{
    "business": {
        "name": "Your Company Name",
        "address": "123 Main Street",
        "city_state_zip": "San Francisco, CA 94102",
        "email": "billing@yourcompany.com",
        "phone": "+1 (555) 123-4567",
        "tax_id": "EIN: 12-3456789"
    },
    "client": {
        "name": "Acme Corp",
        "address": "456 Business Ave",
        "city_state_zip": "New York, NY 10001",
        "contact_person": "Jane Smith",
        "email": "jane.smith@acmecorp.com"
    },
    "billing_period": "September 1-30, 2025",
    "services": [
        {
            "description": "Software Development - API Integration",
            "hours": 10
        },
        {
            "description": "Consulting"
        }
    ],
    "hourly_rate": 120.0,
    "invoice_number": 101,
    "payment_terms": "Due within 14 days",
    "payment_method": "Bank Transfer / PayPal / Check",
    "output_folder": "invoices",
    "clockify": {
        "group_by": "project"
    }
}
```

### Service Hours

Services can be configured in two ways:

1. **Manual Hours**: Specify the hours directly in the service object
   ```json
   {
       "description": "Software Development",
       "hours": 10
   }
   ```

2. **Clockify**: Omit `hours` and the generator sums Clockify time for the billing period
   ```json
   {
       "description": "Platform API"
   }
   ```
   A description that exactly matches a Clockify project name is limited to that project. Otherwise the line includes every entry in the period. Set `project`, `project_id`, or `client` on the service to filter explicitly.

## Clockify

Put your API key in `.env` (this file is gitignored):

```bash
CLOCKIFY_API_KEY=your_key_here
```

Clockify → Profile Settings → API. The key is sent as the `X-Api-Key` header. The generator uses the key's user and timezone, and pulls every workspace on the account. Set `workspace_id` or `workspace_ids` to limit that.

Optional `clockify` block:

```json
"clockify": {
    "workspace_ids": ["optional", "limit to these ids"],
    "client": "Acme Corp",
    "project": "Platform API",
    "group_by": "project",
    "billable_only": false
}
```

- With no `client`, `project`, or `project_id`, one hour-less service becomes a row for every project that has time, across every workspace.
- `client` and `project` apply to any service line that does not set its own filter.
- `group_by: "total"` keeps those entries on a single row. `group_by: "project"` splits a filtered line into one row per project.
- The same project name in two workspaces is labeled `Project (Workspace)`.
- `billable_only` drops entries Clockify does not mark billable. Leave this off when time is tracked but not flagged billable.

`billing_period` selects the entries. Supported formats:

- `"November 1-24, 2026"`
- `"November 9-November 22, 2026"`
- `"2026-11-01 to 2026-11-15"`
- `"11/01/2026 - 11/15/2026"`

Dates are interpreted in the timezone on your Clockify profile. A timer that is still running is skipped.

## Usage

Run the invoice generator with:

```bash
pipenv run inv --config your_config.json
```

Or without pipenv:

```bash
pipenv run python invoice.py --config your_config.json
```

If no config file is specified, it defaults to `config.json`.

## Output

The generator creates two files in the specified output folder:

- Markdown version: `invoice_[number]_[date].md`
- PDF version: `invoice_[number]_[date].pdf`

If files with the same name already exist, a counter is appended: `invoice_101_20251117_1.pdf`

## Requirements

- Python 3.12+
- pypandoc
- pandoc (system requirement for PDF generation)

## Troubleshooting

### Clockify

- **No hours returned**: Check that `billing_period` covers the dates on the time entries, and that `client` or `project` matches the Clockify name exactly.
- **Authentication error**: Confirm `CLOCKIFY_API_KEY` in `.env`. Workspace subdomain keys only work for that workspace.
- **Hours on the wrong day**: Ranges use the timezone saved on your Clockify profile.

### PDF Generation Issues

- Ensure `pandoc` and `pdfroff` are installed on your system
- On Ubuntu/Debian: `sudo apt-get install pandoc groff`
- On macOS: `brew install pandoc`

## License

This project is provided as-is for personal and commercial use.

