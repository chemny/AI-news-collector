import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from adapters import aihot
NOW = datetime(2026, 11, 16, 12, tzinfo=timezone.utc)
def item(i, hours=1):
    return {'id': i, 'publishedAt': (NOW-timedelta(hours=hours)).isoformat(), 'source': {'name':'Example'}, 'links': {'original':'https://example.com/'+i}, 'originalTitle':'Original'}
class AIHOTTests(unittest.TestCase):
    def fetch(self, cfg=None, start=None, end=None):
        return aihot.fetch(cfg or {}, start or NOW-timedelta(hours=6), end or NOW)
    def setUp(self):
        self.clock=patch.object(aihot, '_utcnow', return_value=NOW, create=True); self.clock.start()
        self.sleep=patch.object(aihot, '_pause_between_pages', create=True); self.sleep.start()
        self.addCleanup(self.clock.stop); self.addCleanup(self.sleep.stop)
    def test_paginates_and_deduplicates(self):
        pages=[{'items':[item('a')], 'page':{'hasMore':True,'nextCursor':'next'}}, {'items':[item('a'),item('b')], 'page':{'hasMore':False,'nextCursor':None}}]
        with patch.object(aihot,'_get_json',side_effect=pages) as get:
            self.assertEqual([i['id'] for i in self.fetch()],['a','b'])
            self.assertEqual(parse_qs(urlparse(get.call_args_list[1].args[0]).query)['cursor'],['next'])
    def test_historical_short_window_uses_7d(self):
        with patch.object(aihot,'_get_json',return_value={'items':[],'page':{'hasMore':False}}) as get:
            self.fetch(start=NOW-timedelta(hours=48),end=NOW-timedelta(hours=42))
            self.assertEqual(parse_qs(urlparse(get.call_args.args[0]).query)['window'],['7d'])
    def test_too_old_rejected_before_request(self):
        with patch.object(aihot,'_get_json') as get:
            with self.assertRaises(ValueError): self.fetch(start=NOW-timedelta(days=8))
            get.assert_not_called()
    def test_invalid_window(self):
        with self.assertRaises(ValueError): self.fetch(start=NOW,end=NOW-timedelta(hours=1))
    def test_missing_cursor_is_not_silent_success(self):
        with patch.object(aihot,'_get_json',return_value={'items':[item('a')],'page':{'hasMore':True}}):
            with self.assertRaises(RuntimeError): self.fetch()
    def test_page_budget_is_not_silent_truncation(self):
        with patch.object(aihot,'_get_json',return_value={'items':[item('a')],'page':{'hasMore':True,'nextCursor':'next'}}):
            with self.assertRaises(RuntimeError): self.fetch({'max_pages':1})
    def test_stops_below_published_window(self):
        with patch.object(aihot,'_get_json',return_value={'items':[item('old',10)],'page':{'hasMore':True,'nextCursor':'next'}}) as get:
            self.fetch(); self.assertEqual(get.call_count,1)
    def test_repeated_cursor_fails(self):
        page={'items':[item('a')], 'page':{'hasMore':True,'nextCursor':'repeat'}}
        with patch.object(aihot,'_get_json',return_value=page) as get:
            with self.assertRaises(RuntimeError): self.fetch()
            self.assertEqual(get.call_count,2)
    def test_naive_window_rejected(self):
        with self.assertRaises(ValueError): self.fetch(start=NOW.replace(tzinfo=None))
    def test_rolling_24h_uses_safety_margin(self):
        with patch.object(aihot,'_get_json',return_value={'items':[],'page':{'hasMore':False}}) as get:
            self.fetch(start=NOW-timedelta(hours=24))
            self.assertEqual(parse_qs(urlparse(get.call_args.args[0]).query)['window'],['7d'])
    def test_timeline_order_does_not_stop_on_old_publication(self):
        pages=[{'items':[item('old',100)],'page':{'hasMore':True,'nextCursor':'next'}}, {'items':[item('new')],'page':{'hasMore':False}}]
        with patch.object(aihot,'_get_json',side_effect=pages) as get:
            self.fetch({'by':'timeline'}); self.assertEqual(get.call_count,2)
    def test_daily_report_mapping(self):
        data={'report':{'date':'2026-11-16','generatedAt':NOW.isoformat(),'sections':[{'label':'models','items':[item('a')]}],'flashes':[item('b')]}}
        with patch.object(aihot,'_get_json',return_value=data) as get:
            result=self.fetch({'mode':'daily'})
            self.assertTrue(get.call_args.args[0].endswith('/dailies/latest'))
            self.assertEqual(len(result),2); self.assertEqual(result[0]['raw_daily_date'],'2026-11-16')
            self.assertEqual(result[0]['url'],'https://example.com/a')
    def test_original_title_mapping(self):
        self.assertEqual(aihot._normalize_item(item('a'))['title_en'],'Original')
if __name__ == '__main__': unittest.main()
