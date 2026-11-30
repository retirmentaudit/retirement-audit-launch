"""Lease-versus-buy arithmetic. No network."""

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP

from engine import (
    analyze,
    build,
    depreciation_what_ifs,
    foregone_growth,
    make_sample,
    mileage_what_ifs,
    money,
    money_factor,
    plan_from_dict,
    plan_to_dict,
    resale_value,
    scheduled_payment,
)


def _cents(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def test_sample_lease_payment_matches_the_published_steps():
    result = analyze(make_sample("Texas"))
    assert result.ok
    lease = result.lease
    assert lease.money_factor == Decimal("0.00250000")
    assert money_factor(Decimal("6")) == Decimal("0.00250000")
    assert lease.residual == Decimal("19250.00")
    assert lease.adjusted_cap == Decimal("31695.00")
    assert lease.depreciation == _cents((Decimal("31695") - Decimal("19250")) / Decimal(36))
    assert lease.rent_charge == _cents((Decimal("31695") + Decimal("19250")) * Decimal("0.0025"))
    assert lease.base_payment == Decimal("473.05")
    assert lease.monthly_tax == _cents(Decimal("473.05") * Decimal("0.06"))
    assert lease.payment == Decimal("501.43")
    assert lease.due_at_signing == Decimal("2501.43")
    assert lease.overage == Decimal("0.00")
    assert lease.total_cash == money(lease.payment * 36 + Decimal("2000") + lease.end_charges)


def test_sample_buy_side_and_the_close_call():
    result = analyze(make_sample())
    buy = result.buy
    assert buy.sales_tax == Decimal("1980.00")
    assert buy.amount_financed == Decimal("32480.00")
    assert buy.scheduled_payment == scheduled_payment(Decimal("32480"), Decimal("6.9"), 60)
    assert buy.scheduled_payment == Decimal("641.61")
    assert buy.resale == resale_value(Decimal("33000"), Decimal("15"), 36)
    assert buy.resale == Decimal("20266.13")
    assert buy.equity == money(buy.resale - buy.remaining_balance)
    assert result.lower == "buy"
    assert result.gap == Decimal("206.19")
    assert result.opportunity_on == "buy"
    assert result.opportunity_cost == foregone_growth(Decimal("498.57"), Decimal("4"), 36)
    assert result.buy_net == money(
        Decimal("3000") + buy.payments_in_window - buy.equity + result.opportunity_cost
    )
    assert result.lease_net == result.lease.total_cash
    # The lease payment is lower. The 36-month cost is not.
    assert result.lease.payment < buy.scheduled_payment
    assert result.buy.months == 60
    assert result.buy.rows[-1].balance == Decimal("0.00")


def test_residual_uses_msrp_and_miles_add_the_contract_charge():
    base = make_sample()
    higher_msrp = analyze(replace(base, msrp=Decimal("40000.00")))
    assert higher_msrp.lease.residual == Decimal("22000.00")
    assert higher_msrp.lease.payment < analyze(base).lease.payment
    over = analyze(replace(base, miles_expected=15000))
    assert over.lease.overage == Decimal("1800.00")
    assert over.lease.total_cash == analyze(base).lease.total_cash + Decimal("1800.00")


def test_depreciation_can_flip_the_result():
    rows = {row.label: row for row in depreciation_what_ifs(make_sample())}
    assert rows["10% a year"].lower == "buy"
    assert rows["10% a year"].gap == Decimal("3997.06")
    assert rows["15% a year (what you typed)"].lower == "buy"
    assert rows["15% a year (what you typed)"].gap == Decimal("206.19")
    assert rows["20% a year"].lower == "lease"
    assert rows["20% a year"].gap == Decimal("3163.94")
    miles = mileage_what_ifs(make_sample())
    assert miles[-1].lease_net == miles[0].lease_net + Decimal("1800.00")


def test_validation_and_round_trip():
    sample = make_sample()
    assert plan_from_dict(plan_to_dict(sample)) == sample
    blank = build({"selling_price": 0, "msrp": 0, "state": "TX", "lease_months": 36, "buy_months": 60,
                    "lease_apr": 6, "buy_apr": 6, "residual_percent": 55, "start_year": 2027, "start_month": 1,
                    "miles_allowed": 12000, "miles_expected": 12000})
    assert blank.ok is False
    assert any("selling price" in error.lower() for error in blank.errors)
    bad_residual = build({
        "nickname": "Car", "msrp": "30000", "selling_price": "30000", "state": "NY",
        "lease_months": 36, "buy_months": 60, "lease_apr": 5, "buy_apr": 5, "residual_percent": 90,
        "cap_reduction": "20000", "acquisition_fee": 0, "disposition_fee": 0,
        "miles_allowed": 10000, "miles_expected": 10000, "overage_cents": 0,
        "buy_down": 0, "buy_fees": 0, "tax_percent": 0, "depreciation_percent": 15,
        "opportunity_percent": 0, "selling_cost": 0, "start_year": 2027, "start_month": 1,
    })
    assert bad_residual.ok is False
    assert any("residual" in error.lower() for error in bad_residual.errors)
