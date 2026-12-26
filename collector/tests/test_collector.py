"""Offline tests for the careers board collector. Run: python -m unittest discover collector/tests"""
import json, os, shutil, sys, tempfile, unittest
from pathlib import Path

os.environ["COLLECTOR_TODAY"] = "2026-12-26"
os.environ.pop("JOOBLE_KEY", None)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import collector as C  # noqa: E402

FX = str(HERE / "fixtures")
CFG = json.loads((HERE.parent / "sources.json").read_text(encoding="utf-8"))


class Helpers(unittest.TestCase):
    def test_dates(self):
        d = C.dt.date
        self.assertEqual(C.parse_date("2027-01-14"), d(2027, 1, 14))
        self.assertEqual(C.parse_date("14 January 2027"), d(2027, 1, 14))
        self.assertEqual(C.parse_date("Monday, January 4 2027"), d(2027, 1, 4))
        self.assertEqual(C.parse_date("Jan 4, 2027"), d(2027, 1, 4))
        self.assertIsNone(C.parse_date("31 February 2027"))
        self.assertIsNone(C.parse_date("soon"))

    def test_years(self):
        self.assertEqual(C.years_required("At least 8 years experience"), 8)
        self.assertEqual(C.years_required("1-2 years experience on site"), 1)
        self.assertEqual(C.years_required("12 months"), 1)
        self.assertIsNone(C.years_required("Fresh graduates welcome"))


class Jobs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_jobs(self, fixtures=FX):
        return C.run_jobs(self.tmp / "jobs.json", CFG, fixtures)

    def test_filters_and_manual(self):
        d = self.run_jobs()
        titles = {j["title"] for j in d["jobs"]}
        self.assertIn("Graduate Trainee Mechanical Engineer", titles)  # Jooble, kept
        self.assertIn("Junior Site Engineer", titles)                   # Kenya, 1–2 years
        self.assertIn("WASH Intern", titles)                            # listing page, future deadline
        self.assertNotIn("Senior Civil Engineer", titles)               # senior title
        self.assertNotIn("Electrical Technician", titles)               # 4 years asked
        self.assertNotIn("Accountant", titles)                          # not engineering
        self.assertNotIn("Electrical Intern", titles)                   # past deadline
        self.assertNotIn("Lead Engineer", titles)                       # senior title
        manual = json.loads((HERE.parent / "manual.json").read_text(encoding="utf-8"))
        open_manual = [m for m in manual if not m.get("deadline") or m["deadline"] >= "2026-12-26"]
        self.assertTrue(all(m["title"] in titles for m in open_manual), "every open hand-checked job must be kept")
        wash = next(j for j in d["jobs"] if j["title"] == "WASH Intern")
        self.assertEqual(wash["level"], "Internship")
        self.assertEqual(wash["location"], "Fort Portal")
        self.assertIn("Water", wash["disciplines"])
        for j in d["jobs"]:
            self.assertTrue(j["url"].startswith("https://"))
            self.assertIn(j["country"], C.COUNTRIES)
            self.assertNotIn("_body", j)
        self.assertEqual(len({j["id"] for j in d["jobs"]}), len(d["jobs"]), "ids are unique")

    def test_broken_source_keeps_last_adverts(self):
        first = self.run_jobs()
        scraped = [j for j in first["jobs"] if j["collected_by"] != "manual"]
        self.assertTrue(scraped)
        empty = self.tmp / "nofixtures"; empty.mkdir()
        second = self.run_jobs(fixtures=str(empty))     # every source now returns nothing
        self.assertEqual({j["id"] for j in scraped} - {j["id"] for j in second["jobs"]}, set())

    def test_first_seen_is_kept(self):
        self.run_jobs()
        p = self.tmp / "jobs.json"; d = json.loads(p.read_text())
        d["jobs"][0]["first_seen"] = "2026-12-20"; p.write_text(json.dumps(d))
        again = self.run_jobs()
        self.assertEqual(next(j for j in again["jobs"] if j["id"] == d["jobs"][0]["id"])["first_seen"], "2026-12-20")


class Funding(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_manual_and_feed(self):
        d = C.run_funding(self.tmp / "funding.json", CFG, FX)
        items = {f["title"]: f for f in d["items"]}
        manual = json.loads((HERE.parent / "funding-manual.json").read_text(encoding="utf-8"))
        for m in manual:  # every entry is open, opening soon, or recurring
            self.assertIn(m["title"], items)
            self.assertIn(C.funding_status(m), ("open", "soon", "watch"))
        auto = [f for f in d["items"] if f.get("auto")]
        self.assertEqual({f["title"] for f in auto},
                         {"Pan-African Clean Energy Innovation Challenge 2027 for Young Innovators (US$10,000 prize)", "Global Seed Grant for Agri-food Start-ups 2027"})
        ce = next(f for f in auto if f["title"].startswith("Pan-African"))
        self.assertEqual(ce["deadline"], "2027-03-15")
        self.assertEqual(ce["type"], "Prize or competition")
        self.assertIn("Climate and energy", ce["focus"])
        self.assertNotIn("The post appeared", ce["summary"])
        ag = next(f for f in auto if f["title"].startswith("Global Seed Grant"))
        self.assertEqual(ag["deadline"], "2027-02-10")
        self.assertIn("Registered startups", ag["who"])

    def test_closed_without_cycle_is_dropped(self):
        self.assertEqual(C.funding_status({"deadline": "2026-01-01"}), "closed")
        self.assertEqual(C.funding_status({"deadline": "2026-01-01", "cycle": "Every July"}), "watch")
        self.assertEqual(C.funding_status({"opens": "2027-01-01", "deadline": "2027-02-15"}), "soon")
        self.assertEqual(C.funding_status({"deadline": "2026-12-26"}), "open")

    def test_feed_outage_keeps_open_auto_items(self):
        C.run_funding(self.tmp / "funding.json", CFG, FX)
        empty = self.tmp / "nofixtures"; empty.mkdir()
        d = C.run_funding(self.tmp / "funding.json", CFG, str(empty))
        self.assertEqual(sum(1 for f in d["items"] if f.get("auto")), 2)


class Scholarships(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_manual_and_feed(self):
        d = C.run_scholarships(self.tmp / "scholarships.json", CFG, FX)
        manual = json.loads((HERE.parent / "scholarships-manual.json").read_text(encoding="utf-8"))
        titles = {s["title"] for s in d["items"]}
        for m in manual:
            self.assertIn(m["title"], titles)
            self.assertIn(C.funding_status(m), ("open", "soon", "watch"))
            self.assertTrue(set(m["level"]) <= {"Master's", "PhD (bachelor's accepted)"}, m["id"])
        auto = {s["title"]: s for s in d["items"] if s.get("auto")}
        self.assertEqual(set(auto), {
            "Example University Masters Scholarship 2027 for African Students",
            "Erasmus Mundus Joint Master Scholarship in Renewable Energy 2027 (Fully Funded)",
            "Direct PhD Fellowship 2027 in Singapore for International Students"})
        em = auto["Erasmus Mundus Joint Master Scholarship in Renewable Energy 2027 (Fully Funded)"]
        self.assertEqual((em["level"], em["coverage"], em["region"], em["deadline"]), (["Master's"], "Full", "Europe", "2027-02-01"))
        ph = auto["Direct PhD Fellowship 2027 in Singapore for International Students"]
        self.assertEqual((ph["level"], ph["region"], ph["field"]), (["PhD (bachelor's accepted)"], "Asia", "Engineering programmes"))

    def test_phd_needing_masters_is_left_out(self):
        d = C.run_scholarships(self.tmp / "scholarships.json", CFG, FX)
        self.assertFalse(any("needs" in s["url"] or "phd-needs-masters" in s["url"] for s in d["items"]))
        self.assertFalse(any("undergrad" in s["url"] or "summer-school" in s["url"] for s in d["items"]))

    def test_feed_outage_keeps_open_auto_items(self):
        C.run_scholarships(self.tmp / "scholarships.json", CFG, FX)
        empty = self.tmp / "nofixtures"; empty.mkdir()
        d = C.run_scholarships(self.tmp / "scholarships.json", CFG, str(empty))
        self.assertEqual(sum(1 for s in d["items"] if s.get("auto")), 3)


class Pages(unittest.TestCase):
    def test_data_files_are_valid(self):
        root = HERE.parent.parent
        jobs = json.loads((root / "jobs.json").read_text(encoding="utf-8"))
        funding = json.loads((root / "funding.json").read_text(encoding="utf-8"))
        scholarships = json.loads((root / "scholarships.json").read_text(encoding="utf-8"))
        self.assertIsInstance(scholarships["items"], list)
        for s in scholarships["items"]:
            for k in ("id", "title", "level", "url"):
                self.assertTrue(s.get(k), f"{s.get('id')} lacks {k}")
            self.assertTrue(s["url"].startswith("https://"))
        self.assertIsInstance(jobs["jobs"], list)
        self.assertIsInstance(funding["items"], list)
        for f in funding["items"]:
            for k in ("id", "title", "type", "url"):
                self.assertTrue(f.get(k), f"{f.get('id')} lacks {k}")
            self.assertTrue(f["url"].startswith("https://"))


if __name__ == "__main__":
    unittest.main()
