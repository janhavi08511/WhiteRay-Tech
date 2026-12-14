import hashlib
import json
import sqlite3
import tempfile
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase

from company_website.content.models import Article, ContentCategory, ContentTag
from company_website.seo.models import SEOSettings
from company_website.site_settings.models import ContactInquiry
from company_website.theme.models import ThemeSettings
from scripts.migrate_sqlite_to_render import (
    MigrationPlanner,
    MigrationSafetyError,
    _apply_operations,
    _report_for_output,
    _validate_apply_options,
)


class SQLiteMigrationPlannerTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.source_path = Path(self.temp_dir.name) / "source.sqlite3"
        self._create_source()
        self.target_admin = get_user_model().objects.create_user(
            username="fixture-admin",
            password="target-only-password",
        )

    def _create_source(self, article_image=""):
        if self.source_path.exists():
            self.source_path.unlink()
        source = sqlite3.connect(self.source_path)
        source.executescript(
            """
            CREATE TABLE accounts_customuser (id INTEGER PRIMARY KEY, username TEXT, password TEXT);
            INSERT INTO accounts_customuser VALUES (1, 'fixture-admin', 'source-password-hash');

            CREATE TABLE content_contentcategory (id INTEGER PRIMARY KEY, name TEXT, slug TEXT);
            INSERT INTO content_contentcategory VALUES (1, 'Fixture topic', 'fixture-topic');

            CREATE TABLE content_contenttag (id INTEGER PRIMARY KEY, name TEXT, slug TEXT);
            INSERT INTO content_contenttag VALUES (1, 'Fixture tag', 'fixture-tag');

            CREATE TABLE content_article (
                id INTEGER PRIMARY KEY, title TEXT, slug TEXT, featured_image TEXT,
                excerpt TEXT, body TEXT, status TEXT, scheduled_at TEXT,
                seo_title TEXT, seo_description TEXT, created_at TEXT, updated_at TEXT,
                published_at TEXT, author_id INTEGER, category_id INTEGER
            );
            CREATE TABLE content_article_tags (
                id INTEGER PRIMARY KEY, article_id INTEGER, contenttag_id INTEGER
            );

            CREATE TABLE site_settings_contactinquiry (
                id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT, company TEXT,
                service_interest TEXT, message TEXT, consent INTEGER, status TEXT, created_at TEXT
            );

            CREATE TABLE theme_themesettings (
                id INTEGER PRIMARY KEY, primary_color TEXT, secondary_color TEXT,
                accent_color TEXT, background_color TEXT, text_color TEXT,
                font_family TEXT, button_radius INTEGER, active INTEGER
            );

            CREATE TABLE seo_seosettings (
                id INTEGER PRIMARY KEY, title_suffix TEXT, default_description TEXT,
                default_keywords TEXT, og_image TEXT, robots_txt TEXT, page_metadata TEXT
            );
            """
        )
        source.execute(
            """
            INSERT INTO content_article VALUES (
                1, 'Fixture article', 'fixture-article', ?, 'Excerpt', 'Body',
                'published', NULL, '', '', '2026-01-01 00:00:00',
                '2026-01-01 00:00:00', '2026-01-01 00:00:00', 1, 1
            )
            """,
            (article_image,),
        )
        source.execute("INSERT INTO content_article_tags VALUES (1, 1, 1)")
        source.execute(
            """
            INSERT INTO site_settings_contactinquiry VALUES (
                1, 'Private Fixture Name', 'private@example.test', '', '',
                'Consulting', 'Private fixture message', 1, 'new',
                '2026-01-01 00:00:00'
            )
            """
        )
        source.execute(
            "INSERT INTO theme_themesettings VALUES "
            "(2, '#2563eb', '#123d78', '#38bdf8', '#ffffff', '#0f172a', "
            "'Inter, sans-serif', 10, 0)"
        )
        source.execute(
            "INSERT INTO theme_themesettings VALUES "
            "(3, '#2563eb', '#123d78', '#38bdf8', '#ffffff', '#0f172a', "
            "'Inter, sans-serif', 10, 1)"
        )
        source.execute(
            "INSERT INTO seo_seosettings VALUES "
            "(1, 'Fixture suffix', '', '', '', 'User-agent: *\\nAllow: /', '{}')"
        )
        source.commit()
        source.close()

    def _plan(self, media_manifest_path=None):
        planner = MigrationPlanner(self.source_path, media_manifest_path)
        self.addCleanup(planner.close)
        return planner.build()

    def test_dry_run_reports_mappings_without_writing_or_leaking_inquiry_data(self):
        plan = self._plan()

        self.assertEqual(ContentCategory.objects.count(), 0)
        self.assertEqual(ContentTag.objects.count(), 0)
        self.assertEqual(Article.objects.count(), 0)
        self.assertEqual(ContactInquiry.objects.count(), 0)
        self.assertEqual(ThemeSettings.objects.count(), 0)
        self.assertEqual(SEOSettings.objects.count(), 0)
        self.assertEqual(
            plan["primary_key_mappings"]["accounts.CustomUser"],
            {"1": self.target_admin.pk},
        )
        self.assertEqual(
            plan["primary_key_mappings"]["content.ContentCategory"],
            {"1": 1},
        )
        self.assertNotIn(
            "UPDATE",
            {operation.action for operation in plan["_operation_objects"]},
        )
        active_theme = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "theme.ThemeSettings" and operation.source_pk == 3
        )
        self.assertIn("may change the live site appearance", active_theme.warnings[0])
        report = json.dumps(_report_for_output(plan))
        self.assertNotIn("Private Fixture Name", report)
        self.assertNotIn("private@example.test", report)
        self.assertNotIn("Private fixture message", report)

    def test_unique_value_conflict_is_reported_without_replacing_target(self):
        existing = ContentCategory.objects.create(
            name="Different topic",
            slug="fixture-topic",
        )

        plan = self._plan()

        category = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "content.ContentCategory"
        )
        self.assertEqual(category.action, "CONFLICT")
        self.assertEqual(ContentCategory.objects.get(pk=existing.pk).name, "Different topic")

    def test_primary_key_collision_is_remapped_and_foreign_key_uses_mapping(self):
        ContentCategory.objects.create(pk=1, name="Existing topic", slug="existing-topic")

        plan = self._plan()

        category = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "content.ContentCategory"
        )
        article = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "content.Article"
        )
        self.assertEqual(category.action, "INSERT")
        self.assertEqual(category.target_pk, 2)
        self.assertEqual(article.foreign_keys["category"], 2)
        self.assertEqual(
            plan["primary_key_mappings"]["content.ContentCategory"],
            {"1": 2},
        )

    def test_unverified_media_blocks_articles_and_their_tag_edges(self):
        self._create_source(article_image="content/not-yet-verified.png")

        plan = self._plan()
        article = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "content.Article"
        )
        relation = next(
            operation
            for operation in plan["_operation_objects"]
            if operation.model == "content.Article.tags"
        )

        self.assertEqual(article.action, "BLOCKED_MEDIA")
        self.assertEqual(relation.action, "BLOCKED_DEPENDENCY")
        self.assertEqual(Article.objects.count(), 0)

    def test_applying_insert_only_plan_is_idempotent_and_preserves_admin(self):
        initial_password_hash = self.target_admin.password
        first_plan = self._plan()
        _apply_operations(first_plan)

        self.assertEqual(ContentCategory.objects.count(), 1)
        self.assertEqual(ContentTag.objects.count(), 1)
        self.assertEqual(Article.objects.count(), 1)
        self.assertEqual(Article.tags.through.objects.count(), 1)
        self.assertEqual(ContactInquiry.objects.count(), 1)
        self.assertEqual(ThemeSettings.objects.count(), 2)
        self.assertEqual(SEOSettings.objects.count(), 1)
        self.target_admin.refresh_from_db()
        self.assertEqual(self.target_admin.password, initial_password_hash)
        self.assertEqual(Article.objects.get().author_id, self.target_admin.pk)

        second_plan = self._plan()
        self.assertEqual(
            {operation.action for operation in second_plan["_operation_objects"]},
            {"SKIP"},
        )
        _apply_operations(second_plan)
        self.assertEqual(Article.objects.count(), 1)

    def test_postgres_apply_requires_target_confirmation_and_verified_backup(self):
        target = {
            "vendor": "postgresql",
            "database": "isolated-test",
            "host": "127.0.0.1",
        }
        args = Namespace(
            apply=True,
            approved_plan_sha256="a" * 64,
            report_file=Path(self.temp_dir.name) / "apply-report.json",
            allow_production_writes=False,
            backup_manifest=None,
            backup_max_age_hours=24,
            confirm_production_writes=None,
        )

        with self.assertRaisesRegex(MigrationSafetyError, "allow-production-writes"):
            _validate_apply_options(args, target)

        args.allow_production_writes = True
        with self.assertRaisesRegex(MigrationSafetyError, "backup-manifest"):
            _validate_apply_options(args, target)

        backup_path = Path(self.temp_dir.name) / "before.dump"
        backup_path.write_bytes(b"isolated test backup")
        manifest_path = Path(self.temp_dir.name) / "backup.json"
        manifest_path.write_text(
            json.dumps({
                "database": target["database"],
                "host": target["host"],
                "created_at": datetime.now(timezone.utc).isoformat(),
                "backup_path": str(backup_path),
                "sha256": hashlib.sha256(backup_path.read_bytes()).hexdigest(),
                "restore_tested": True,
                "rollback_steps": ["Restore into a separate database."],
            }),
            encoding="utf-8",
        )
        args.backup_manifest = manifest_path
        args.confirm_production_writes = "incorrect target"
        with self.assertRaisesRegex(MigrationSafetyError, "confirm-production-writes"):
            _validate_apply_options(args, target)

        args.confirm_production_writes = "WRITE TO isolated-test@127.0.0.1"
        _validate_apply_options(args, target)
