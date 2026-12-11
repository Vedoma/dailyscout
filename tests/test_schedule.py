# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""When a delivery is due (TASK-055, ADR-0025).

Derived from docs/spec/behavior/scheduled-delivery.feature, @AC-schedule-4 in
particular: a missed run delays the delivery without skipping it, and the
schedule follows the calendar rather than the late run.
"""

from datetime import date, datetime, timezone

import pytest

from src.dailyscout.schedule import (
    daily_title,
    is_due,
    is_scheduled,
    latest_boundary,
    next_boundary,
    period_title,
    schedule_of,
)

WEEKLY = {"delivery_schedule": "weekly", "delivery_weekday": "monday"}
MONTHLY = {"delivery_schedule": "monthly", "delivery_day": 1}


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


class TestSchedule:
    def test_no_schedule_is_daily(self) -> None:
        assert schedule_of({}) == "daily"
        assert not is_scheduled({})
        assert not is_scheduled({"delivery_schedule": "daily"})
        assert is_scheduled(WEEKLY) and is_scheduled(MONTHLY)


class TestWeekly:
    @pytest.mark.parametrize(
        ("now", "latest"),
        [
            ("2026-11-30T00:00:00", "2026-11-30T00:00:00"),  # Monday midnight
            ("2026-11-30T09:15:00", "2026-11-30T00:00:00"),
            ("2026-12-03T12:00:00", "2026-11-30T00:00:00"),  # Thursday
            ("2026-12-06T23:59:59", "2026-11-30T00:00:00"),  # Sunday
            ("2026-11-29T23:59:59", "2026-11-23T00:00:00"),
        ],
    )
    def test_latest_boundary_is_the_last_monday(self, now, latest) -> None:
        assert latest_boundary(WEEKLY, at(now)) == at(latest)

    def test_the_weekday_is_configurable(self) -> None:
        friday = {**WEEKLY, "delivery_weekday": "friday"}

        assert latest_boundary(friday, at("2026-12-03T12:00:00")) == at(
            "2026-11-27T00:00:00"
        )
        assert next_boundary(friday, at("2026-12-03T12:00:00")) == at(
            "2026-12-04T00:00:00"
        )

    def test_across_a_year_end(self) -> None:
        assert latest_boundary(WEEKLY, at("2027-01-02T08:00:00")) == at(
            "2026-12-28T00:00:00"
        )
        assert next_boundary(WEEKLY, at("2027-01-02T08:00:00")) == at(
            "2027-01-04T00:00:00"
        )

    def test_a_late_run_is_due_and_the_next_follows_the_calendar(self) -> None:
        """@AC-schedule-4."""
        last = at("2026-11-23T06:00:00")  # delivered on the previous Monday
        tuesday = at("2026-12-01T06:00:00")  # Monday's run was missed

        assert is_due(WEEKLY, last, tuesday)
        assert next_boundary(WEEKLY, tuesday) == at("2026-12-07T00:00:00")
        # Once the late delivery is recorded, nothing more is due until then.
        assert not is_due(WEEKLY, tuesday, at("2026-12-06T23:00:00"))
        assert is_due(WEEKLY, tuesday, at("2026-12-07T00:00:00"))

    def test_not_due_before_the_boundary(self) -> None:
        last = at("2026-11-30T06:00:00")

        assert not is_due(WEEKLY, last, at("2026-12-03T06:00:00"))


class TestMonthly:
    @pytest.mark.parametrize(
        ("config", "now", "latest", "following"),
        [
            (MONTHLY, "2026-12-01T00:00:00", "2026-12-01T00:00:00", "2027-01-01T00:00:00"),
            (MONTHLY, "2026-12-31T23:00:00", "2026-12-01T00:00:00", "2027-01-01T00:00:00"),
            ({**MONTHLY, "delivery_day": 15}, "2026-12-03T00:00:00", "2026-11-15T00:00:00", "2026-12-15T00:00:00"),
            ({**MONTHLY, "delivery_day": 15}, "2027-01-10T00:00:00", "2026-12-15T00:00:00", "2027-01-15T00:00:00"),
            ({**MONTHLY, "delivery_day": 28}, "2028-02-29T12:00:00", "2028-02-28T00:00:00", "2028-03-28T00:00:00"),
            ({**MONTHLY, "delivery_day": 28}, "2027-03-01T12:00:00", "2027-02-28T00:00:00", "2027-03-28T00:00:00"),
        ],
    )
    def test_boundaries(self, config, now, latest, following) -> None:
        assert latest_boundary(config, at(now)) == at(latest)
        assert next_boundary(config, at(now)) == at(following)

    def test_a_missed_first_of_the_month_is_delivered_late(self) -> None:
        """@AC-schedule-4."""
        last = at("2026-11-01T05:00:00")

        assert is_due(MONTHLY, last, at("2026-12-02T05:00:00"))
        assert not is_due(MONTHLY, last, at("2026-11-30T05:00:00"))


class TestDue:
    @pytest.mark.parametrize("config", [WEEKLY, MONTHLY, {}])
    def test_never_delivered_is_due(self, config) -> None:
        assert is_due(config, None, at("2026-12-03T12:00:00"))

    def test_a_delivery_at_the_boundary_closes_it(self) -> None:
        boundary = at("2026-11-30T00:00:00")

        assert not is_due(WEEKLY, boundary, at("2026-11-30T00:00:01"))

    def test_another_time_zone_is_read_in_utc(self) -> None:
        from datetime import timedelta

        warsaw = timezone(timedelta(hours=1))
        # 00:30 on Monday in Warsaw is still Sunday in UTC.
        now = datetime(2026, 11, 30, 0, 30, tzinfo=warsaw)

        assert latest_boundary(WEEKLY, now) == at("2026-11-23T00:00:00")


class TestDaily:
    def test_daily_boundaries_are_midnights(self) -> None:
        now = at("2026-12-03T12:00:00")

        assert latest_boundary({}, now) == at("2026-12-03T00:00:00")
        assert next_boundary({}, now) == at("2026-12-04T00:00:00")


class TestPeriodTitle:
    @pytest.mark.parametrize(
        ("config", "start", "end", "title"),
        [
            (WEEKLY, date(2026, 11, 24), date(2026, 11, 30), "Daily Scout weekly digest — 24–30 November 2026"),
            (WEEKLY, date(2026, 11, 24), date(2026, 12, 1), "Daily Scout weekly digest — 24 November – 1 December 2026"),
            (MONTHLY, date(2026, 12, 1), date(2027, 1, 1), "Daily Scout monthly digest — 1 December 2026 – 1 January 2027"),
            (WEEKLY, date(2026, 12, 3), date(2026, 12, 3), "Daily Scout weekly digest — 3 December 2026"),
        ],
    )
    def test_titles(self, config, start, end, title) -> None:
        assert period_title(config, start, end) == title


class TestDailyTitle:
    @pytest.mark.parametrize(
        ("day", "title"),
        [
            (date(2026, 12, 10), "Daily Scout digest — 10 December 2026"),
            (date(2026, 1, 1), "Daily Scout digest — 1 January 2026"),
        ],
    )
    def test_names_daily_scout_and_the_unpadded_day(self, day, title) -> None:
        assert daily_title(day) == title
