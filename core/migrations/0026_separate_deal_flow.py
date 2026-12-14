"""Deal flow and portfolio apart: invested deals point to their portfolio company, other deals on a portfolio
company move to a pipeline twin of it. A migration of its own: the new column's index must exist first."""

from django.db import migrations


TWIN_FIELDS = ["name", "legal_name", "country", "city", "website", "sector", "description", "aliases", "fund_id"]


def separate(apps, schema_editor):
    """Invested deals point to their portfolio company; other deals on a portfolio company move to a
    pipeline twin of it, so that the portfolio record only holds the portfolio's data."""
    Company = apps.get_model("core", "Company")
    Deal = apps.get_model("core", "Deal")
    Document = apps.get_model("core", "Document")
    Interaction = apps.get_model("core", "Interaction")
    InboundEmail = apps.get_model("core", "InboundEmail")
    twins = {}
    for deal in Deal.objects.exclude(company__status="prospect").select_related("company"):
        company = deal.company
        if deal.stage == "invested":
            Deal.objects.filter(pk=deal.pk).update(portfolio_company=company)
            continue
        twin = twins.get(company.pk) or Company.objects.filter(status="prospect", name__iexact=company.name,
                                                               fund_id=company.fund_id).first()
        if twin is None:
            twin = Company.objects.create(status="prospect", **{f: getattr(company, f) for f in TWIN_FIELDS})
        twins[company.pk] = twin
        Deal.objects.filter(pk=deal.pk).update(company=twin, portfolio_company=company)
        Document.objects.filter(deal=deal).update(company=twin, folder=None)
        Interaction.objects.filter(deal=deal).update(company=twin)
        InboundEmail.objects.filter(deal=deal).update(company=twin)
    for deal in Deal.objects.filter(stage="invested", portfolio_company__isnull=True):
        Deal.objects.filter(pk=deal.pk).update(portfolio_company=deal.company_id)



class Migration(migrations.Migration):
    dependencies = [("core", "0025_deal_portfolio_company")]

    operations = [migrations.RunPython(separate, migrations.RunPython.noop)]
