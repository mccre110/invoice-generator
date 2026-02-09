# Invoice #{invoice_number}

## From
**{business_name}**  
{business_address}  
{business_city_state_zip}  
Email: {business_email}  
Phone: {business_phone}  
{business_tax_id}

## Bill To
**{client_name}**  
{client_address}  
{client_city_state_zip}  
{client_contact_person}  
{client_email}

---

**Invoice Date:** {date}  
**Billing Period:** {billing_period}  
**Payment Terms:** {payment_terms}

---

## Services

| Description                 | Hours | Rate (USD) | Amount (USD) |
|-----------------------------|-------|------------|--------------|
{services_rows}

---

## Expenses
| Description | Amount (USD) |
|-------------|--------------|
{expenses_rows}

---

**Total Due:** ${total}

**Payment Method:** {payment_method}
