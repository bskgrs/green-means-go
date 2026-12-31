import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from threading import Event

from timing import Archive,BASE
from grid import prepare,race,compare
from season import EVENTS,feed,source_dir,status,restore
from pitcrew import population,EVENT
from live import unsupported,AdaptiveSession
from classification import final_result
from test_pit_grid import fixture,controlled

class SeasonTests(unittest.TestCase):
    def test_all_rounds_are_bound_races(self):
        self.assertEqual(list(EVENTS),[f"2025-{i:02}-R" for i in range(1,25)])
        self.assertEqual(len({e["key"] for e in EVENTS.values()}),24)
        self.assertTrue(all(len(feed(sid,"drivers"))>=19 for sid in EVENTS))
        self.assertTrue(all(feed(sid,"session_result") for sid in EVENTS))

    def test_driver_substitution(self):
        self.assertEqual(Archive("2025-01-R").roster["7"][0],"DOO")
        self.assertIn("43",Archive("2025-07-R").roster)

    def test_spain_missing_time_abstains(self):
        a=Archive("2025-09-R")
        self.assertFalse(a.utc_origin)
        self.assertEqual(status(a.session,BASE),"Partial data")
        with tempfile.TemporaryDirectory() as tmp:
            s=AdaptiveSession(a,"4",tmp)
            try:
                s.clock.advance(float("inf"),s.consume,lambda g:bool(s.records))
                self.assertFalse(s.record["rows"])
            finally:s.journal.con.close()

    def test_regulatory_boundaries(self):
        self.assertIn("three-set",unsupported(dict(session="2025-08-R",trace_complete=True,stints=[{"stint":1},{"stint":2}])))
        self.assertIn("25-lap",unsupported(dict(session="2025-23-R",age=25)))
        with tempfile.TemporaryDirectory() as tmp:
            s=AdaptiveSession(Archive("2025-23-R"),"4",tmp)
            try:self.assertEqual(s.params["maxage"],25)
            finally:s.journal.con.close()

    def test_spain_start_anchored_feed(self):
        a=Archive("2025-09-R")
        from timing import ReplayClock
        clock=ReplayClock(a)
        first=min(t for t,group in a.stream() if any(k=="weather_data" for k,_ in group))
        seen=[]
        self.assertGreater(first,a.start_clock)
        def collect(t,group):
            seen.extend(v for k,v in group if k=="weather_data")
        clock.advance(first-.001,collect)
        self.assertFalse(seen)
        clock.advance(first,collect)
        self.assertEqual(seen[0]["Time"],first)
        self.assertIsInstance(seen[0]["Rainfall"],bool)

    def test_auto_budget_early_stop_requires_paired_precision(self):
        x=compare(fixture(),worlds=384,challenger="Wait one",converge=True)
        self.assertEqual((x["attempted"],x["worlds"],x["paired"]),(96,384,96))
        self.assertEqual(x["call"],"INDETERMINATE")

    def test_service_as_of_cutoff(self):
        for sid in EVENTS:
            prior=population(EVENT[sid],"McLaren")
            for other in EVENTS:
                if EVENTS[other]["start"]>=EVENTS[sid]["start"]:
                    self.assertNotIn(EVENT[other],prior)
        for team in ("Racing Bulls","Kick Sauber"):
            self.assertFalse(population("mel",team))

    def test_irregular_flags_are_not_time_thresholds(self):
        from pitcrew import archive_flags
        values=archive_flags().values()
        self.assertEqual(tuple(map(sum,zip(*values))),(54,697))

    def test_postrace_flags(self):
        self.assertTrue(final_result("2025-01-R","6").startswith("DNS"))
        self.assertTrue(final_result("2025-02-R","44").startswith("DSQ"))
        self.assertEqual(final_result("2025-23-R","999"),"Unavailable")

    def test_partial_lap_conditions_on_survival_only(self):
        s=fixture(end=9,offset=89.)
        p,z=controlled(s)
        p["1"]["m"]["sd"]=2.
        p["1"]["levels"].fill(88.)
        for i in range(8):
            a,cars,_,err=race(s,p,z,i,"Independent pace","Adaptive",{})
            self.assertIsNone(err)
            self.assertGreater(cars["1"].crossings[6],s["cutoff"])
        self.assertNotIn("future",p["1"]["origin"])

    def test_impossible_partial_lap_never_displays_negative_time(self):
        s=fixture(end=9,offset=1000.)
        x=compare(s)
        self.assertIsNone(x["example"])
        self.assertEqual(x["unsupported"],32)
        self.assertEqual(x["paired"],0)

    def test_precise_equal_costs_are_indeterminate(self):
        x=compare(fixture(),challenger="Wait one")
        self.assertEqual(x["call"],"INDETERMINATE")
        self.assertEqual(x["paired"]+x["unsupported"],x["worlds"])

    def test_pit_draws_invariant_to_journal_key_order(self):
        from pitcrew import pit_worlds
        from strategy import DEFAULT
        from test_pit_grid import crew
        import json
        x=crew()
        x["groups"]={"z":[2.,3.],"a":[4.,6.,14.]}
        y=json.loads(json.dumps(x,sort_keys=True))
        for live,reopened in zip(pit_worlds(x,DEFAULT,32)[:2],pit_worlds(y,DEFAULT,32)[:2]):
            self.assertEqual(live.tolist(),reopened.tolist())

    def test_missing_cache_and_restore_cancellation(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            child=MagicMock()
            child.poll.return_value=None
            with patch("season.CACHE",root/"private"),patch("season.subprocess.Popen",return_value=child):
                self.assertEqual(status("2025-12-R",root),"Download required")
                cancel=Event();cancel.set()
                with self.assertRaises(InterruptedError):restore("2025-12-R",root,cancel,lambda _:None)
                child.terminate.assert_called_once()
                self.assertFalse(source_dir("2025-12-R",root).exists())

    def test_snapshot_recovery_and_repeat_is_offline(self):
        sid="2025-01-R"
        from season import sha
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            event=EVENTS[sid]
            folder=root/"outputs/runs"/event["rel"]
            folder.mkdir(parents=True)
            shutil.copyfile(source_dir(sid,BASE)/"source_snapshot.json",folder/"source_snapshot.json")
            package=Path("src/green_means_go")
            (root/package).mkdir(parents=True)
            for name in ("__init__.py","__main__.py","completed_laps.py"):
                shutil.copyfile(BASE/package/name,root/package/name)
            progress=[]
            with patch("season.CACHE",root/"private"):
                restore(sid,root,Event(),progress.append)
                self.assertTrue(progress[0].startswith("Rebuilding"))
                for name,expected in event["source"].items():
                    self.assertEqual(sha(source_dir(sid,root)/name),expected)
                with patch("season.subprocess.Popen") as launch:
                    restore(sid,root,Event(),progress.append)
                    launch.assert_not_called()
