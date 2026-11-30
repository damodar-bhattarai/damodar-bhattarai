import datetime as dt
import unittest
from sync_profile import blogs, catalogue, due, replace_section


class ProfileSyncTest(unittest.TestCase):
    def test_catalogue_links_and_markdown_are_safe(self):
        document = '## Services\n- [A <b>service</b>](https://damodar.dev/services/a): A description. [Markdown](https://damodar.dev/services/a.md)\n## Projects\n- [A project](https://damodar.dev/portfolio/a): Another description. [Markdown](https://damodar.dev/portfolio/a.md)\n'
        result = catalogue(document)
        self.assertIn(r'A \<b\>service\</b\>', result['services'])
        with self.assertRaises(ValueError):
            catalogue(document.replace('https://damodar.dev/portfolio/a)', 'https://evil.test/portfolio/a)'))
        with self.assertRaises(ValueError):
            catalogue('## Services\nNo entries')

    def test_feed_accepts_newest_items_and_rejects_private_links(self):
        feed = '<rss><channel><item><title>A &amp; B</title><link>https://damodar.dev/blogs/a</link></item></channel></rss>'
        self.assertEqual('- [A &amp; B](https://damodar.dev/blogs/a)'.replace('&amp;', '&'), blogs(feed))
        with self.assertRaises(ValueError):
            blogs(feed.replace('/blogs/a', '/admin'))
        with self.assertRaises(ValueError):
            blogs('<rss><channel/></rss>')

    def test_only_marked_section_changes(self):
        document = 'Personal introduction\n<!-- portfolio:blogs:start -->\nOld\n<!-- portfolio:blogs:end -->\nMy contact details'
        updated = replace_section(document, 'blogs', 'New')
        self.assertIn('Personal introduction', updated)
        self.assertIn('My contact details', updated)
        self.assertNotIn('Old', updated)
        with self.assertRaises(ValueError):
            replace_section(document + document, 'blogs', 'New')

    def test_blog_cadence_crosses_month_boundary(self):
        self.assertFalse(due({'blogs': '2026-11-30T03:43:00+00:00'}, dt.datetime.fromisoformat('2026-12-01T03:43:00+00:00')))
        self.assertTrue(due({'blogs': '2026-11-30T03:43:00+00:00'}, dt.datetime.fromisoformat('2026-12-02T03:40:00+00:00')))
