"""Attach each existing investment to its financing round: same round name, or the round closest in date
(within 60 days). Investments without a matching round stay on their own line."""

from django.db import migrations


def link(apps, schema_editor):
    Investment = apps.get_model("core", "Investment")
    FundingRound = apps.get_model("core", "FundingRound")
    for inv in Investment.objects.filter(funding_round__isnull=True).select_related("deal"):
        rounds = list(FundingRound.objects.filter(company_id=inv.company_id))
        if not rounds:
            continue
        names = {n.strip().lower() for n in (inv.round_name, inv.deal.round_name if inv.deal_id else None,
                                             inv.notes) if n and n.strip()}
        match = next((r for r in rounds if r.round_name.strip().lower() in names), None)
        if match is None:
            dated = [r for r in rounds if r.announced_on and abs((r.announced_on - inv.invest_date).days) <= 60]
            match = min(dated, key=lambda r: abs((r.announced_on - inv.invest_date).days), default=None)
        if match is not None:
            Investment.objects.filter(pk=inv.pk).update(funding_round=match)


class Migration(migrations.Migration):
    dependencies = [("core", "0028_investment_funding_round")]

    operations = [migrations.RunPython(link, migrations.RunPython.noop)]
