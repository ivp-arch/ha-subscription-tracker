from datetime import date

from custom_components.subscription_tracker.calc import (
    add_months, build_summary, monthly_cost, next_renewal, subscription_status,
)

T = date(2026, 11, 9)


def sub(name="A", cost=10.0, cur="EUR", cycle="monthly", anchor=date(2026, 11, 20),
        paused=False, cat="video", thr=7, end_date=None):
    return dict(name=name, service=name.lower(), category=cat, cost=cost, currency=cur,
                cycle=cycle, anchor=anchor, paused=paused, threshold=thr, end_date=end_date)


def test_add_months_clamps():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)


def test_next_renewal_future_and_today_unchanged():
    assert next_renewal(date(2026, 12, 1), "monthly", T) == date(2026, 12, 1)
    assert next_renewal(T, "monthly", T) == T


def test_next_renewal_monthly_advances_from_anchor():
    assert next_renewal(date(2026, 1, 31), "monthly", date(2026, 3, 1)) == date(2026, 3, 31)
    assert next_renewal(date(2026, 1, 31), "monthly", date(2026, 2, 1)) == date(2026, 2, 28)
    assert next_renewal(date(2026, 10, 9), "monthly", T) == T
    assert next_renewal(date(2026, 10, 8), "monthly", T) == date(2026, 12, 8)


def test_next_renewal_quarterly_yearly():
    assert next_renewal(date(2026, 1, 15), "quarterly", T) == date(2027, 1, 15)
    assert next_renewal(date(2020, 3, 1), "yearly", T) == date(2027, 3, 1)
    assert next_renewal(date(2025, 11, 9), "yearly", T) == T
    assert next_renewal(None, "monthly", T) is None


def test_next_renewal_semiannual():
    assert next_renewal(date(2026, 1, 15), "semiannual", T) == date(2027, 1, 15)
    # T is 2026-11-09: 2026-05-09 + 6 months lands exactly on T, one day earlier it rolls over
    assert next_renewal(date(2026, 5, 9), "semiannual", T) == T
    assert next_renewal(date(2026, 5, 8), "semiannual", T) == date(2027, 5, 8)
    # day that does not exist in the target month: clamp, but restart from the anchor
    assert next_renewal(date(2026, 8, 31), "semiannual", date(2027, 2, 1)) == date(2027, 2, 28)
    assert next_renewal(date(2025, 8, 31), "semiannual", date(2027, 3, 1)) == date(2027, 8, 31)
    assert next_renewal(date(2025, 8, 31), "semiannual", date(2027, 2, 1)) == date(2027, 2, 28)


def test_status():
    assert subscription_status(True, 3, 7) == "paused"
    assert subscription_status(False, None, 7) == "active"
    assert subscription_status(False, 7, 7) == "expiring_soon"
    assert subscription_status(False, 8, 7) == "active"
    assert subscription_status(False, -1, 7) == "expired"


def test_summary_totals_budget_timeline():
    subs = [
        sub("Netflix", 19.99, anchor=date(2026, 11, 9)),            # today
        sub("Disney", 120.0, cycle="yearly", anchor=date(2027, 2, 1), cat="video"),
        sub("Spotify", 17.99, anchor=date(2026, 10, 25), cat="audio"),  # advances to 25/11
        sub("Paused", 50.0, paused=True),
    ]
    r = build_summary(subs, T, 100.0, 30)
    a = r["attributes"]
    assert r["monthly"] == round(19.99 + 10.0 + 17.99, 2)
    assert a["active_count"] == 3 and a["paused_count"] == 1
    assert a["by_category"] == {"video": 29.99, "audio": 17.99}
    assert [u["name"] for u in a["upcoming"]] == ["Netflix", "Spotify"]
    assert a["upcoming"][1]["renewal"] == "2026-11-25"
    assert a["upcoming_total"] == round(19.99 + 17.99, 2)
    assert a["expiring_count"] == 1 and a["expiring"][0]["name"] == "Netflix"
    assert a["budget"] == 100.0 and a["budget_used_pct"] == 48.0
    assert a["budget_remaining"] == 52.02 and not a["budget_exceeded"]


def test_items_carry_display_name():
    s = sub("Netflix (Premium)", 19.99, anchor=date(2026, 11, 9))
    s["display_name"] = "Netflix"
    a = build_summary([s], T, None, 30)["attributes"]
    assert a["upcoming"][0]["name"] == "Netflix (Premium)"
    assert a["upcoming"][0]["display_name"] == "Netflix"
    assert a["expiring"][0]["display_name"] == "Netflix"


def test_summary_budget_exceeded_and_none():
    subs = [sub(cost=60.0), sub("B", 50.0)]
    a = build_summary(subs, T, 100.0, 30)["attributes"]
    assert a["budget_exceeded"] and a["budget_remaining"] == -10.0 and a["budget_used_pct"] == 110.0
    for b in (None, 0, 0.0):
        a = build_summary(subs, T, b, 30)["attributes"]
        assert a["budget"] is None and a["budget_used_pct"] is None and not a["budget_exceeded"]


def test_summary_mixed_currency_counts_prevalent_only():
    subs = [sub("A", 10.0), sub("B", 5.0), sub("C", 100.0, cur="USD")]
    r = build_summary(subs, T, None, 30)
    assert r["attributes"]["currency"] == "EUR"
    assert r["monthly"] == 15.0
    assert r["attributes"]["mixed_currency"] and r["attributes"]["other_currency_count"] == 1


def test_summary_empty():
    r = build_summary([], T, None, 30)
    assert r["monthly"] == 0.0 and r["attributes"]["currency"] == "EUR"
    assert r["attributes"]["upcoming"] == []


def test_monthly_cost():
    assert monthly_cost(120, "yearly") == 10.0 and monthly_cost(30, "quarterly") == 10.0
    assert monthly_cost(60, "semiannual") == 10.0 and monthly_cost(59.94, "semiannual") == 9.99


def test_status_cancelled_until_end_date_then_ended():
    assert subscription_status(False, 3, 7, end_date=date(2026, 11, 20), today=T) == "cancelled"
    assert subscription_status(False, 3, 7, end_date=T, today=T) == "cancelled"
    assert subscription_status(False, 3, 7, end_date=date(2026, 11, 8), today=T) == "ended"
    # the end date wins over the pause flag
    assert subscription_status(True, 3, 7, end_date=date(2026, 11, 20), today=T) == "cancelled"


def test_cancelled_subscriptions_leave_totals_and_timeline_at_once():
    subs = [
        sub("Netflix", 14.99, anchor=date(2026, 11, 22)),
        sub("AppleTV", 9.99, anchor=date(2026, 11, 10), end_date=date(2026, 11, 30)),
        sub("Old", 5.0, anchor=date(2026, 11, 12), end_date=date(2026, 11, 1)),
        sub("Paused", 50.0, paused=True),
    ]
    r = build_summary(subs, T, 100.0, 30)
    a = r["attributes"]
    assert r["monthly"] == 14.99
    assert a["active_count"] == 1 and a["paused_count"] == 1
    assert [u["name"] for u in a["upcoming"]] == ["Netflix"]
    assert a["expiring"] == []


def test_upcoming_uses_the_scheduled_price_from_its_date():
    netflix = sub("Netflix", 14.99, anchor=date(2026, 11, 22))
    netflix.update(scheduled_cost=7.99, scheduled_from=date(2026, 11, 22))
    spotify = sub("Spotify", 10.0, anchor=date(2026, 11, 12))  # renews before the increase
    spotify.update(scheduled_cost=12.0, scheduled_from=date(2026, 11, 15))
    r = build_summary([netflix, spotify], T, None, 30)
    a = r["attributes"]
    assert r["monthly"] == round(14.99 + 10.0, 2)  # totals keep the current price
    assert {u["name"]: u["cost"] for u in a["upcoming"]} == {"Netflix": 7.99, "Spotify": 10.0}
    assert a["upcoming_total"] == round(7.99 + 10.0, 2)
    assert a["expiring"][0]["cost"] == 10.0 and a["expiring_soon_total"] == 10.0


def test_compact_price_history_keeps_only_real_changes():
    from custom_components.subscription_tracker.calc import compact_price_history

    assert compact_price_history([]) == []
    one = [{"date": "2026-10-28", "price": 2}]
    assert compact_price_history(one) == one
    # Unsorted input, int/str/float prices, the earliest entry of a run is kept.
    raw = [
        {"date": "2026-12-16", "price": "2.00"},
        {"date": "2026-10-28", "price": 2},
        {"date": "2026-11-12", "price": 2.0004},
    ]
    assert compact_price_history(raw) == [{"date": "2026-10-28", "price": 2}]
    # A -> B -> A is two changes; equal neighbours collapse.
    aba = [
        {"date": "2026-01-01", "price": 7.99},
        {"date": "2026-02-01", "price": 2.0},
        {"date": "2026-03-01", "price": 2.0},
        {"date": "2026-04-01", "price": 7.99},
    ]
    assert [h["date"] for h in compact_price_history(aba)] == [
        "2026-01-01", "2026-02-01", "2026-04-01"
    ]
    # An entry without a usable price is dropped, not a crash.
    assert compact_price_history([{"date": "2026-01-01"}, {"date": "2026-02-01", "price": 1}]) == [
        {"date": "2026-02-01", "price": 1}
    ]


def test_whole_months_between_follows_the_renewal_month_arithmetic():
    from custom_components.subscription_tracker.calc import whole_months_between

    assert whole_months_between(date(2026, 10, 28), date(2026, 10, 28)) == 0
    assert whole_months_between(date(2026, 10, 28), date(2026, 11, 27)) == 0
    assert whole_months_between(date(2026, 10, 28), date(2026, 11, 28)) == 1
    assert whole_months_between(date(2026, 10, 28), date(2026, 12, 16)) == 1
    # Same clamping as add_months: Jan 31 + 1 month is Feb 28.
    assert whole_months_between(date(2027, 1, 31), date(2027, 2, 27)) == 0
    assert whole_months_between(date(2027, 1, 31), date(2027, 2, 28)) == 1
    assert whole_months_between(date(2021, 3, 1), date(2026, 12, 16)) == 69
    # A start in the future is not negative seniority.
    assert whole_months_between(date(2027, 1, 1), date(2026, 12, 16)) == 0
