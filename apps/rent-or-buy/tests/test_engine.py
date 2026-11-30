"""Rent-versus-buy arithmetic. No network."""

from dataclasses import replace
from decimal import Decimal

from engine import (
    HousingInput,
    build_comparison,
    compare,
    housing_from_dict,
    housing_to_dict,
    make_sample,
    monthly_payment,
    sensitivity,
)


def test_standard_fixed_payment():
    assert monthly_payment(Decimal("100000"), Decimal("6"), 360) == Decimal("599.55")
    assert monthly_payment(Decimal("12000"), Decimal("0"), 12) == Decimal("1000.00")
    assert monthly_payment(Decimal("0"), Decimal("6"), 360) == Decimal("0.00")


def test_sample_seven_year_comparison():
    result = compare(make_sample())
    assert result.loan_amount == Decimal("320000.00")
    assert result.monthly_payment == Decimal("2022.62")
    assert result.upfront_cash == Decimal("88000.00")
    assert result.month_one.owner_total == Decimal("2872.62")
    assert result.month_one.renter_total == Decimal("2215.00")
    assert result.month_one.maintenance == Decimal("333.33")
    assert result.wealth_gap == Decimal("-4518.29")
    assert result.break_even_year is None
    assert result.owner_wealth == Decimal("173100.83")
    assert result.renter_wealth == Decimal("177619.12")
    assert result.years[0].home_value == Decimal("412000.00")
    assert result.pmi_months == 0
    again = housing_from_dict(housing_to_dict(result.plan))
    assert again.home_price == Decimal("400000.00")
    assert again.horizon_years == 7


def test_cash_purchase_with_high_rent_leaves_the_owner_ahead_by_the_rent():
    cash = HousingInput(
        home_price=Decimal("100000"),
        down_payment=Decimal("100000"),
        annual_rate=Decimal("0"),
        term_years=30,
        monthly_rent=Decimal("5000"),
        horizon_years=1,
        property_tax_annual=Decimal("0"),
        home_insurance_annual=Decimal("0"),
        maintenance_pct=Decimal("0"),
        hoa_monthly=Decimal("0"),
        closing_cost_pct=Decimal("0"),
        selling_cost_pct=Decimal("0"),
        appreciation_pct=Decimal("0"),
        rent_growth_pct=Decimal("0"),
        renter_insurance_annual=Decimal("0"),
        investment_return_pct=Decimal("0"),
        pmi_monthly=Decimal("0"),
        state="TX",
    )
    result = compare(cash)
    assert result.owner_wealth == Decimal("160000.00")
    assert result.renter_wealth == Decimal("100000.00")
    assert result.wealth_gap == Decimal("60000.00")
    assert result.break_even_year == 1


def test_a_token_rent_and_selling_costs_leave_owning_behind():
    sample = make_sample()
    result = compare(replace(sample, monthly_rent=Decimal("1"), horizon_years=1, appreciation_pct=Decimal("0")))
    assert result.wealth_gap < 0
    assert result.break_even_year is None


def test_appreciation_moves_the_gap_toward_owning_and_a_longer_stay_can_cross():
    sample = make_sample()
    gaps = [compare(replace(sample, appreciation_pct=rate)).wealth_gap for rate in (Decimal("0"), Decimal("3"), Decimal("5"))]
    assert gaps[0] < gaps[1] < gaps[2]
    tables = sensitivity(sample)
    by_year = {row["years"]: row for row in tables["horizons"]}
    assert by_year[7]["gap"] == Decimal("-4518.29")
    assert by_year[7]["break_even"] is None
    assert by_year[10]["gap"] == Decimal("16859.19")
    assert by_year[10]["break_even"] == 8


def test_pmi_is_skipped_at_20_percent_down_and_charged_below_it():
    sample = make_sample()
    covered = compare(replace(sample, pmi_monthly=Decimal("150")))
    assert covered.pmi_months == 0
    insured = compare(replace(sample, down_payment=Decimal("40000"), pmi_monthly=Decimal("150"), horizon_years=20))
    assert insured.loan_amount == Decimal("360000.00")
    assert insured.monthly_payment == Decimal("2275.44")
    assert insured.pmi_months == 95
    assert insured.month_one.pmi == Decimal("150.00")


def test_validation_uses_plain_ranges_and_requires_a_state():
    missing = build_comparison({"state": "", "home_price": 400000, "down_payment": 80000, "annual_rate": 6.5,
                                "term_years": 30, "monthly_rent": 2200, "horizon_years": 7})
    assert missing.ok is False
    assert any("state" in error.lower() for error in missing.errors)
    cheap = build_comparison({"state": "NY", "home_price": 100, "down_payment": 0, "annual_rate": 6,
                              "term_years": 30, "monthly_rent": 1000, "horizon_years": 5,
                              "property_tax_annual": 0, "home_insurance_annual": 0, "maintenance_pct": 1,
                              "hoa_monthly": 0, "closing_cost_pct": 2, "selling_cost_pct": 6,
                              "appreciation_pct": 3, "rent_growth_pct": 3, "renter_insurance_annual": 0,
                              "investment_return_pct": 5, "pmi_monthly": 0})
    assert cheap.ok is False
    assert any("$10,000" in error for error in cheap.errors)
