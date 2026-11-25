from datetime import date

import pytest

from app.importer.clean import Reason, Reject
from app.importer.rules import check_event_dates, check_patient_dates

AS_OF = date(2026, 11, 25)
BORN = date(1970, 5, 1)
DIED = date(2020, 3, 1)


class TestCheckPatientDates:
    def test_alive_patient_is_fine(self):
        check_patient_dates(BORN, None)

    def test_death_before_birth_is_rejected(self):
        with pytest.raises(Reject) as err:
            check_patient_dates(date(2000, 1, 1), date(1999, 12, 31))
        assert err.value.reason == Reason.DEATH_BEFORE_BIRTH

    def test_death_on_birth_day_is_allowed(self):
        check_patient_dates(date(2000, 1, 1), date(2000, 1, 1))


def reason_of(start, end=None, birth=BORN, death=None):
    with pytest.raises(Reject) as err:
        check_event_dates(start, end, birth, death, AS_OF)
    return err.value.reason


class TestCheckEventDates:
    def test_normal_event_is_fine(self):
        check_event_dates(date(2015, 1, 1), date(2016, 1, 1), BORN, None, AS_OF)

    def test_open_ended_event_is_fine(self):
        check_event_dates(date(2015, 1, 1), None, BORN, None, AS_OF)

    def test_end_before_start(self):
        assert reason_of(date(2015, 1, 2), date(2015, 1, 1)) == Reason.END_BEFORE_START

    def test_end_on_start_day_is_allowed(self):
        check_event_dates(date(2015, 1, 1), date(2015, 1, 1), BORN, None, AS_OF)

    def test_start_before_birth(self):
        assert reason_of(date(1970, 4, 30)) == Reason.BEFORE_BIRTH

    def test_start_on_birth_day_is_allowed(self):
        check_event_dates(BORN, None, BORN, None, AS_OF)

    def test_start_after_death(self):
        assert reason_of(date(2020, 3, 2), death=DIED) == Reason.AFTER_DEATH

    def test_start_on_death_day_is_allowed(self):
        check_event_dates(DIED, None, BORN, DIED, AS_OF)

    def test_death_date_is_ignored_for_living_patient(self):
        check_event_dates(date(2026, 1, 1), None, BORN, None, AS_OF)

    def test_future_start(self):
        assert reason_of(date(2027, 1, 1)) == Reason.FUTURE_DATE

    def test_start_on_the_cutoff_day_is_allowed(self):
        check_event_dates(AS_OF, None, BORN, None, AS_OF)

    def test_when_several_rules_break_the_first_in_order_wins(self):
        # future and after death and end before start at once: FUTURE_DATE comes first
        assert reason_of(date(2027, 1, 2), date(2027, 1, 1), death=DIED) == Reason.FUTURE_DATE
        # after death and end before start: AFTER_DEATH comes before END_BEFORE_START
        assert reason_of(date(2021, 1, 2), date(2021, 1, 1), death=DIED) == Reason.AFTER_DEATH
