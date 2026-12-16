from datetime import date, timedelta

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.subscription_tracker.const import DOMAIN

SUMMARY = "sensor.subscriptions_total"


def _today() -> date:
    """HA date (configured time zone), not the runner system date."""
    return dt_util.now().date()


def _sub(service, name, cost=10.0, days=10, **extra):
    return MockConfigEntry(
        domain=DOMAIN, title=name, unique_id=f"{service}_{name}",
        data={"service": service, "cost": cost, "currency": "EUR", "billing_cycle": "monthly",
              "renewal_date": (_today() + timedelta(days=days)).isoformat(),
              "payment_note": "Card 4417", **extra},
        options={"price_history": [{"date": _today().isoformat(), "price": cost}]},
    )


async def _setup(hass, *entries):
    for e in entries:
        e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entries[0].entry_id)
    await hass.async_block_till_done()


def _hub(hass):
    return next(e for e in hass.config_entries.async_entries(DOMAIN) if e.data.get("hub"))


async def test_hub_created_automatically(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    hubs = [e for e in hass.config_entries.async_entries(DOMAIN) if e.data.get("hub")]
    assert len(hubs) == 1
    assert hass.states.get(SUMMARY).state == "10.0"


async def test_summary_survives_reload_of_any_entry(hass):
    a, b = _sub("netflix", "Netflix"), _sub("spotify", "Spotify", cost=5.0)
    await _setup(hass, a, b)
    assert hass.states.get(SUMMARY).state == "15.0"
    for eid in (a.entry_id, b.entry_id, _hub(hass).entry_id):
        await hass.config_entries.async_reload(eid)
        await hass.async_block_till_done()
        st = hass.states.get(SUMMARY)
        assert st.state == "15.0", f"dopo reload di {eid}"


async def test_summary_updates_on_remove_and_add(hass):
    a, b = _sub("netflix", "Netflix"), _sub("spotify", "Spotify", cost=5.0)
    await _setup(hass, a, b)
    await hass.config_entries.async_remove(a.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SUMMARY).state == "5.0"
    c = _sub("dazn", "DAZN", cost=30.0)
    c.add_to_hass(hass)
    await hass.config_entries.async_setup(c.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SUMMARY).state == "35.0"


async def test_legacy_summary_is_adopted_by_hub(hass):
    """Registry of the previous installation: summary tied to a subscription."""
    a = _sub("netflix", "Netflix")
    a.add_to_hass(hass)
    reg = er.async_get(hass)
    reg.async_get_or_create("sensor", DOMAIN, f"{DOMAIN}_summary", config_entry=a,
                            suggested_object_id="subscriptions_total")
    assert await hass.config_entries.async_setup(a.entry_id)
    await hass.async_block_till_done()
    assert reg.async_get(SUMMARY).config_entry_id == _hub(hass).entry_id
    await hass.config_entries.async_reload(a.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SUMMARY).state == "10.0"


async def test_budget_option_flows_into_summary(hass):
    a = _sub("netflix", "Netflix", cost=40.0)
    await _setup(hass, a)
    hub = _hub(hass)
    r = await hass.config_entries.options.async_init(hub.entry_id)
    assert r["type"] == FlowResultType.FORM and r["step_id"] == "hub"
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"budget": 50})
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    at = hass.states.get(SUMMARY).attributes
    assert at["budget"] == 50.0 and at["budget_used_pct"] == 80.0 and at["budget_exceeded"] is False
    assert at["contract_version"] == 1


async def test_timeline_and_renewal_advance(hass):
    a = _sub("netflix", "Netflix", days=-3)  # entered date 3 days ago
    await _setup(hass, a)
    st = hass.states.get("sensor.netflix")
    assert int(st.state) >= 0 and st.attributes["status"] != "expired"
    assert st.attributes["renewal_advanced"] is True
    up = hass.states.get(SUMMARY).attributes["upcoming"]
    assert len(up) == 1 and up[0]["name"] == "Netflix"


async def test_custom_icon_attribute(hass):
    a = _sub("netflix", "Netflix", custom_icon="mdi:netflix")
    b = _sub("spotify", "Spotify")
    await _setup(hass, a, b)
    assert hass.states.get("sensor.netflix").attributes["custom_icon"] == "mdi:netflix"
    assert hass.states.get("sensor.spotify").attributes["custom_icon"] is None


async def test_payment_method_never_in_attributes(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    for eid in ("sensor.netflix", SUMMARY):
        dumped = str(hass.states.get(eid).attributes)
        assert "4417" not in dumped and "payment" not in dumped


async def test_config_flow_without_subscribed_since(hass):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        {"service": "netflix", "cost": 12.99, "currency": "EUR", "billing_cycle": "monthly",
         "renewal_date": _today().isoformat()},
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.netflix") is not None


def _base_options(**extra):
    return {"service": "netflix", "cost": 10.0, "currency": "EUR", "billing_cycle": "monthly",
            "renewal_date": _today().isoformat(), **extra}


async def _submit_options(hass, entry, data):
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], data)
    await hass.async_block_till_done()
    return r


async def test_options_flow_can_clear_subscribed_since(hass):
    """As the UI sends it: the date field keeps its value, the switch is turned off."""
    a = _sub("netflix", "Netflix", subscribed_since="2021-03-01")
    await _setup(hass, a)
    r = await _submit_options(hass, a, _base_options(
        has_subscribed_since=False, subscribed_since="2021-03-01"))
    assert r["type"] == FlowResultType.CREATE_ENTRY
    at = hass.states.get("sensor.netflix").attributes
    assert "subscribed_since" not in at and "subscribed_months" not in at
    assert "subscribed_since" not in a.data and "has_subscribed_since" not in a.data
    # The rest of the entry survives the edit.
    assert a.options["price_history"] == [{"date": _today().isoformat(), "price": 10.0}]


async def test_options_flow_keeps_subscribed_since_with_the_switch_on(hass):
    a = _sub("netflix", "Netflix", subscribed_since="2021-03-01")
    await _setup(hass, a)
    await _submit_options(hass, a, _base_options(
        has_subscribed_since=True, subscribed_since="2021-03-01"))
    assert a.data["subscribed_since"] == "2021-03-01"


async def test_new_subscribed_since_is_set_even_with_the_switch_off(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    await _submit_options(hass, a, _base_options(
        has_subscribed_since=False, subscribed_since="2026-10-28"))
    assert a.data["subscribed_since"] == "2026-10-28"
    assert hass.states.get("sensor.netflix").attributes["subscribed_since"] == "2026-10-28"


async def test_subscribed_since_switch_on_without_a_date_is_an_error(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    r = await _submit_options(hass, a, _base_options(has_subscribed_since=True))
    assert r["type"] == FlowResultType.FORM
    assert r["errors"] == {"subscribed_since": "subscribed_since_required"}
    assert "subscribed_since" not in a.data


async def test_add_price_history_service(hass):
    a = _sub("netflix", "Netflix", cost=12.99)
    await _setup(hass, a)
    await hass.services.async_call(DOMAIN, "add_price_history",
        {"entity_id": "sensor.netflix", "price": 9.99, "date": "2021-03-01"}, blocking=True)
    await hass.async_block_till_done()
    at = hass.states.get("sensor.netflix").attributes
    assert at["price_changes_count"] == 1 and at["price_history"][0]["price"] == 9.99


async def test_service_rejects_hub_entity(hass):
    from homeassistant.exceptions import ServiceValidationError
    await _setup(hass, _sub("netflix", "Netflix"))
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_price_history",
            {"entity_id": SUMMARY, "price": 1, "date": "2021-03-01"}, blocking=True)


async def test_timeline_uses_service_display_name(hass):
    a = _sub("netflix", "Netflix (Premium)", days=5)
    await _setup(hass, a)
    up = hass.states.get(SUMMARY).attributes["upcoming"][0]
    assert up["name"] == "Netflix (Premium)" and up["display_name"] == "Netflix"


async def test_semiannual_cycle_attributes_and_summary(hass):
    a = _sub("netflix", "Netflix", cost=60.0, billing_cycle="semiannual")
    await _setup(hass, a)
    at = hass.states.get("sensor.netflix").attributes
    assert at["billing_cycle"] == "semiannual"
    assert at["monthly_cost"] == 10.0 and at["yearly_cost"] == 120.0
    assert hass.states.get(SUMMARY).state == "10.0"


async def test_config_flow_accepts_semiannual(hass):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        {"service": "netflix", "cost": 60.0, "currency": "EUR", "billing_cycle": "semiannual",
         "renewal_date": _today().isoformat()},
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.netflix").attributes["monthly_cost"] == 10.0


async def test_cost_is_my_share_keeps_the_entered_cost_as_per_person_amount(hass):
    mine = _sub("spotify", "Spotify", cost=20.99, shared_count=6,
                billing_cycle="semiannual", cost_is_my_share=True)
    split = _sub("netflix", "Netflix", cost=20.0, shared_count=2)
    await _setup(hass, mine, split)
    a = hass.states.get("sensor.spotify").attributes
    assert a["cost_is_my_share"] is True and a["cost_per_person"] == 20.99
    assert a["monthly_cost"] == 3.5 and a["shared_count"] == 6
    b = hass.states.get("sensor.netflix").attributes
    assert b["cost_is_my_share"] is False and b["cost_per_person"] == 10.0
    assert hass.states.get(SUMMARY).state == "23.5"  # totals count the entered cost


async def test_options_flow_can_set_and_clear_cost_is_my_share(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    base = {"service": "netflix", "cost": 10.0, "currency": "EUR", "billing_cycle": "monthly",
            "renewal_date": _today().isoformat(), "shared_count": 2}
    for flag in (True, False):
        r = await hass.config_entries.options.async_init(a.entry_id)
        r = await hass.config_entries.options.async_configure(
            r["flow_id"], {**base, "cost_is_my_share": flag}
        )
        assert r["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        at = hass.states.get("sensor.netflix").attributes
        assert at["cost_is_my_share"] is flag
        assert at["cost_per_person"] == (10.0 if flag else 5.0)


async def test_cancelled_subscription_counts_down_to_its_end_date(hass):
    a = _sub("apple_tv_plus", "Apple TV+", cost=9.99, days=3,
             end_date=(_today() + timedelta(days=12)).isoformat())
    b = _sub("netflix", "Netflix", cost=14.99, days=10)
    await _setup(hass, a, b)
    st = hass.states.get("sensor.apple_tv")
    assert st.state == "12"
    assert st.attributes["status"] == "cancelled"
    assert st.attributes["end_date"] == (_today() + timedelta(days=12)).isoformat()
    assert st.attributes["next_renewal"] is None
    summary = hass.states.get(SUMMARY)
    assert summary.state == "14.99"
    assert [u["display_name"] for u in summary.attributes["upcoming"]] == ["Netflix"]
    assert summary.attributes["active_count"] == 1 and summary.attributes["paused_count"] == 0


async def test_subscription_past_its_end_date_is_ended(hass):
    a = _sub("apple_tv_plus", "Apple TV+", end_date=(_today() - timedelta(days=1)).isoformat(),
             paused=True)
    await _setup(hass, a)
    st = hass.states.get("sensor.apple_tv")
    assert st.state == "unknown"
    assert st.attributes["status"] == "ended"
    assert hass.states.get(SUMMARY).state == "0.0"
    assert hass.states.get(SUMMARY).attributes["paused_count"] == 0


async def test_active_subscription_has_no_end_date(hass):
    await _setup(hass, _sub("netflix", "Netflix"))
    assert hass.states.get("sensor.netflix").attributes["end_date"] is None


async def test_options_flow_can_set_and_clear_end_date(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    base = {"service": "netflix", "cost": 10.0, "currency": "EUR", "billing_cycle": "monthly",
            "renewal_date": _today().isoformat()}
    end = (_today() + timedelta(days=5)).isoformat()
    r = await hass.config_entries.options.async_init(a.entry_id)
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {**base, "cancelled": True, "end_date": end}
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    at = hass.states.get("sensor.netflix").attributes
    assert at["status"] == "cancelled" and at["end_date"] == end
    assert len(at["price_history"]) == 1  # the edit keeps the price history
    assert "cancelled" not in a.data  # the end date alone marks the cancellation

    # The date selector cannot be cleared from the UI: the form shows the switch on
    # and sends the old date back; turning the switch off undoes the cancellation.
    r = await hass.config_entries.options.async_init(a.entry_id)
    defaults = {str(k): k.default() for k in r["data_schema"].schema if callable(k.default)}
    assert defaults["cancelled"] is True
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {**base, "cancelled": False, "end_date": end}
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    at = hass.states.get("sensor.netflix").attributes
    assert at["status"] != "cancelled" and at["end_date"] is None
    assert "end_date" not in a.data


async def test_new_end_date_cancels_even_with_the_switch_off(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    base = {"service": "netflix", "cost": 10.0, "currency": "EUR", "billing_cycle": "monthly",
            "renewal_date": _today().isoformat()}
    first = (_today() + timedelta(days=5)).isoformat()
    second = (_today() + timedelta(days=9)).isoformat()
    for end in (first, second):  # a first date, then a changed one
        r = await hass.config_entries.options.async_init(a.entry_id)
        r = await hass.config_entries.options.async_configure(
            r["flow_id"], {**base, "cancelled": False, "end_date": end}
        )
        assert r["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        at = hass.states.get("sensor.netflix").attributes
        assert at["status"] == "cancelled" and at["end_date"] == end


async def test_options_flow_requires_end_date_when_cancelled(hass):
    a = _sub("netflix", "Netflix")
    await _setup(hass, a)
    base = {"service": "netflix", "cost": 10.0, "currency": "EUR", "billing_cycle": "monthly",
            "renewal_date": _today().isoformat()}
    r = await hass.config_entries.options.async_init(a.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {**base, "cancelled": True})
    assert r["type"] == FlowResultType.FORM
    assert r["errors"] == {"end_date": "end_date_required"}
    assert "end_date" not in a.data


async def test_repeated_prices_are_not_counted_as_changes(hass):
    """Paramount+ case: three entries at the same price are one price, no change."""
    a = _sub("paramount_plus", "Paramount+", cost=2.0)
    a.add_to_hass(hass)
    hass.config_entries.async_update_entry(a, options={"price_history": [
        {"date": "2026-10-28", "price": 2.0},
        {"date": "2026-11-12", "price": 2.0},
        {"date": "2026-12-16", "price": 2.0},
    ]})
    await _setup(hass, a)
    at = hass.states.get("sensor.paramount").attributes
    assert at["price_history"] == [{"date": "2026-10-28", "price": 2.0}]
    for key in ("price_change_total", "price_change_pct", "price_changes_count"):
        assert key not in at
    # Stored data is left as it is.
    assert len(a.options["price_history"]) == 3


async def test_price_changes_count_skips_repeated_entries(hass):
    a = _sub("paramount_plus", "Paramount+", cost=2.0)
    a.add_to_hass(hass)
    hass.config_entries.async_update_entry(a, options={"price_history": [
        {"date": "2026-10-28", "price": 7.99},
        {"date": "2026-11-12", "price": 2.0},
        {"date": "2026-12-16", "price": 2.0},
    ]})
    await _setup(hass, a)
    at = hass.states.get("sensor.paramount").attributes
    assert at["price_changes_count"] == 1
    assert at["price_change_total"] == -5.99
    assert [h["date"] for h in at["price_history"]] == ["2026-10-28", "2026-11-12"]


async def test_subscribed_months_attribute(hass, freezer):
    freezer.move_to("2026-12-16 12:00:00+01:00")
    a = _sub("paramount_plus", "Paramount+", cost=2.0, subscribed_since="2026-10-28")
    await _setup(hass, a)
    at = hass.states.get("sensor.paramount").attributes
    assert at["subscribed_months"] == 1
    assert at["subscribed_days"] == 49
