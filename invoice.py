import argparse
import calendar
import datetime
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

import pypandoc

CLOCKIFY_API = "https://api.clockify.me/api/v1"
_DURATION = re.compile(
    r"^P(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?"
    r"(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$"
)
_MONTHS = {}
for _index in range(1, 13):
    _MONTHS[calendar.month_name[_index].lower()] = _index
    _MONTHS[calendar.month_abbr[_index].lower()] = _index


# === Step 1: Create Markdown Invoice ===
def create_invoice_md(config):
    """Create a markdown invoice from config data."""
    # Read template
    with open("invoice_template.md", "r", encoding="utf-8") as template_file:
        template = template_file.read()

    # Prepare data
    date = datetime.date.today().strftime("%B %d, %Y")

    # Calculate total amount
    total = 0
    services_rows = []
    for service in config["services"]:
        # Handle both old format (string) and new format (dict with hours)
        if isinstance(service, dict):
            description = service["description"]
            hours = service["hours"]
        else:
            # Backward compatibility for old string format
            description = service
            hours = config.get("hours", 0)

        rate = config["hourly_rate"]
        amount = hours * rate
        total += amount
        row = (
            f"| {description} | {float(hours):.2f} | "
            f"{rate:.2f} | {amount:.2f} |"
        )
        services_rows.append(row)

    # Process expenses
    expenses_rows = []
    expenses = config.get("expenses", [])
    for expense in expenses:
        description = expense.get("description", "")
        amount = expense.get("amount", 0.0)
        total += amount
        row = f"| {description} | {amount:.2f} |"
        expenses_rows.append(row)

    # Fill in template
    md_content = template.format(
        invoice_number=config["invoice_number"],
        date=date,
        billing_period=config.get("billing_period", "N/A"),
        # Business information
        business_name=config.get("business", {}).get(
            "name", "Your Business Name"
        ),
        business_address=config.get("business", {}).get("address", ""),
        business_city_state_zip=config.get("business", {}).get(
            "city_state_zip", ""
        ),
        business_email=config.get("business", {}).get("email", ""),
        business_phone=config.get("business", {}).get("phone", ""),
        business_tax_id=config.get("business", {}).get("tax_id", ""),
        # Client information
        client_name=config.get("client", {}).get(
            "name", config.get("client_name", "")
        ),
        client_address=config.get("client", {}).get("address", ""),
        client_city_state_zip=config.get("client", {}).get(
            "city_state_zip", ""
        ),
        client_contact_person=config.get("client", {}).get(
            "contact_person", ""
        ),
        client_email=config.get("client", {}).get("email", ""),
        # Services and payment
        services_rows="\n".join(services_rows),
        expenses_rows="\n".join(expenses_rows),
        total=f"{total:.2f}",
        payment_terms=config.get("payment_terms", "Net 30"),
        payment_method=config.get("payment_method", "Bank Transfer"),
    )

    return md_content


# === Step 2: Save as Markdown and Export to PDF ===
def save_invoice(config):
    """Save invoice as markdown file and export to PDF."""
    md_invoice = create_invoice_md(config)

    # Create output folder if it doesn't exist
    output_folder = config.get("output_folder", "invoices")
    os.makedirs(output_folder, exist_ok=True)

    # Generate filename with date
    date_str = datetime.date.today().strftime("%Y%m%d")
    base_md_filename = f"invoice_{config['invoice_number']}_{date_str}.md"
    base_pdf_filename = f"invoice_{config['invoice_number']}_{date_str}.pdf"

    # Check for existing files and append number if needed
    md_file = os.path.join(output_folder, base_md_filename)
    pdf_file = os.path.join(output_folder, base_pdf_filename)

    counter = 1
    while os.path.exists(md_file) or os.path.exists(pdf_file):
        base_md_filename = (f"invoice_{config['invoice_number']}_"
                            f"{date_str}_{counter}.md")
        base_pdf_filename = (f"invoice_{config['invoice_number']}_"
                             f"{date_str}_{counter}.pdf")
        md_file = os.path.join(output_folder, base_md_filename)
        pdf_file = os.path.join(output_folder, base_pdf_filename)
        counter += 1

    # Save as markdown
    with open(md_file, "w", encoding="utf-8") as md_file_handle:
        md_file_handle.write(md_invoice)

    # Convert markdown to PDF using pdfroff
    pypandoc.convert_text(
        md_invoice, "pdf", format="md",
        outputfile=pdf_file,
        extra_args=['--pdf-engine=pdfroff', '--standalone']
    )

    print(f"✅ Invoice saved as {md_file} and {pdf_file}")


def load_dotenv(path=".env"):
    """Load KEY=VALUE pairs from .env without overriding existing vars."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(
                key.strip(), value.strip().strip('"').strip("'")
            )


def parse_billing_period(billing_period):
    """Return the inclusive start and end dates for a billing period."""
    text = billing_period.replace("–", "-").replace("—", "-")
    text = re.sub(r"\s+", " ", text).strip()

    iso_match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2})\s*(?:to|-)\s*(\d{4}-\d{2}-\d{2})", text
    )
    if iso_match:
        return (
            datetime.date.fromisoformat(iso_match.group(1)),
            datetime.date.fromisoformat(iso_match.group(2)),
        )

    us_match = re.fullmatch(
        r"(\d{1,2}/\d{1,2}/\d{4})\s*(?:to|-)\s*(\d{1,2}/\d{1,2}/\d{4})",
        text,
    )
    if us_match:
        start = datetime.datetime.strptime(us_match.group(1), "%m/%d/%Y")
        end = datetime.datetime.strptime(us_match.group(2), "%m/%d/%Y")
        return start.date(), end.date()

    same_month = re.fullmatch(
        r"([A-Za-z]+)\s+(\d{1,2})\s*-\s*(\d{1,2}),\s*(\d{4})", text
    )
    if same_month:
        month = _month_number(same_month.group(1))
        year = int(same_month.group(4))
        return (
            datetime.date(year, month, int(same_month.group(2))),
            datetime.date(year, month, int(same_month.group(3))),
        )

    two_months = re.fullmatch(
        r"([A-Za-z]+)\s+(\d{1,2})\s*-\s*([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})",
        text,
    )
    if two_months:
        year = int(two_months.group(5))
        return (
            datetime.date(
                year, _month_number(two_months.group(1)), int(two_months.group(2))
            ),
            datetime.date(
                year, _month_number(two_months.group(3)), int(two_months.group(4))
            ),
        )

    cross_year = re.fullmatch(
        r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})\s*-\s*"
        r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})",
        text,
    )
    if cross_year:
        return (
            datetime.date(
                int(cross_year.group(3)),
                _month_number(cross_year.group(1)),
                int(cross_year.group(2)),
            ),
            datetime.date(
                int(cross_year.group(6)),
                _month_number(cross_year.group(4)),
                int(cross_year.group(5)),
            ),
        )

    raise ValueError(
        "Unrecognized billing_period "
        f"{billing_period!r}. Use 'November 1-15, 2026', "
        "'November 9-November 22, 2026', or '2026-11-01 to 2026-11-15'."
    )


def _month_number(name):
    month = _MONTHS.get(name.lower())
    if month is None:
        raise ValueError(f"Unknown month {name!r} in billing_period")
    return month


def duration_seconds(duration):
    """Convert a Clockify ISO-8601 duration such as PT1H30M to seconds."""
    if not duration:
        return 0
    match = _DURATION.fullmatch(duration)
    if not match:
        raise ValueError(f"Unrecognized Clockify duration {duration!r}")
    days = int(match.group("days") or 0)
    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    seconds = float(match.group("seconds") or 0)
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def clockify_request(api_key, path, params=None):
    """GET a Clockify API path and return decoded JSON."""
    url = f"{CLOCKIFY_API}{path}"
    if params:
        query = urllib.parse.urlencode(
            {key: value for key, value in params.items() if value is not None}
        )
        url = f"{url}?{query}"
    request = urllib.request.Request(
        url,
        headers={"X-Api-Key": api_key, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Clockify API returned {exc.code} for {path}: {detail}"
        ) from exc


def fetch_clockify_entries(config):
    """Fetch this user's time entries for the config billing period."""
    load_dotenv()
    clockify_cfg = config.get("clockify") or {}
    api_key = os.environ.get("CLOCKIFY_API_KEY") or clockify_cfg.get("api_key")
    if not api_key:
        raise RuntimeError(
            "Set CLOCKIFY_API_KEY in .env to pull hours from Clockify."
        )

    user = clockify_request(api_key, "/user")
    user_id = clockify_cfg.get("user_id") or user.get("id")
    workspaces = _clockify_workspaces(api_key, clockify_cfg, user)
    timezone_name = (user.get("settings") or {}).get("timeZone") or "UTC"
    start_date, end_date = parse_billing_period(config["billing_period"])
    timezone = ZoneInfo(timezone_name)
    start_utc = datetime.datetime.combine(
        start_date, datetime.time.min, tzinfo=timezone
    ).astimezone(datetime.timezone.utc)
    end_utc = datetime.datetime.combine(
        end_date, datetime.time.max, tzinfo=timezone
    ).astimezone(datetime.timezone.utc)
    window = {
        "start": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "page-size": 200,
        "hydrated": "true",
    }

    entries = []
    for workspace in workspaces:
        page = 1
        while page <= 50:
            batch = clockify_request(
                api_key,
                f"/workspaces/{workspace['id']}/user/{user_id}/time-entries",
                {**window, "page": page},
            )
            if not isinstance(batch, list):
                raise RuntimeError(f"Unexpected Clockify response: {batch}")
            for entry in batch:
                entry["_workspace"] = workspace["name"]
            entries.extend(batch)
            if len(batch) < 200:
                break
            page += 1

    kept = []
    running = 0
    for entry in entries:
        if entry.get("type") == "BREAK":
            continue
        interval = entry.get("timeInterval") or {}
        if not interval.get("duration"):
            running += 1
            continue
        if not _entry_in_period(entry, start_date, end_date, timezone):
            continue
        if clockify_cfg.get("billable_only") and not entry.get("billable"):
            continue
        kept.append(entry)
    if running:
        print(f"Clockify: skipped {running} running timer(s) with no duration")
    return kept


def _clockify_workspaces(api_key, clockify_cfg, user):
    """Workspaces to query. Defaults to every workspace on the account."""
    listed = clockify_request(api_key, "/workspaces")
    by_id = {
        workspace["id"]: workspace.get("name") or workspace["id"]
        for workspace in listed
    }
    requested = clockify_cfg.get("workspace_ids")
    if not requested and clockify_cfg.get("workspace_id"):
        requested = [clockify_cfg["workspace_id"]]
    if not requested:
        requested = list(by_id)
    workspaces = []
    for workspace_id in requested:
        workspaces.append({
            "id": workspace_id,
            "name": by_id.get(workspace_id) or workspace_id,
        })
    if not workspaces and user.get("activeWorkspace"):
        workspaces.append({
            "id": user["activeWorkspace"],
            "name": user["activeWorkspace"],
        })
    return workspaces


def _entry_in_period(entry, start_date, end_date, timezone):
    interval = entry.get("timeInterval") or {}
    zoned_start = interval.get("zonedStart")
    if zoned_start:
        entry_date = datetime.date.fromisoformat(zoned_start[:10])
    else:
        start = datetime.datetime.fromisoformat(
            interval["start"].replace("Z", "+00:00")
        )
        entry_date = start.astimezone(timezone).date()
    return start_date <= entry_date <= end_date


def _entry_project(entry):
    project = entry.get("project") or {}
    return {
        "id": entry.get("projectId") or project.get("id") or "",
        "name": project.get("name") or "Unassigned",
        "client": project.get("clientName") or "",
        "workspace": entry.get("_workspace") or "",
    }


def _service_filters(service, clockify_cfg, entries, match_description=True):
    """Resolve project and client filters for one service line."""
    def pick(name):
        if service.get(name):
            return service[name]
        return clockify_cfg.get(name)

    project_id = pick("project_id")
    project = pick("project")
    client = pick("client")
    if match_description and not any((project_id, project, client)):
        description = service.get("description", "").strip().lower()
        names = {_entry_project(entry)["name"].lower() for entry in entries}
        if description and description in names:
            project = service["description"]
    return project_id, project, client


def _entry_matches(entry, project_id, project, client):
    info = _entry_project(entry)
    if project_id and info["id"] != project_id:
        return False
    if project and info["name"].lower() != project.lower():
        return False
    if client and info["client"].lower() != client.lower():
        return False
    return True


def _has_explicit_filter(service, clockify_cfg):
    return any(
        service.get(name) or clockify_cfg.get(name)
        for name in ("project", "project_id", "client")
    )


def _group_by(service, clockify_cfg, pending_count, entries):
    """How to split one hour-less service. Defaults to one row per project."""
    choice = service.get("group_by")
    if not choice and pending_count == 1:
        choice = clockify_cfg.get("group_by")
    if choice in ("total", "none"):
        return None
    if choice == "project":
        return "project"
    if pending_count == 1 and not _has_explicit_filter(service, clockify_cfg):
        description = service.get("description", "").strip().lower()
        names = {_entry_project(entry)["name"].lower() for entry in entries}
        if description not in names:
            return "project"
    return None


def _group_projects(entries):
    """Group entries by project. Repeat a workspace suffix when names collide."""
    workspaces_for_name = {}
    for entry in entries:
        info = _entry_project(entry)
        workspaces_for_name.setdefault(info["name"].lower(), set()).add(
            info["workspace"]
        )
    duplicate_names = {
        name for name, workspaces in workspaces_for_name.items()
        if len(workspaces) > 1
    }
    grouped = {}
    for entry in entries:
        info = _entry_project(entry)
        if info["name"].lower() in duplicate_names and info["workspace"]:
            description = f"{info['name']} ({info['workspace']})"
        else:
            description = info["name"]
        grouped.setdefault(description, []).append(entry)
    return sorted(grouped.items())


def _hours(entries):
    seconds = sum(
        duration_seconds((entry.get("timeInterval") or {}).get("duration"))
        for entry in entries
    )
    return round(seconds / 3600, 2)


def apply_clockify_hours(config):
    """Fill service lines that omit hours with Clockify time."""
    services = config.get("services") or []
    pending = [
        service for service in services
        if isinstance(service, dict) and "hours" not in service
    ]
    if not pending:
        return

    entries = fetch_clockify_entries(config)
    clockify_cfg = config.get("clockify") or {}
    resolved = []
    for service in services:
        if not isinstance(service, dict) or "hours" in service:
            resolved.append(service)
            continue
        group_by = _group_by(service, clockify_cfg, len(pending), entries)
        project_id, project, client = _service_filters(
            service,
            clockify_cfg,
            entries,
            match_description=group_by != "project",
        )
        matched = [
            entry for entry in entries
            if _entry_matches(entry, project_id, project, client)
        ]
        if group_by == "project":
            for description, grouped_entries in _group_projects(matched):
                hours = _hours(grouped_entries)
                resolved.append({
                    "description": description,
                    "hours": hours,
                })
                workspace = _entry_project(grouped_entries[0])["workspace"]
                print(
                    f"Clockify: {description} [{workspace}]: "
                    f"{hours:.2f} hours from {len(grouped_entries)} entries"
                )
            continue

        hours = _hours(matched)
        service = dict(service)
        service["hours"] = hours
        resolved.append(service)
        print(
            f"Clockify: {service['description']}: {hours:.2f} hours "
            f"from {len(matched)} entries"
        )
    config["services"] = resolved


# === Main ===
if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Generate invoice from config file"
    )
    parser.add_argument(
        "--config", "-c", default="config.json",
        help="Path to config file (default: config.json)"
    )
    args = parser.parse_args()

    # Load config
    with open(args.config, "r", encoding="utf-8") as config_file:
        cfg = json.load(config_file)

    apply_clockify_hours(cfg)
    save_invoice(cfg)
