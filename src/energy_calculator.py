"""SiteSignal Energy Economics Engine."""

def estimate_energy_cost(
    capacity_mw,
    utilization,
    rate_cents_kwh,
    years=1
):
    annual_kwh = (
        capacity_mw * 1000 *
        8760 * utilization
    )

    annual_cost = (
        annual_kwh * rate_cents_kwh / 100
    )

    return {
        "capacity_mw": capacity_mw,
        "utilization_pct": utilization * 100,
        "annual_consumption_gwh": annual_kwh / 1e6,
        "annual_cost_usd": annual_cost,
        "planning_years": years,
        "total_cost_usd": annual_cost * years
    }


def estimate_advanced_energy_cost(
    it_capacity_mw,
    utilization,
    rate_cents_kwh,
    pue=1.3,
    years=10,
    annual_rate_growth=0.03
):
    if it_capacity_mw <= 0:
        raise ValueError("Capacity must be positive")

    if not 0 <= utilization <= 1:
        raise ValueError("Utilization must be between 0 and 1")

    if pue < 1:
        raise ValueError("PUE must be at least 1")

    if rate_cents_kwh < 0:
        raise ValueError("Electricity rate cannot be negative")

    if not isinstance(years, int) or years < 1:
        raise ValueError("Years must be a positive integer")

    if annual_rate_growth <= -1:
        raise ValueError("Invalid annual rate growth")

    facility_capacity_mw = it_capacity_mw * pue

    annual_it_kwh = (
        it_capacity_mw * 1000 * 8760 * utilization
    )

    annual_facility_kwh = annual_it_kwh * pue

    annual_cost = (
        annual_facility_kwh * rate_cents_kwh / 100
    )

    annual_overhead_cost = (
        (annual_facility_kwh - annual_it_kwh)
        * rate_cents_kwh / 100
    )

    yearly_costs = [
        annual_cost * (1 + annual_rate_growth) ** year
        for year in range(years)
    ]

    return {
        "it_capacity_mw": it_capacity_mw,
        "facility_capacity_mw": facility_capacity_mw,
        "pue": pue,
        "annual_consumption_gwh": annual_facility_kwh / 1e6,
        "annual_cost_usd": annual_cost,
        "annual_overhead_cost_usd": annual_overhead_cost,
        "lifetime_cost_usd": sum(yearly_costs),
        "yearly_costs": yearly_costs
    }

