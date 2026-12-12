"""River / land / marine alert scope, PRIVATE PREVIEW ONLY (Ed t667u decision A). New tests; no existing test is changed.

All offline: NWS bodies are fixtures shaped like api.weather.gov /alerts/active (the Burgaw Flood Advisory is the
real 1 Dec 2026 product: NCC141, VTEC KILM.FL.Y.0002, ends 2026-12-06T01:00:00-05:00)."""
from __future__ import annotations

import json
import re
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import river_alerts as ra  # noqa: E402
from tests._clock import freeze_modules  # noqa: E402

NOW = datetime(2026, 12, 2, 13, 0, tzinfo=timezone.utc)


def feat(event, ugc, vtec=None, sender="NWS Wilmington NC", ends="2026-12-06T01:00:00-05:00", area="Pender, NC",
         desc="* WHAT...Minor flooding.\n\n* WHERE...Northeast Cape Fear River near Burgaw.\n\n* WHEN...Until late Saturday night.",
         aid="urn:oid:2.49.0.1.840.0.fixture.1", sent="2026-12-01T20:47:00-05:00", msg="Alert"):
    p = {"@id": "https://api.weather.gov/alerts/" + aid, "id": aid, "event": event, "status": "Actual", "messageType": msg, "sent": sent, "effective": sent, "onset": sent,
         "ends": ends, "expires": ends, "senderName": sender, "areaDesc": area, "description": desc, "headline": event,
         "geocode": {"UGC": ugc}, "parameters": {"VTEC": [vtec] if vtec else []}, "references": []}
    return {"id": aid, "properties": p}


BURGAW = feat("Flood Advisory", ["NCC141"], "/O.EXT.KILM.FL.Y.0002.000000T0000Z-261206T0600Z/")


def body(*fs):
    return {"features": list(fs)}


def fetcher(mapping):
    """mapping: substring of the URL -> body (or None for a failed fetch). Records every URL asked."""
    seen = []

    def f(url):
        seen.append(url)
        for k, v in mapping.items():
            if k in url:
                return v
        return body()
    f.seen = seen
    return f


class Classify(unittest.TestCase):
    def test_families(self):
        import alert_status
        fl = alert_status.parse_vtec(["/O.NEW.KILM.FL.W.0001.261201T0000Z-261206T0600Z/"])
        cf = alert_status.parse_vtec(["/O.NEW.KILM.CF.Y.0001.261201T0000Z-261206T0600Z/"])
        self.assertEqual(ra.family_of("Flood Warning", ["NCC141"], fl), "river")
        self.assertEqual(ra.family_of("Flash Flood Warning", ["NCC141"], []), "river")
        self.assertEqual(ra.family_of("Small Craft Advisory", ["AMZ250"], []), "marine")
        self.assertEqual(ra.family_of("Wind Advisory", ["NCZ107"], []), "land")
        self.assertEqual(ra.family_of("Coastal Flood Advisory", ["NCZ108"], cf), "land")   # coastal flood is not river
        self.assertEqual(ra.family_of("Rip Current Statement", ["NCZ108"], []), "land")
        self.assertEqual(ra.family_of("Dense Fog Advisory", ["NCZ108", "AMZ250"], []), "land")

    def test_terminology_labels(self):
        self.assertEqual(ra.FAMILY_LABEL, {"marine": "Marine", "land": "Land", "river": "River"})


class Times(unittest.TestCase):
    def test_flood_advisory_expiry_is_sunday(self):
        # NWS: "until late Saturday night". That is 1:00 AM ET on Sunday 6 December 2026.
        self.assertEqual(ra.et_stamp("2026-12-06T01:00:00-05:00"), "Sun Dec 6, 1:00 AM ET")
        self.assertEqual(ra.et_stamp("2026-12-06T06:00:00Z"), "Sun Dec 6, 1:00 AM ET")
        self.assertEqual(ra.et_stamp("2026-12-02T01:47:00Z"), "Tue Dec 1, 8:47 PM ET")
        self.assertEqual(ra.et_stamp("garbage"), "")
        self.assertEqual(datetime(2026, 12, 6).strftime("%A"), "Sunday")


class States(unittest.TestCase):
    def test_clear_needs_every_check_to_succeed(self):
        r = ra.combine([("a", "marine and coastal zones", body()), ("b", "New Hanover County", body())], NOW)
        self.assertEqual((r["state"], r["items"], r["failed"]), ("clear", [], []))

    def test_failed_fetch_is_unavailable_never_clear(self):
        for parts in ([("a", "A", None), ("b", "B", body())], [("a", "A", body()), ("b", "B", None)], [("a", "A", None), ("b", "B", None)]):
            r = ra.combine(parts, NOW)
            self.assertEqual(r["state"], "unavailable")
            self.assertTrue(r["failed"])

    def test_unreadable_record_is_unavailable(self):
        bad = {"id": "x", "properties": {"id": "x", "event": "Flood Advisory"}}   # no UGC, no sent
        self.assertEqual(ra.combine([("a", "A", body(bad)), ("b", "B", body())], NOW)["state"], "unavailable")
        self.assertEqual(ra.combine([("a", "A", {"nope": 1}), ("b", "B", body())], NOW)["state"], "unavailable")

    def test_active_wins_and_lists_what_could_not_be_checked(self):
        r = ra.combine([("a", "A", None), ("b", "B", body(BURGAW))], NOW)
        self.assertEqual(r["state"], "active")
        self.assertEqual(r["failed"], ["A"])
        self.assertIn("Coverage incomplete: could not read A", ra.partial_note(r))

    def test_item_fields(self):
        r = ra.combine([("b", "B", body(BURGAW))], NOW)
        it = r["items"][0]
        self.assertEqual((it["event"], it["family"], it["kind"], it["office"]), ("Flood Advisory", "river", "advisory", "NWS Wilmington NC"))
        self.assertEqual(it["where"], "Northeast Cape Fear River near Burgaw")
        self.assertEqual((it["issued"], it["expires"]), ("Tue Dec 1, 8:47 PM ET", "Sun Dec 6, 1:00 AM ET"))

    def test_ended_and_cancelled_products_are_not_current(self):
        ended = feat("Flood Advisory", ["NCC141"], ends="2026-12-01T00:00:00-05:00", aid="e")
        canc = feat("Flood Advisory", ["NCC141"], "/O.CAN.KILM.FL.Y.0002.000000T0000Z-261206T0600Z/", msg="Cancel", aid="c")
        self.assertEqual(ra.combine([("b", "B", body(ended, canc))], NOW)["state"], "clear")

    def test_later_update_of_same_event_replaces_earlier(self):
        a = feat("Flood Advisory", ["NCC141"], "/O.NEW.KILM.FL.Y.0002.261201T0000Z-261206T0600Z/", aid="one", sent="2026-12-01T10:00:00-05:00")
        b = feat("Flood Advisory", ["NCC141"], "/O.EXT.KILM.FL.Y.0002.000000T0000Z-261206T0600Z/", aid="two", sent="2026-12-01T20:47:00-05:00")
        r = ra.combine([("x", "X", body(a, b))], NOW)
        self.assertEqual([i["id"] for i in r["items"]], ["two"])


class Geography(unittest.TestCase):
    def test_county_zone_ids(self):
        self.assertEqual(ra.county_zone("Pender"), "NCC141")
        self.assertEqual(ra.county_zone("New Hanover"), "NCC129")
        self.assertEqual(len(ra.NC_COUNTY_ZONE), 100)
        self.assertEqual(len(set(ra.NC_COUNTY_ZONE.values())), 100)

    def test_wilmington_region_never_asks_for_pender(self):
        sc = ra.scope_for_region("wilmington")
        self.assertIn("NCC129", sc["county_zones"])
        self.assertNotIn("NCC141", sc["county_zones"])
        self.assertNotIn("NCC141", sc["county_url"])

    def test_topsail_covers_pender(self):
        self.assertIn("NCC141", ra.scope_for_region("topsail")["county_zones"])

    def test_neuse_never_includes_contentnea_hookerton_counties(self):
        for rid in ("neuse-river", "falls-lake"):
            sc = ra.scope_for_region(rid)
            for bad in ("Greene", "Lenoir", "Pitt"):
                self.assertNotIn(ra.county_zone(bad), sc["county_zones"])

    def test_falls_lake_is_not_jordan_lake(self):
        self.assertEqual(ra.scope_for_region("falls-lake")["counties"], ["Wake", "Durham"])
        self.assertNotIn("Chatham", ra.scope_for_region("falls-lake")["counties"])

    def test_falls_lake_includes_wake_and_durham_not_granville_or_chatham(self):
        sc = ra.scope_for_region("falls-lake")
        self.assertEqual(sc["counties"], ["Wake", "Durham"])
        for z in ("NCC183", "NCC063", "NCZ025"):
            self.assertIn(z, sc["county_zones"])
            self.assertIn(z, sc["county_url"])
        self.assertNotIn("Granville", sc["counties"])
        self.assertNotIn("Chatham", sc["counties"])
        self.assertNotIn("NCC077", sc["county_zones"])
        self.assertNotIn("NCZ008", sc["county_zones"])
        self.assertNotIn(ra.county_zone("Chatham"), sc["county_zones"])
        self.assertEqual(
            sc["county_url"],
            "https://api.weather.gov/alerts/active?status=actual&zone=NCC183,NCC063,NCZ025,NCZ041",
        )
        self.assertEqual(
            sc["base_url"],
            "https://api.weather.gov/alerts/active?status=actual&point=35.9411,-78.5833",
        )

    def test_jordan_lake_scope_is_unchanged(self):
        self.assertEqual(ra.REGION_SCOPE["jordan-lake"], {"counties": ["Chatham", "Durham"], "extra": []})
        sc = ra.scope_for_region("jordan-lake")
        self.assertEqual(sc["counties"], ["Chatham", "Durham"])
        self.assertEqual(sc["county_zones"], ["NCC037", "NCC063", "NCZ040", "NCZ025"])
        self.assertEqual(
            sc["county_url"],
            "https://api.weather.gov/alerts/active?status=actual&zone=NCC037,NCC063,NCZ040,NCZ025",
        )
        self.assertEqual(
            sc["base_url"],
            "https://api.weather.gov/alerts/active?status=actual&point=35.6547,-79.0683",
        )

    def test_falls_lake_failed_durham_county_feed_is_never_clear(self):
        f = fetcher({"NCC063": None})
        res = ra.check_region("falls-lake", f, NOW)
        self.assertEqual(res["state"], "unavailable")
        self.assertTrue(res["failed"])
        html_ = ra.helm_block(res)
        brief = ra.brief_section(res)
        for out in (html_, brief):
            self.assertNotIn("for the areas checked", out)
            self.assertNotIn('data-river-scope="clear"', out)
            self.assertNotIn("mb-now-clear", out)
            self.assertIn("could not be fully checked", out)
            self.assertIn("Wake and Durham counties", out)
            self.assertNotIn("Granville", out)
        self.assertTrue(any("point=35.9411,-78.5833" in u for u in f.seen))
        self.assertTrue(any(
            "zone=" in u and "NCC063" in u and "NCZ025" in u and "NCC183" in u and "NCZ041" in u
            for u in f.seen
        ))

    def test_falls_lake_incomplete_county_feed_still_shows_active_and_is_not_clear(self):
        f = fetcher({"NCC063": None, "point=": body(BURGAW)})
        res = ra.check_region("falls-lake", f, NOW)
        self.assertEqual(res["state"], "active")
        self.assertTrue(res["failed"])
        html_ = ra.helm_block(res)
        self.assertIn("Flood Advisory", html_)
        self.assertIn("Coverage incomplete", html_)
        self.assertNotIn("for the areas checked", html_)
        self.assertIn('data-coverage="incomplete"', html_)
        self.assertNotIn("Granville", html_)

    def test_falls_lake_clear_names_wake_and_durham_not_granville(self):
        html_ = ra.helm_block(ra.check_region("falls-lake", fetcher({}), NOW))
        self.assertIn('data-river-scope="clear"', html_)
        self.assertIn("Wake and Durham counties", html_)
        self.assertIn("alerts at the Falls Lake Dam", html_)
        self.assertNotIn("Granville", html_)
        brief = ra.brief_section(ra.check_region("falls-lake", fetcher({}), NOW))
        self.assertIn("Wake and Durham counties", brief)
        self.assertNotIn("Granville", brief)

    def test_burgaw_product_reaches_pender_pages_not_new_hanover_pages(self):
        f = fetcher({"NCC141": body(BURGAW)})
        top = ra.check_region("topsail", f, NOW)
        self.assertEqual(top["state"], "active")
        wil = ra.check_region("wilmington", fetcher({"NCC141": body(BURGAW)}), NOW)
        self.assertEqual(wil["state"], "clear")      # the county request for New Hanover does not ask for Pender at all

    def test_every_region_scope_resolves(self):
        for rid in ra.REGION_SCOPE:
            sc = ra.scope_for_region(rid)
            self.assertIsNotNone(sc, rid)
            self.assertTrue(sc["county_zones"])

    def test_unknown_region_has_no_scope(self):
        self.assertIsNone(ra.scope_for_region("not-a-region"))
        self.assertIsNone(ra.check_region("not-a-region", fetcher({}), NOW))

    def test_uses_free_nws_api_only(self):
        f = fetcher({})
        ra.check_region("topsail", f, NOW)
        ra.check_region("falls-lake", f, NOW)
        self.assertTrue(f.seen)
        for u in f.seen:
            self.assertTrue(u.startswith("https://api.weather.gov/alerts/active?"), u)


class Wording(unittest.TestCase):
    def test_clear_names_its_scope_and_what_it_does_not_cover(self):
        res = ra.check_region("wilmington", fetcher({}), NOW)
        html_ = ra.helm_block(res)
        self.assertIn('data-river-scope="clear"', html_)
        self.assertIn("for the areas checked", html_)
        self.assertIn("New Hanover County", html_)
        self.assertIn("not part of this check", html_)
        self.assertNotRegex(html_.lower(), r"all[- ]clear|no active nws alerts right now")

    def test_unavailable_is_its_own_state(self):
        res = ra.check_region("wilmington", fetcher({"NCC129": None}), NOW)
        html_ = ra.helm_block(res)
        self.assertEqual(res["state"], "unavailable")
        self.assertIn('data-river-scope="unavailable"', html_)
        self.assertIn("could not be fully checked", html_)
        self.assertIn("cannot say whether", html_)
        self.assertNotIn('class="haz clear"', html_)

    def test_active_block_labels_family_office_and_times(self):
        res = ra.check_region("topsail", fetcher({"NCC141": body(BURGAW)}), NOW)
        html_ = ra.helm_block(res)
        for s in ("Flood Advisory", "RIVER", "NWS Wilmington NC", "Issued Tue Dec 1, 8:47 PM ET", "Expires Sun Dec 6, 1:00 AM ET",
                  "Northeast Cape Fear River near Burgaw"):
            self.assertIn(s, html_)
        self.assertNotIn("Saturday, December 6", html_)

    def test_apply_helm_replaces_only_the_hazards_block(self):
        page = ('<main><div class="haz clear" id="hazards" role="status"><div class="haz-rows"><p>x</p></div>'
                '<a class="haz-link" href="https://www.weather.gov/mhx/" rel="noopener">NWS details</a></div><p>after</p></main>')
        out = ra.apply_helm(page.encode(), "wilmington", fetcher({})).decode()
        self.assertIn('data-river-scope="clear"', out)
        self.assertTrue(out.startswith("<main>") and out.endswith("<p>after</p></main>"))

    def test_apply_helm_leaves_the_freshwater_first_paint_alone(self):
        page = b'<div class="haz unknown" id="hazards"><div class="haz-rows"><p>Checking NWS alerts</p></div><a class="haz-link" href="x">NWS details</a></div>'
        self.assertEqual(ra.apply_helm(page, "falls-lake", fetcher({})), page)

    def test_apply_helm_never_raises_and_never_invents_clear(self):
        def boom(url):
            raise RuntimeError("down")
        page = b'<div class="haz clear" id="hazards"><div class="haz-rows"><p>x</p></div><a class="haz-link" href="x">NWS details</a></div>'
        out = ra.apply_helm(page, "wilmington", boom)
        self.assertEqual(out, page)   # a broken fetcher leaves the page as it was, and never says Clear by itself

    def test_default_fetch_failure_is_unavailable(self):
        import conditions
        real = conditions.nws_json

        def down(url, ttl=None):
            raise OSError("network down")
        conditions.nws_json = down
        try:
            self.assertEqual(ra.check_region("wilmington")["state"], "unavailable")
        finally:
            conditions.nws_json = real

    def test_default_fetch_uses_the_existing_five_minute_alert_cache(self):
        import conditions
        real, seen = conditions.nws_json, []

        def spy(url, ttl=None):
            seen.append(ttl)
            return body()
        conditions.nws_json = spy
        try:
            self.assertEqual(ra.check_region("wilmington")["state"], "clear")
        finally:
            conditions.nws_json = real
        self.assertEqual(seen, [conditions.TTL_ALERTS, conditions.TTL_ALERTS])
        self.assertEqual(conditions.TTL_ALERTS, 300)


class BylPreview(unittest.TestCase):
    def setUp(self):
        freeze_modules(self, NOW, "river_alerts")   # Ed <named authorization>: fixture instant, not the real date
        import byl_data
        import byl_page
        self.bd, self.bp = byl_data, byl_page
        self.sites = byl_data.load_sites()
        self.recs = byl_data.load_records()

    def fake(self, mapping):
        bd = self.bd

        class F:
            urls = []

            def get(self, src, url):
                F.urls.append(url)
                for k, v in mapping.items():
                    if k in url:
                        if v is None:
                            raise bd.SourceDown(src)
                        return v
                return body()
        return F

    def card(self, sid, mapping, river=True):
        F = self.fake(mapping)
        fn = self.bd.nws_alerts_river if river else self.bd.nws_alerts
        return fn(self.sites[sid], self.recs[sid], F()), F

    def test_castle_hayne_checks_new_hanover_not_pender(self):
        c, F = self.card("baa-castle-hayne", {"NCC141": body(BURGAW)})
        self.assertEqual(c["kind"], "obs")
        self.assertEqual(c["alerts"], [])
        self.assertTrue(any("zone=NCC129" in u for u in F.urls))
        self.assertFalse(any("NCC141" in u for u in F.urls))
        html_ = self.bp.card_html(c)
        self.assertIn("New Hanover County", html_)
        self.assertIn("not part of this check", html_)
        self.assertNotIn("Burgaw", html_)

    def test_holly_shelter_shows_the_pender_product_with_scope(self):
        c, F = self.card("baa-holly-shelter", {"NCC141": body(BURGAW)})
        self.assertEqual(c["kind"], "fcst")
        html_ = self.bp.card_html(c)
        for s in ("Flood Advisory", "(River)", "NWS Wilmington NC", "Northeast Cape Fear River near Burgaw", "Expires Sun Dec 6, 1:00 AM ET"):
            self.assertIn(s, html_)

    def test_county_failure_is_unavailable(self):
        c, _ = self.card("baa-castle-hayne", {"NCC129": None})
        self.assertEqual(c["kind"], "unav")
        self.assertIn("Could not read", c["note"])

    def test_point_failure_is_unavailable(self):
        c, _ = self.card("baa-castle-hayne", {"point=": None})
        self.assertEqual(c["kind"], "unav")

    def test_public_path_is_the_old_card(self):
        c, F = self.card("baa-castle-hayne", {}, river=False)
        self.assertFalse(any("zone=" in u for u in F.urls))
        self.assertNotIn("river", c)
        self.assertIn("No NWS alert listed for this point.", self.bp.card_html(c))

    def test_assemble_uses_river_card_only_when_preview(self):
        import inspect
        src = inspect.getsource(self.bd.assemble)
        self.assertIn("nws_alerts_river(site, rec, f)) if preview else", src)


class BriefPreview(unittest.TestCase):
    PAGE = ('<head><meta name="description" content="Morning Brief for Topsail, issued Wed Dec 2, 7:44 AM ET. No NWS marine advisories at issue. Wind 17 kt.">'
            '<meta property="og:description" content="Morning Brief for Topsail, issued Wed Dec 2, 7:44 AM ET. No NWS marine advisories at issue. Wind 17 kt.">'
            '<meta name="twitter:description" content="x"></head><main><section class="mb-adv is-clear"><p>No NWS marine advisories for this area.</p></section>'
            '<p>No advisories and no big overnight changes in the readings.</p></main>')

    def setUp(self):
        freeze_modules(self, NOW, "river_alerts")   # Ed <named authorization>: fixture instant, not the real date

    def test_scoped_wording_and_active_first_in_share_text(self):
        out = ra.apply_brief(self.PAGE, "topsail", fetcher({"NCC141": body(BURGAW)}))
        self.assertIn('id="mb-river"', out)
        self.assertIn("No NWS marine advisories for these marine and coastal zones.", out)
        self.assertIn("No marine advisories and no big overnight changes", out)
        d = re.search(r'name="description" content="([^"]*)"', out).group(1)
        self.assertTrue(d.startswith("NWS now: Flood Advisory (River)."), d)
        self.assertLessEqual(len(d), 320)

    def test_clear_and_unavailable_sections(self):
        out = ra.apply_brief(self.PAGE, "wilmington", fetcher({}))
        self.assertIn("No NWS watches, warnings or advisories for the areas checked", out)
        self.assertNotIn("NWS now:", out)
        out = ra.apply_brief(self.PAGE, "wilmington", fetcher({"NCC129": None}))
        self.assertIn("could not be fully checked", out)
        self.assertIn("is-unknown", out)

    def test_unknown_region_page_is_unchanged(self):
        self.assertEqual(ra.apply_brief(self.PAGE, "nowhere", fetcher({})), self.PAGE)


class IncompleteCoverageAndLinks(unittest.TestCase):
    """Ed t674u: never suppress a known active warning because another required feed is unavailable."""
    WARN = feat("Small Craft Advisory", ["AMZ250"], "/O.NEW.KILM.SC.Y.0001.261202T1500Z-261203T0000Z/", area="Coastal waters",
                desc="* WHAT...Northeast winds 20 to 25 kt.\n\n* WHERE...Coastal waters from Surf City to Cape Fear NC out 20 nm.\n\n* WHEN...Until 7 PM EST.",
                aid="urn:oid:2.49.0.1.840.0.fixture.marine", ends="2026-12-02T19:00:00-05:00")
    LINK = "https://api.weather.gov/alerts/urn:oid:2.49.0.1.840.0.fixture.1"

    def setUp(self):
        freeze_modules(self, NOW, "river_alerts")   # Ed <named authorization>: fixture instant, not the real date

    def test_county_feed_down_marine_warning_still_shown(self):
        res = ra.check_region("wilmington", fetcher({"NCC129": None, "AMZ250": body(self.WARN)}), NOW)
        self.assertEqual(res["state"], "active")
        self.assertEqual([i["event"] for i in res["items"]], ["Small Craft Advisory"])
        self.assertEqual(res["failed"], ["New Hanover County (land and river-flood products)"])
        h = ra.helm_block(res)
        self.assertIn("Small Craft Advisory", h)
        self.assertIn('data-coverage="incomplete"', h)
        self.assertIn("Coverage incomplete: could not read New Hanover County (land and river-flood products)", h)
        self.assertNotIn("for the areas checked", h)

    def test_marine_feed_down_county_warning_still_shown(self):
        res = ra.check_region("topsail", fetcher({"NCC141": body(BURGAW), "AMZ158": None}), NOW)
        self.assertEqual(res["state"], "active")
        self.assertEqual([i["event"] for i in res["items"]], ["Flood Advisory"])
        self.assertEqual(res["failed"], ["marine and coastal zones"])
        h = ra.helm_block(res)
        self.assertIn("Flood Advisory", h)
        self.assertIn('data-coverage="incomplete"', h)
        self.assertIn("Coverage incomplete: could not read marine and coastal zones", h)

    def test_full_coverage_is_marked_full(self):
        h = ra.helm_block(ra.check_region("topsail", fetcher({"NCC141": body(BURGAW)}), NOW))
        self.assertIn('data-coverage="full"', h)
        self.assertNotIn("Coverage incomplete", h)

    def test_brief_and_share_text_show_active_and_incomplete(self):
        res = ra.check_region("wilmington", fetcher({"NCC129": None, "AMZ250": body(self.WARN)}), NOW)
        sec = ra.brief_section(res)
        self.assertIn("Small Craft Advisory", sec)
        self.assertIn('data-coverage="incomplete"', sec)
        self.assertLess(sec.index("Coverage incomplete"), sec.index("Small Craft Advisory"))
        self.assertEqual(ra.share_prefix(res), "NWS now: Small Craft Advisory (Marine). Coverage incomplete.")

    def test_byl_both_directions(self):
        sites, recs = __import__("byl_data").load_sites(), __import__("byl_data").load_records()
        import byl_data
        import byl_page

        def card(sid, mapping):
            class F:
                def get(self, src, url):
                    for k, v in mapping.items():
                        if k in url:
                            if v is None:
                                raise byl_data.SourceDown(src)
                            return v
                    return body()
            return byl_data.nws_alerts_river(sites[sid], recs[sid], F())
        c = card("baa-holly-shelter", {"point=": None, "NCC141": body(BURGAW)})   # point feed down, county warning known
        self.assertEqual(c["kind"], "fcst")
        self.assertIn("Coverage incomplete: could not read alerts at this point", c["note"])
        h = byl_page.card_html(c)
        self.assertIn("Flood Advisory", h)
        self.assertLess(h.index("Coverage incomplete"), h.index("<details"))
        c = card("baa-holly-shelter", {"NCC141": None, "point=": body(feat("Wind Advisory", ["NCZ105"], "/O.NEW.KILM.WI.Y.0001.261202T1500Z-261203T0000Z/", aid="w"))})
        self.assertEqual(c["kind"], "fcst")
        self.assertIn("Coverage incomplete: could not read Pender County land and river-flood products", c["note"])
        self.assertIn("Wind Advisory", byl_page.card_html(c))

    def test_each_product_has_its_nws_link(self):
        res = ra.combine([("b", "B", body(BURGAW))], NOW)
        self.assertEqual(res["items"][0]["link"], self.LINK.replace("fixture.1", "fixture.1"))
        for blk in (ra.helm_block(ra.check_region("topsail", fetcher({"NCC141": body(BURGAW)}), NOW)),
                    ra.brief_section(ra.check_region("topsail", fetcher({"NCC141": body(BURGAW)}), NOW))):
            self.assertIn(self.LINK, blk)
            self.assertIn("NWS alert text", blk)

    def test_link_is_only_an_nws_alert_url(self):
        self.assertEqual(ra.item_link("https://api.weather.gov/alerts/urn:oid:2.49.0.1.840.0.x"), "https://api.weather.gov/alerts/urn:oid:2.49.0.1.840.0.x")
        self.assertEqual(ra.item_link("javascript:alert(1)"), "https://www.weather.gov/alerts")   # Ed t786u: retired host replaced
        self.assertEqual(ra.item_link("https://evil.example/alerts/x"), "https://www.weather.gov/alerts")

    def test_byl_item_keeps_office_times_link(self):
        import byl_data
        import byl_page
        sites, recs = byl_data.load_sites(), byl_data.load_records()

        class F:
            def get(self, src, url):
                return body(BURGAW) if "NCC141" in url else body()
        c = byl_data.nws_alerts_river(sites["baa-holly-shelter"], recs["baa-holly-shelter"], F())
        h = byl_page.card_html(c)
        for s in ("NWS Wilmington NC", "Issued Tue Dec 1, 8:47 PM ET", "Expires Sun Dec 6, 1:00 AM ET", self.LINK):
            self.assertIn(s, h)


class NarrowPhoneCss(unittest.TestCase):
    def test_apply_helm_injects_wrap_rules_once_and_only_in_preview_output(self):
        page = (b'<html><head><title>x</title></head><body><div class="haz clear" id="hazards"><div class="haz-rows"><p>x</p></div>'
                b'<a class="haz-link" href="x">NWS details</a></div></body></html>')
        out = ra.apply_helm(page, "wilmington", fetcher({})).decode()
        self.assertEqual(out.count('id="rv-css"'), 1)
        self.assertIn("white-space:normal!important", out)
        self.assertIn("overflow-wrap:anywhere", out)
        self.assertEqual(ra.apply_helm(out.encode(), "wilmington", fetcher({})).decode().count('id="rv-css"'), 1)


class IsolationAndAds(unittest.TestCase):
    def test_only_preview_gated_code_imports_river_alerts(self):
        users = sorted(p.name for p in ROOT.glob("*.py") if p.name != "river_alerts.py" and "river_alerts" in p.read_text(encoding="utf-8"))
        self.assertEqual(users, ["byl_data.py", "helm_phase1.py", "server.py"])

    def test_helm_import_is_only_in_the_non_public_branch(self):
        import helm_phase1
        import inspect
        src = inspect.getsource(helm_phase1.home_page)
        self.assertLess(src.index("if public:"), src.index("import river_alerts"))
        self.assertIn("return publicize_home(out)", src[:src.index("import river_alerts")])

    def test_server_import_is_only_in_the_cookie_gated_brief_route(self):
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("import river_alerts"), 1)
        i = src.index("import river_alerts")
        route = src.rfind('if parsed.path.startswith("/preview/brief/")', 0, i)
        self.assertGreater(route, 0)
        self.assertIn("if not self._preview_ok():", src[route:i])

    def test_protected_files_are_byte_identical_to_production(self):
        import subprocess
        # Re-based for the integration (Ed t680u): protected public files must equal the live production tip 49895b1 (wording + clamp releases), not the pre-release 7581971.
        # Ed t753u: signature_helm.py only is re-pinned to the reviewed reliability commit 08cfa0f.
        pins = {"signature_helm.py": "08cfa0f"}
        # Ed t776u P1 / t782u: dashboard.js, homepage_boot.py and lake.js only are re-pinned to the reviewed stale-alert correction commit e0fe48e.
        pins.update({"dashboard.js": "e0fe48e", "homepage_boot.py": "e0fe48e", "lake.js": "e0fe48e"})
        pins["brief.py"] = "e0fe48e"   # Ed t786u: brief.py re-pinned for the two retired-host link replacements only
        # Ed t790u: signature_helm.py, sprint_home.py and lake.js only are re-pinned to the reviewed freshwater alert refresh commit baa3b8c.
        pins.update({"signature_helm.py": "baa3b8c", "sprint_home.py": "baa3b8c", "lake.js": "baa3b8c"})
        # Ed t791u: signature_helm.py and lake.js only are re-pinned to the reviewed targeted-review commit 8b8a538.
        pins.update({"signature_helm.py": "8b8a538", "lake.js": "8b8a538"})
        pins["dashboard.js"] = "f686acc"   # Ed Dec 10 8:06 PM P4A/P4B: reviewed actual-station label commit
        pins["brief.py"] = "dd83c0b"   # Ed t852u/t853u (Dec 12 2026): brief.py re-pinned to the reviewed Morning Brief prevention candidate dd83c0b only
        pins["signature_helm.py"] = "d5cb6e4"   # Ed t856u/t857u (Dec 12 2026): signature_helm.py re-pinned to the reviewed desktop photo correction d5cb6e4 only
        for rel in ("brief_preview.py", "brief.py", "brief_format.py", "signature_helm.py", "sprint_home.py", "homepage_boot.py",
                    "dashboard.js", "lake.js"):
            out = subprocess.run(["git", "diff", "--name-only", pins.get(rel, "49895b1"), "--", rel], cwd=ROOT, capture_output=True, text=True)
            if out.returncode == 0:
                self.assertEqual(out.stdout.strip(), "", rel)

    def test_river_alerts_does_not_touch_ads_or_server(self):
        src = (ROOT / "river_alerts.py").read_text(encoding="utf-8")
        for bad in ("import server", "ads.json", "HARD_PAUSE", "SOFT_VTEC", "storm_mode"):
            self.assertNotIn(bad, src)

    def test_river_flood_vtec_does_not_pause_ads(self):
        import server
        for k in ("FL.W", "FL.Y", "FA.W", "FF.W"):
            self.assertNotIn(k, server.HARD_PAUSE_VTEC)
            self.assertNotIn(k, server.SOFT_VTEC)


if __name__ == "__main__":
    unittest.main()
