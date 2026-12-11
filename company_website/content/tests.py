from django.test import TestCase
from django.utils.safestring import SafeData

from .templatetags.content_extras import article_markup


class ArticleMarkupTests(TestCase):
    def test_article_markup_formats_headings_and_lists_without_trusting_html(self):
        rendered = article_markup(
            '## Practical safeguards\n\n- Review <script>alert(1)</script>\n\n'
            '- **Human oversight:** review decisions.\n\n'
            '1. **Protect data:** restrict access.\n'
            '2. **Monitor models:** test outputs.\n\n'
            'Plain <strong>text</strong> stays escaped.'
        )

        self.assertIsInstance(rendered, SafeData)
        self.assertIn('<h2>Practical safeguards</h2>', rendered)
        self.assertIn('<ul><li>Review &lt;script&gt;alert(1)&lt;/script&gt;</li></ul>', rendered)
        self.assertIn(
            '<ul><li><strong>Human oversight:</strong> review decisions.</li></ul>',
            rendered,
        )
        self.assertIn(
            '<ol><li><strong>Protect data:</strong> restrict access.</li>'
            '<li><strong>Monitor models:</strong> test outputs.</li></ol>',
            rendered,
        )
        self.assertIn('Plain &lt;strong&gt;text&lt;/strong&gt; stays escaped.', rendered)
        self.assertNotIn('<script>', rendered)
