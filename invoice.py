import argparse
import datetime
import json
import os

import pypandoc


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
        row = f"| {description} | {hours} | {rate:.2f} | {amount:.2f} |"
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

    save_invoice(cfg)
