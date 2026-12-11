"""Scheduled price change: options, attributes, timeline and the change applied on its date."""
from datetime import UTC, date, datetime, timedelta

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.subscription_tracker.const import DOMAIN

SUMMARY = "sensor.subscriptions_total"


def _today() -> date:
    return dt_util.now().date()


def _sub(cost=14.99, renewal=None, plan="Standard", **extra):
    renewal = renewal or (_today() + timedelta(days=10)).isoformat()
    return MockConfigEntry(
        domain=DOMAIN, title=f"Netflix ({plan})", unique_id=f"netflix_Netflix ({plan})",
        data={"service": "netflix", "plan": plan, "cost": cost, "currency": "EUR",
              "billing_cycle": "monthly", "renewal_date": renewal, **extra},
        options={"price_history": [{"date": "2026-01-01", "price": cost}]},
    )


async def _setup(hass, *entries):
    for e in entries:
        e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entries[0].entry_id)
    await hass.async_block_till_done()


def _form(**extra):
    return {"service": "netflix", "plan": "Standard", "cost": 14.99, "currency": "EUR",
            "billing_cycle": "monthly", "renewal_date": (_today() + timedelta(days=10)).isoformat(),
            **extra}


async def _options(hass, entry, data):
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], data)
    await hass.async_block_till_done()
    return r


async def test_scheduled_change_is_exposed_and_priced_in_the_timeline(hass):
    when = (_today() + timedelta(days=10)).isoformat()
    a = _sub(scheduled_cost=7.99, scheduled_from=when, scheduled_plan="Standard con pubblicità")
    await _setup(hass, a)
    at = hass.states.get("sensor.netflix_standard").attributes
    assert at["cost"] == 14.99
    assert at["scheduled_cost"] == 7.99 and at["scheduled_from"] == when
    assert at["scheduled_plan"] == "Standard con pubblicità"
    summary = hass.states.get(SUMMARY)
    assert summary.state == "14.99"
    assert summary.attributes["upcoming"][0]["cost"] == 7.99


async def test_no_scheduled_change_attributes_are_null(hass):
    await _setup(hass, _sub())
    at = hass.states.get("sensor.netflix_standard").attributes
    assert at["scheduled_cost"] is None and at["scheduled_from"] is None
    assert at["scheduled_plan"] is None


async def test_due_change_is_applied_at_setup(hass):
    when = (_today() - timedelta(days=2)).isoformat()
    a = _sub(scheduled_cost=7.99, scheduled_from=when, scheduled_plan="Standard con pubblicità")
    await _setup(hass, a)
    assert a.data["cost"] == 7.99 and a.data["plan"] == "Standard con pubblicità"
    assert not any(k.startswith("scheduled") for k in a.data)
    assert a.title == "Netflix (Standard con pubblicità)"
    assert a.unique_id == "netflix_Netflix (Standard con pubblicità)"
    assert a.options["price_history"][-1] == {"date": when, "price": 7.99}
    assert hass.states.get(SUMMARY).state == "7.99"


async def test_change_without_a_new_plan_keeps_the_plan(hass):
    when = (_today() - timedelta(days=1)).isoformat()
    a = _sub(cost=10.0, scheduled_cost=12.0, scheduled_from=when)
    await _setup(hass, a)
    assert a.data["cost"] == 12.0 and a.data["plan"] == "Standard"
    assert a.title == "Netflix (Standard)"


async def test_change_is_applied_at_local_midnight(hass, freezer):
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to(datetime(2026, 12, 21, 22, 59, 30, tzinfo=UTC))  # 23:59:30 on 21 Dec
    a = _sub(renewal="2026-12-22", scheduled_cost=7.99, scheduled_from="2026-12-22")
    await _setup(hass, a)
    assert hass.states.get(SUMMARY).state == "14.99"

    when = datetime(2026, 12, 21, 23, 0, 5, tzinfo=UTC)  # 00:00:05 on 22 Dec
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()
    assert a.data["cost"] == 7.99 and "scheduled_cost" not in a.data
    assert a.options["price_history"][-1] == {"date": "2026-12-22", "price": 7.99}
    assert hass.states.get(SUMMARY).state == "7.99"


async def test_options_flow_schedules_and_undoes_a_change(hass):
    a = _sub()
    await _setup(hass, a)
    when = (_today() + timedelta(days=10)).isoformat()
    r = await _options(hass, a, _form(scheduled=True, scheduled_cost=7.99, scheduled_from=when,
                                      scheduled_plan="Standard con pubblicità"))
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert a.data["scheduled_cost"] == 7.99 and a.data["scheduled_from"] == when
    assert a.data["scheduled_plan"] == "Standard con pubblicità"
    assert "scheduled" not in a.data and a.data["cost"] == 14.99
    assert a.options["price_history"] == [{"date": "2026-01-01", "price": 14.99}]

    # The form sends the saved values back: the switch alone undoes the change.
    r = await hass.config_entries.options.async_init(a.entry_id)
    defaults = {str(k): k.default() for k in r["data_schema"].schema if callable(k.default)}
    assert defaults["scheduled"] is True
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], _form(scheduled=False, scheduled_cost=7.99, scheduled_from=when)
    )
    await hass.async_block_till_done()
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert not any(k.startswith("scheduled") for k in a.data)


async def test_new_cost_schedules_even_with_the_switch_off(hass):
    a = _sub()
    await _setup(hass, a)
    when = (_today() + timedelta(days=10)).isoformat()
    r = await _options(hass, a, _form(scheduled=False, scheduled_cost=16.99, scheduled_from=when))
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert a.data["scheduled_cost"] == 16.99 and a.data["scheduled_from"] == when


async def test_suggested_date_alone_does_not_schedule(hass):
    a = _sub()
    await _setup(hass, a)
    when = (_today() + timedelta(days=10)).isoformat()
    r = await _options(hass, a, _form(scheduled=False, scheduled_from=when))
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert not any(k.startswith("scheduled") for k in a.data)


async def test_options_flow_validates_a_scheduled_change(hass):
    a = _sub()
    await _setup(hass, a)
    future = (_today() + timedelta(days=10)).isoformat()
    cases = [
        (_form(scheduled=True, scheduled_from=future), {"scheduled_cost": "scheduled_cost_required"}),
        (_form(scheduled=True, scheduled_cost=7.99), {"scheduled_from": "scheduled_from_required"}),
        (_form(scheduled=True, scheduled_cost=7.99, scheduled_from=_today().isoformat()),
         {"scheduled_from": "scheduled_from_not_future"}),
    ]
    for data, errors in cases:
        r = await _options(hass, a, data)
        assert r["type"] == FlowResultType.FORM and r["errors"] == errors
    assert not any(k.startswith("scheduled") for k in a.data)
