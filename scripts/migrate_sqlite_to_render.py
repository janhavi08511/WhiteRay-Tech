#!/usr/bin/env python
"""Plan or apply a conservative SQLite-to-PostgreSQL CMS data migration."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone as datetime_timezone
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class MigrationSafetyError(RuntimeError):
    """Raised when an import cannot proceed without risking existing data."""


@dataclass
class Operation:
    model: str
    source_pk: int | str
    action: str
    reason: str
    target_pk: int | None = None
    foreign_keys: dict[str, int | None] = field(default_factory=dict)
    media_dependencies: list[dict[str, str]] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict, repr=False)
    warnings: list[str] = field(default_factory=list)

    def public_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "model": self.model,
            "source_pk": self.source_pk,
            "target_pk": self.target_pk,
            "action": self.action,
            "reason": self.reason,
        }
        if self.foreign_keys:
            result["foreign_keys"] = self.foreign_keys
        if self.media_dependencies:
            result["media_dependencies"] = self.media_dependencies
        if self.warnings:
            result["warnings"] = self.warnings
        timestamp_fields = [
            name
            for name in self.payload
            if name in {"created_at", "updated_at"}
        ]
        if self.action == "INSERT" and timestamp_fields:
            result["inserted_row_timestamp_restores"] = timestamp_fields
        return result


MODEL_SPECS = (
    ("content.ContentCategory", (("slug",), ("name",)), ()),
    ("content.ContentTag", (("slug",), ("name",)), ()),
    ("content.Article", (("slug",),), ("created_at", "updated_at")),
    ("site_settings.ContactInquiry", (), ()),
    ("theme.ThemeSettings", (), ()),
    ("seo.SEOSettings", (), ()),
)

EXCLUDED_MODELS = {
    "services.Service": "Protected Render content; requires separate approval.",
    "products.Product": "Protected Render content; requires separate approval.",
    "products.ProductImage": "Protected Render content and file references.",
    "team.TeamMember": "Protected Render content; requires separate approval.",
    "about.AboutSection": "Protected Render content; overlapping sections.",
    "navigation.NavigationItem": "Protected Render navigation and URL differences.",
    "page_builder.Page": "Contact page natural-key conflict; archive page is Render-only.",
    "page_builder.PageSection": "Would change published page content.",
    "page_builder.SectionRevision": "References page records requiring a reviewed map.",
    "page_builder.PageRedirect": "Not included in the approved import scope.",
    "home.HomePage": "Protected singleton; existing Render homepage differs.",
    "home.HomeHeroSlide": "Preserve the three existing Render slides; absent in source.",
    "home.ClientPartner": "Absent from the source schema.",
    "site_settings.SiteSettings": "Protected singleton; existing Render settings differ.",
    "site_settings.AnimatedSiteIcon": "Absent from the source schema.",
    "media_manager.MediaAsset": "Requires verified persistent media storage first.",
    "activity_logs.ActivityLog": "References have not been mapped.",
    "dashboard.DemoContentRecord": "References have not been mapped.",
    "dashboard.ManagedContentDraft": "Absent from the source schema.",
    "dashboard.ManagedContentRevision": "Absent from the source schema.",
}

INTERNAL_TABLES = {
    "django_migrations": "Migration history is not content data.",
    "django_session": "Session data is excluded.",
    "django_content_type": "Content types are target-specific.",
    "auth_permission": "Permissions are target-specific.",
}


def _configure_django(target_sqlite: Path | None, target_url_env: str) -> None:
    if target_sqlite is not None:
        os.environ["MIGRATION_TEST_SQLITE"] = str(target_sqlite)
        os.environ["CMS_ADMIN_PASSWORD"] = ""
        os.environ["DJANGO_SETTINGS_MODULE"] = "company_website.test_settings"
    else:
        target_url = os.environ.get(target_url_env, "").strip()
        if not target_url:
            raise MigrationSafetyError(
                f"Set {target_url_env} to the explicitly selected PostgreSQL target."
            )
        os.environ["DATABASE_URL"] = target_url
        os.environ["POSTGRES_URL"] = ""
        os.environ["POSTGRES_DB"] = ""
        os.environ["DJANGO_SETTINGS_MODULE"] = "company_website.settings"

    from django.conf import settings
    import django

    if settings.configured:
        raise MigrationSafetyError(
            "Django was configured before the explicit migration target. "
            "Run this script in a fresh process."
        )
    django.setup()

    if target_sqlite is not None:
        configured = settings.DATABASES["default"]
        if (
            configured.get("ENGINE") != "django.db.backends.sqlite3"
            or Path(configured["NAME"]).resolve() != target_sqlite.resolve()
        ):
            raise MigrationSafetyError("Isolated SQLite settings did not take effect.")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_media_path(value: str) -> str:
    return PurePosixPath(str(value).replace("\\", "/")).as_posix()


def _safe_source_media_path(media_root: Path, relative_path: str) -> Path:
    normalized = _normalize_media_path(relative_path)
    pure_path = PurePosixPath(normalized)
    if pure_path.is_absolute() or ".." in pure_path.parts:
        raise MigrationSafetyError(f"Unsafe media path in source data: {normalized}")
    candidate = (media_root / Path(*pure_path.parts)).resolve()
    try:
        candidate.relative_to(media_root.resolve())
    except ValueError as exc:
        raise MigrationSafetyError(f"Media path escapes source directory: {normalized}") from exc
    return candidate


def _load_media_manifest(path: Path | None) -> tuple[dict[str, str], str | None]:
    if path is None:
        return {}, None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MigrationSafetyError(f"Could not read media manifest: {exc}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("files"), list):
        raise MigrationSafetyError("Media manifest must contain a 'files' array.")
    if not document.get("storage") or not document.get("verified_at"):
        raise MigrationSafetyError("Media manifest needs 'storage' and 'verified_at' values.")

    verified: dict[str, str] = {}
    for item in document["files"]:
        if not isinstance(item, dict):
            raise MigrationSafetyError("Each media manifest file entry must be an object.")
        name = _normalize_media_path(item.get("path", ""))
        digest = str(item.get("sha256", "")).lower()
        if not name or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise MigrationSafetyError("Each media entry needs a path and SHA-256 digest.")
        if name in verified and verified[name] != digest:
            raise MigrationSafetyError(
                f"Media manifest contains conflicting checksums for {name}."
            )
        verified[name] = digest
    return verified, _sha256_file(path)


def _source_table_exists(source: sqlite3.Connection, table: str) -> bool:
    return source.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone() is not None


def _quote_sqlite_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _convert_value(field_object: Any, value: Any) -> Any:
    if value is None:
        return None
    from django.db import models
    from django.utils import dateparse, timezone

    if isinstance(field_object, models.FileField):
        return str(value)
    if isinstance(field_object, models.JSONField):
        return json.loads(value) if isinstance(value, str) else value
    if isinstance(field_object, models.DateTimeField):
        parsed = dateparse.parse_datetime(str(value))
        if parsed is None:
            raise MigrationSafetyError(
                f"Invalid datetime in source column {field_object.column}."
            )
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, datetime_timezone.utc)
        return parsed
    if isinstance(field_object, models.BooleanField):
        return bool(value)
    return field_object.to_python(value)


def _canonical(value: Any) -> Any:
    if hasattr(value, "name") and value.__class__.__name__ == "FieldFile":
        value = value.name
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=datetime_timezone.utc)
        return value.astimezone(datetime_timezone.utc).isoformat()
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return value


class MigrationPlanner:
    def __init__(
        self,
        source_path: Path,
        media_manifest_path: Path | None = None,
    ) -> None:
        self.source_path = source_path.resolve()
        self.source = sqlite3.connect(
            self.source_path.as_uri() + "?mode=ro",
            uri=True,
        )
        self.source.row_factory = sqlite3.Row
        integrity = self.source.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_violations = self.source.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if integrity != "ok" or foreign_key_violations:
            self.source.close()
            raise MigrationSafetyError(
                "Source SQLite integrity or foreign-key checks failed."
            )
        self.media_root = self.source_path.parent / "media"
        self.media_manifest, self.media_manifest_sha256 = _load_media_manifest(
            media_manifest_path
        )
        self.media_manifest_path = media_manifest_path
        self.operations: list[Operation] = []
        self.mappings: dict[str, dict[str, int]] = {}
        self.conditional_mappings: dict[str, dict[str, int]] = {}
        self.models: dict[str, Any] = {}
        self.specs: dict[str, tuple[tuple[tuple[str, ...], ...], tuple[str, ...]]] = {}
        self._load_models()

    def close(self) -> None:
        self.source.close()

    def _load_models(self) -> None:
        from django.apps import apps

        for label, unique_groups, ignored_compare_fields in MODEL_SPECS:
            app_label, model_name = label.split(".", 1)
            model = apps.get_model(app_label, model_name)
            self.models[label] = model
            self.specs[label] = (unique_groups, ignored_compare_fields)

    def _source_rows(self, model: Any) -> tuple[list[sqlite3.Row], set[str]]:
        table = model._meta.db_table
        if not _source_table_exists(self.source, table):
            return [], set()
        columns = {
            row["name"]
            for row in self.source.execute(
                f"PRAGMA table_info({_quote_sqlite_identifier(table)})"
            )
        }
        rows = self.source.execute(
            f"SELECT * FROM {_quote_sqlite_identifier(table)} "
            f"ORDER BY {_quote_sqlite_identifier(model._meta.pk.column)}"
        ).fetchall()
        return rows, columns

    def _source_values(
        self,
        model: Any,
        row: sqlite3.Row,
        columns: set[str],
        fk_maps: dict[str, dict[int, int]],
    ) -> tuple[dict[str, Any], dict[str, int | None], list[str]]:
        values: dict[str, Any] = {}
        mapped_fks: dict[str, int | None] = {}
        missing_relations: list[str] = []
        for model_field in model._meta.concrete_fields:
            if model_field.column not in columns:
                continue
            raw_value = row[model_field.column]
            if model_field.is_relation and model_field.many_to_one:
                source_fk = int(raw_value) if raw_value is not None else None
                target_fk = source_fk
                if source_fk is not None:
                    target_fk = fk_maps.get(model_field.name, {}).get(source_fk)
                    if target_fk is None:
                        missing_relations.append(
                            f"{model_field.name} source id {source_fk} has no safe target mapping"
                        )
                values[model_field.attname] = target_fk
                mapped_fks[model_field.name] = target_fk
            else:
                values[model_field.attname] = _convert_value(model_field, raw_value)
        return values, mapped_fks, missing_relations

    def _media_for_row(
        self,
        model: Any,
        row: sqlite3.Row,
        columns: set[str],
    ) -> tuple[list[dict[str, str]], bool]:
        from django.db import models

        dependencies: list[dict[str, str]] = []
        complete = True
        for model_field in model._meta.concrete_fields:
            if not isinstance(model_field, models.FileField) or model_field.column not in columns:
                continue
            raw_path = row[model_field.column]
            if not raw_path:
                continue
            name = _normalize_media_path(str(raw_path))
            source_file = _safe_source_media_path(self.media_root, name)
            source_hash = _sha256_file(source_file) if source_file.is_file() else ""
            manifest_hash = self.media_manifest.get(name, "")
            verified = bool(source_hash and source_hash == manifest_hash)
            if not verified:
                complete = False
            dependencies.append(
                {
                    "path": name,
                    "source_sha256": source_hash or "missing",
                    "target_verified": str(verified).lower(),
                }
            )
        return dependencies, complete

    def _target_schema_ok(self, model: Any) -> tuple[bool, str]:
        from django.db import connection

        table_names = set(connection.introspection.table_names())
        if model._meta.db_table not in table_names:
            return False, f"Target table {model._meta.db_table} is missing."
        with connection.cursor() as cursor:
            target_columns = {
                column.name
                for column in connection.introspection.get_table_description(
                    cursor, model._meta.db_table
                )
            }
        missing = [
            field_object.column
            for field_object in model._meta.concrete_fields
            if field_object.column not in target_columns
        ]
        if missing:
            return False, f"Target table is missing model columns: {', '.join(missing)}."
        return True, ""

    def _target_identity(self) -> dict[str, str]:
        from django.db import connection

        config = connection.settings_dict
        return {
            "vendor": connection.vendor,
            "database": str(config.get("NAME", "")),
            "host": str(config.get("HOST", "")),
        }

    def _source_user_map(self) -> dict[int, int]:
        from django.contrib.auth import get_user_model

        user_model = get_user_model()
        source_table = user_model._meta.db_table
        if not _source_table_exists(self.source, source_table):
            return {}
        source_user_columns = {
            row["name"]
            for row in self.source.execute(
                f"PRAGMA table_info({_quote_sqlite_identifier(source_table)})"
            )
        }
        if not {"id", "username"}.issubset(source_user_columns):
            return {}
        mapping: dict[int, int] = {}
        for source_user in self.source.execute(
            f"SELECT id, username FROM {_quote_sqlite_identifier(source_table)}"
        ):
            matches = list(user_model._base_manager.filter(
                username=source_user["username"]
            ).values_list("pk", flat=True)[:2])
            if len(matches) == 1:
                mapping[int(source_user["id"])] = int(matches[0])
        self.mappings["accounts.CustomUser"] = {
            str(local_pk): target_pk for local_pk, target_pk in mapping.items()
        }
        return mapping

    def _target_matches(
        self,
        model: Any,
        source_values: dict[str, Any],
        ignored_compare_fields: tuple[str, ...],
    ) -> list[Any]:
        compare_values = {
            key: value
            for key, value in source_values.items()
            if key != model._meta.pk.attname
            and key not in ignored_compare_fields
        }
        matches = []
        for instance in model._base_manager.all().iterator():
            if all(
                _canonical(getattr(instance, key)) == _canonical(value)
                for key, value in compare_values.items()
            ):
                matches.append(instance)
        return matches

    def _matching_unique_rows(
        self,
        model: Any,
        source_values: dict[str, Any],
        unique_groups: tuple[tuple[str, ...], ...],
    ) -> list[Any]:
        candidates: dict[int, Any] = {}
        for fields in unique_groups:
            query: dict[str, Any] = {}
            for name in fields:
                model_field = model._meta.get_field(name)
                value = source_values.get(model_field.attname)
                if value in (None, ""):
                    query = {}
                    break
                query[name] = value
            if query:
                for instance in model._base_manager.filter(**query):
                    candidates[int(instance.pk)] = instance
        return list(candidates.values())

    def _plan_records(
        self,
        label: str,
        fk_maps: dict[str, dict[int, int]],
        singleton: bool = False,
    ) -> dict[int, int]:
        from django.core.exceptions import ValidationError

        model = self.models[label]
        unique_groups, ignored_compare_fields = self.specs[label]
        rows, source_columns = self._source_rows(model)
        source_to_target: dict[int, int] = {}
        schema_ok, schema_reason = self._target_schema_ok(model)
        if not schema_ok and rows:
            for row in rows:
                source_pk = int(row[model._meta.pk.column])
                self.operations.append(
                    Operation(label, source_pk, "CONFLICT", schema_reason)
                )
            return source_to_target

        target_max_pk = model._base_manager.order_by("-pk").values_list(
            "pk", flat=True
        ).first() or 0
        next_pk = int(target_max_pk) + 1
        for row in rows:
            source_pk = int(row[model._meta.pk.column])
            values, mapped_fks, missing_relations = self._source_values(
                model, row, source_columns, fk_maps
            )
            values[model._meta.pk.attname] = source_pk
            warnings = []
            if label == "content.Article" and values.get("status") == "published":
                warnings.append("Published content will become public after media is verified.")
            if label == "site_settings.ContactInquiry":
                warnings.append("Contains personal inquiry data; report output omits field values.")
            if label == "theme.ThemeSettings" and values.get("active"):
                warnings.append("Importing this active theme may change the live site appearance.")
            if label == "seo.SEOSettings":
                warnings.append("Changes global SEO defaults when activated by the site.")
            media_dependencies, media_complete = self._media_for_row(
                model, row, source_columns
            )
            if missing_relations:
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        "CONFLICT",
                        "; ".join(missing_relations),
                        foreign_keys=mapped_fks,
                        media_dependencies=media_dependencies,
                    )
                )
                continue

            try:
                candidate = model(**values)
                from django.db import models

                excluded_fields = [
                    field_object.name
                    for field_object in model._meta.concrete_fields
                    if field_object.is_relation
                    or isinstance(field_object, models.FileField)
                ]
                candidate.full_clean(
                    exclude=excluded_fields,
                    validate_unique=False,
                    validate_constraints=False,
                )
            except ValidationError as exc:
                messages = " ".join(
                    str(message)
                    for field_errors in exc.message_dict.values()
                    for message in field_errors
                )
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        "CONFLICT",
                        f"Source row fails current model validation: {messages}",
                        foreign_keys=mapped_fks,
                        media_dependencies=media_dependencies,
                    )
                )
                continue

            unique_matches = self._matching_unique_rows(
                model, values, unique_groups
            )
            content_matches = self._target_matches(
                model, values, ignored_compare_fields
            )
            if unique_matches:
                if len(unique_matches) == 1 and unique_matches[0] in content_matches:
                    target_pk = int(unique_matches[0].pk)
                    source_to_target[source_pk] = target_pk
                    action = "SKIP"
                    reason = "An identical natural-key record already exists."
                else:
                    self.operations.append(
                        Operation(
                            label,
                            source_pk,
                            "CONFLICT",
                            "A unique natural key exists with different or ambiguous content.",
                            foreign_keys=mapped_fks,
                            media_dependencies=media_dependencies,
                        )
                    )
                    continue
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        action,
                        reason,
                        target_pk,
                        mapped_fks,
                        media_dependencies,
                    )
                )
                continue

            if content_matches:
                if len(content_matches) == 1:
                    target_pk = int(content_matches[0].pk)
                    source_to_target[source_pk] = target_pk
                    self.operations.append(
                        Operation(
                            label,
                            source_pk,
                            "SKIP",
                            "Identical content already exists under a different primary key.",
                            target_pk,
                            mapped_fks,
                            media_dependencies,
                        )
                    )
                else:
                    self.operations.append(
                        Operation(
                            label,
                            source_pk,
                            "CONFLICT",
                            "Identical-content matching is ambiguous across target rows.",
                            foreign_keys=mapped_fks,
                            media_dependencies=media_dependencies,
                        )
                    )
                continue

            if singleton and model._base_manager.exists():
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        "CONFLICT",
                        "A target singleton already exists; it will not be replaced or duplicated.",
                        foreign_keys=mapped_fks,
                        media_dependencies=media_dependencies,
                    )
                )
                continue

            if label == "theme.ThemeSettings" and model._base_manager.exists():
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        "CONFLICT",
                        "Render already has theme records; adding another could change the active appearance.",
                        foreign_keys=mapped_fks,
                        media_dependencies=media_dependencies,
                    )
                )
                continue

            if not media_complete:
                proposed_pk = source_pk
                if model._base_manager.filter(pk=source_pk).exists():
                    proposed_pk = next_pk
                    next_pk += 1
                self.conditional_mappings.setdefault(label, {})[
                    str(source_pk)
                ] = proposed_pk
                self.operations.append(
                    Operation(
                        label,
                        source_pk,
                        "BLOCKED_MEDIA",
                        "Source file references need a checksum-verified target media manifest.",
                        proposed_pk,
                        mapped_fks,
                        media_dependencies,
                        values,
                        warnings=warnings,
                    )
                )
                continue

            existing_pk = model._base_manager.filter(pk=source_pk).first()
            if existing_pk is not None:
                if singleton:
                    self.operations.append(
                        Operation(
                            label,
                            source_pk,
                            "CONFLICT",
                            "The source primary key is occupied by different singleton content.",
                            foreign_keys=mapped_fks,
                        )
                    )
                    continue
                values[model._meta.pk.attname] = next_pk
                target_pk = next_pk
                next_pk += 1
                reason = "Source primary key is occupied; assigned a new target key."
            else:
                target_pk = source_pk
                reason = "No target primary-key or unique-field conflict."

            source_to_target[source_pk] = target_pk
            self.operations.append(
                Operation(
                    label,
                    source_pk,
                    "INSERT",
                    reason,
                    target_pk,
                    mapped_fks,
                    media_dependencies,
                    values,
                    warnings=warnings,
                )
            )
        self.mappings[label] = {
            str(local_pk): target_pk
            for local_pk, target_pk in source_to_target.items()
        }
        return source_to_target

    def _plan_article_tags(
        self,
        article_map: dict[int, int],
        tag_map: dict[int, int],
    ) -> None:
        from company_website.content.models import Article

        through = Article.tags.through
        article_field = next(
            field_object
            for field_object in through._meta.fields
            if field_object.is_relation
            and field_object.remote_field.model is Article
        )
        tag_field = next(
            field_object
            for field_object in through._meta.fields
            if field_object.is_relation
            and field_object.remote_field.model._meta.label == "content.ContentTag"
        )
        article_actions = {
            int(operation.source_pk): operation.action
            for operation in self.operations
            if operation.model == "content.Article"
        }
        table = through._meta.db_table
        if not _source_table_exists(self.source, table):
            return
        for row in self.source.execute(
            f"SELECT * FROM {_quote_sqlite_identifier(table)} "
            f"ORDER BY {_quote_sqlite_identifier(through._meta.pk.column)}"
        ):
            source_article = int(row[article_field.column])
            source_tag = int(row[tag_field.column])
            target_article = article_map.get(source_article)
            target_tag = tag_map.get(source_tag)
            source_pk = int(row[through._meta.pk.column])
            if (
                target_article is None
                or target_tag is None
                or article_actions.get(source_article) not in {"INSERT", "SKIP"}
            ):
                self.operations.append(
                    Operation(
                        "content.Article.tags",
                        source_pk,
                        "BLOCKED_DEPENDENCY",
                        "Article or tag has no safe target primary-key mapping.",
                        foreign_keys={
                            "article": target_article,
                            "tag": target_tag,
                        },
                    )
                )
                continue
            if through._base_manager.filter(
                **{
                    article_field.attname: target_article,
                    tag_field.attname: target_tag,
                }
            ).exists():
                action = "SKIP"
                reason = "Article-tag relationship already exists."
            else:
                action = "INSERT"
                reason = "Both related records have safe target mappings."
            self.operations.append(
                Operation(
                    "content.Article.tags",
                    source_pk,
                    action,
                    reason,
                    foreign_keys={"article": target_article, "tag": target_tag},
                    payload={
                        article_field.attname: target_article,
                        tag_field.attname: target_tag,
                    },
                )
            )

    def _excluded_records(self) -> dict[str, dict[str, Any]]:
        from django.apps import apps

        excluded: dict[str, dict[str, Any]] = {}
        for label, reason in EXCLUDED_MODELS.items():
            app_label, model_name = label.split(".", 1)
            model = apps.get_model(app_label, model_name)
            table = model._meta.db_table
            count = 0
            if _source_table_exists(self.source, table):
                count = self.source.execute(
                    f"SELECT COUNT(*) FROM {_quote_sqlite_identifier(table)}"
                ).fetchone()[0]
            excluded[label] = {
                "source_rows": count,
                "reason": reason,
            }
        internal = {}
        for table, reason in INTERNAL_TABLES.items():
            count = 0
            if _source_table_exists(self.source, table):
                count = self.source.execute(
                    f"SELECT COUNT(*) FROM {_quote_sqlite_identifier(table)}"
                ).fetchone()[0]
            internal[table] = {"source_rows": count, "reason": reason}
        return {"application_models": excluded, "internal_tables": internal}

    def _media_summary(self) -> dict[str, int]:
        from django.apps import apps
        from django.db import models

        paths: set[str] = set()
        present = 0
        target_verified = 0
        for model in apps.get_models():
            table = model._meta.db_table
            if not _source_table_exists(self.source, table):
                continue
            for model_field in model._meta.concrete_fields:
                if not isinstance(model_field, models.FileField):
                    continue
                query = (
                    f"SELECT {_quote_sqlite_identifier(model_field.column)} "
                    f"FROM {_quote_sqlite_identifier(table)} "
                    f"WHERE {_quote_sqlite_identifier(model_field.column)} IS NOT NULL "
                    f"AND {_quote_sqlite_identifier(model_field.column)} != ''"
                )
                for row in self.source.execute(query):
                    name = _normalize_media_path(row[0])
                    paths.add(name)
        for name in paths:
            source_path = _safe_source_media_path(self.media_root, name)
            if source_path.is_file():
                present += 1
                if self.media_manifest.get(name) == _sha256_file(source_path):
                    target_verified += 1
        return {
            "unique_source_paths": len(paths),
            "source_files_present": present,
            "source_files_missing": len(paths) - present,
            "target_files_checksum_verified": target_verified,
        }

    def build(self) -> dict[str, Any]:
        # Dependencies are planned before their consumers.
        category_map = self._plan_records("content.ContentCategory", {})
        tag_map = self._plan_records("content.ContentTag", {})
        user_map = self._source_user_map()
        article_map = self._plan_records(
            "content.Article",
            {
                "category": category_map,
                "author": user_map,
            },
        )
        planned_article_map = dict(article_map)
        planned_article_map.update(
            {
                int(source_pk): target_pk
                for source_pk, target_pk in self.conditional_mappings.get(
                    "content.Article", {}
                ).items()
            }
        )
        self._plan_article_tags(planned_article_map, tag_map)
        self._plan_records("site_settings.ContactInquiry", {})
        self._plan_records("theme.ThemeSettings", {})
        self._plan_records("seo.SEOSettings", {}, singleton=True)

        from django.db import connection

        counts = Counter(operation.action for operation in self.operations)
        return {
            "format_version": 1,
            "target": self._target_identity(),
            "source": {
                "path": str(self.source_path),
                "sha256": _sha256_file(self.source_path),
            },
            "media_manifest_sha256": self.media_manifest_sha256,
            "summary": {
                action.lower(): count for action, count in sorted(counts.items())
            },
            "existing_record_updates": 0,
            "deletions": 0,
            "operations": [
                operation.public_dict() for operation in self.operations
            ],
            "primary_key_mappings": self.mappings,
            "conditional_primary_key_mappings": self.conditional_mappings,
            "excluded": self._excluded_records(),
            "media": self._media_summary(),
            "safety": {
                "read_only_dry_run": True,
                "target_vendor": connection.vendor,
                "production_write_confirmation_required": connection.vendor == "postgresql",
            },
            "_operation_objects": self.operations,
        }


def _report_for_output(plan: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in plan.items() if not key.startswith("_")}


def _plan_digest(plan: dict[str, Any]) -> str:
    digest_payload = _report_for_output(plan)
    digest_payload.pop("safety", None)
    serialized = json.dumps(
        digest_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def _write_report(
    plan: dict[str, Any],
    report_file: Path | None,
    mode: str,
) -> None:
    output = _report_for_output(plan)
    output["mode"] = mode
    output["plan_sha256"] = _plan_digest(plan)
    rendered = json.dumps(output, indent=2, sort_keys=True, ensure_ascii=False)
    print(rendered)
    if report_file is not None:
        report_file.parent.mkdir(parents=True, exist_ok=True)
        temp_file = report_file.with_name(report_file.name + ".tmp")
        temp_file.write_text(rendered + "\n", encoding="utf-8")
        os.replace(temp_file, report_file)


def _save_prepared_report(plan: dict[str, Any], report_file: Path) -> None:
    report_file = report_file.expanduser().resolve()
    if report_file.exists():
        raise MigrationSafetyError(
            "Apply report path already exists; choose a new local report file."
        )
    report_file.parent.mkdir(parents=True, exist_ok=True)
    output = _report_for_output(plan)
    output["mode"] = "prepared"
    output["plan_sha256"] = _plan_digest(plan)
    temp_file = report_file.with_name(report_file.name + ".tmp")
    temp_file.write_text(
        json.dumps(output, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temp_file, report_file)


def _lock_import_tables() -> None:
    from django.db import connection

    if connection.vendor != "postgresql":
        return
    from django.apps import apps
    from company_website.content.models import Article

    labels = [label for label, _, _ in MODEL_SPECS]
    tables = {
        apps.get_model(*label.split(".", 1))._meta.db_table
        for label in labels
    }
    tables.add(Article.tags.through._meta.db_table)
    quoted = ", ".join(connection.ops.quote_name(table) for table in sorted(tables))
    with connection.cursor() as cursor:
        cursor.execute(f"LOCK TABLE {quoted} IN SHARE ROW EXCLUSIVE MODE")


def _apply_operations(plan: dict[str, Any]) -> None:
    from django.apps import apps
    from django.db import connection

    inserted_models: set[Any] = set()
    operations: list[Operation] = plan["_operation_objects"]
    for operation in operations:
        if operation.action != "INSERT":
            continue
        if operation.model == "content.Article.tags":
            from company_website.content.models import Article

            Article.tags.through._base_manager.create(**operation.payload)
            continue
        app_label, model_name = operation.model.split(".", 1)
        model = apps.get_model(app_label, model_name)
        instance = model(**operation.payload)
        model._base_manager.bulk_create([instance])
        inserted_models.add(model)

        source_timestamps = {
            field_object.attname: operation.payload[field_object.attname]
            for field_object in model._meta.concrete_fields
            if field_object.attname in operation.payload
            and getattr(field_object, "auto_now", False)
            or (
                field_object.attname in operation.payload
                and getattr(field_object, "auto_now_add", False)
            )
        }
        if source_timestamps:
            model._base_manager.filter(pk=operation.target_pk).update(
                **source_timestamps
            )

    if connection.vendor == "postgresql" and inserted_models:
        from django.core.management.color import no_style

        with connection.cursor() as cursor:
            for statement in connection.ops.sequence_reset_sql(
                no_style(), list(inserted_models)
            ):
                cursor.execute(statement)


def _production_confirmation(target: dict[str, str]) -> str:
    return f"WRITE TO {target['database']}@{target['host']}"


def _validate_apply_options(args: argparse.Namespace, target: dict[str, str]) -> None:
    if not args.apply:
        return
    plan_hash = args.approved_plan_sha256 or ""
    if len(plan_hash) != 64 or any(
        character not in "0123456789abcdefABCDEF" for character in plan_hash
    ):
        raise MigrationSafetyError(
            "--apply requires a 64-character --approved-plan-sha256."
        )
    if args.report_file is None:
        raise MigrationSafetyError("--apply requires --report-file for rollback evidence.")
    if Path(args.report_file).expanduser().exists():
        raise MigrationSafetyError(
            "Apply report path already exists; choose a new local report file."
        )
    if target["vendor"] == "postgresql":
        if not args.allow_production_writes:
            raise MigrationSafetyError(
                "PostgreSQL writes require --allow-production-writes."
            )
        if args.backup_manifest is None:
            raise MigrationSafetyError(
                "PostgreSQL writes require a fresh verified --backup-manifest."
            )
        expected = _production_confirmation(target)
        if args.confirm_production_writes != expected:
            raise MigrationSafetyError(
                "PostgreSQL writes require --confirm-production-writes "
                f"'{expected}'."
            )
        if args.backup_max_age_hours <= 0:
            raise MigrationSafetyError("--backup-max-age-hours must be positive.")
        _validate_backup_manifest(
            args.backup_manifest,
            target,
            args.backup_max_age_hours,
        )
    elif target["vendor"] == "sqlite" and args.backup_manifest is not None:
        raise MigrationSafetyError(
            "A production backup manifest is not used for an SQLite test target."
        )


def _validate_backup_manifest(
    path: Path,
    target: dict[str, str],
    max_age_hours: int,
) -> None:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MigrationSafetyError(f"Could not read backup manifest: {exc}") from exc
    required = {
        "database",
        "host",
        "created_at",
        "backup_path",
        "sha256",
        "restore_tested",
        "rollback_steps",
    }
    if not isinstance(manifest, dict) or not required.issubset(manifest):
        raise MigrationSafetyError(
            "Backup manifest is missing database, host, created_at, backup_path, "
            "sha256, restore_tested, or rollback_steps."
        )
    if manifest["database"] != target["database"] or manifest["host"] != target["host"]:
        raise MigrationSafetyError("Backup manifest target does not match the selected database.")
    if manifest["restore_tested"] is not True:
        raise MigrationSafetyError("The production backup must have a verified restore.")
    if not isinstance(manifest["rollback_steps"], list) or not manifest["rollback_steps"]:
        raise MigrationSafetyError("The backup manifest must include rollback steps.")
    try:
        created_at = datetime.fromisoformat(
            str(manifest["created_at"]).replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise MigrationSafetyError("Backup manifest created_at must be ISO-8601.") from exc
    if created_at.tzinfo is None:
        raise MigrationSafetyError("Backup manifest created_at must include a timezone.")
    age = datetime.now(datetime_timezone.utc) - created_at.astimezone(datetime_timezone.utc)
    if age.total_seconds() < 0 or age.total_seconds() > max_age_hours * 3600:
        raise MigrationSafetyError(
            f"Production backup must be no more than {max_age_hours} hours old."
        )
    backup_path = Path(str(manifest["backup_path"])).expanduser().resolve()
    if not backup_path.is_file():
        raise MigrationSafetyError("The verified production backup file is unavailable.")
    expected_hash = str(manifest["sha256"]).lower()
    if _sha256_file(backup_path) != expected_hash:
        raise MigrationSafetyError("Production backup checksum does not match its manifest.")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Plan or apply a model-aware SQLite CMS data migration."
    )
    parser.add_argument("--source", required=True, type=Path, help="Verified SQLite snapshot.")
    targets = parser.add_mutually_exclusive_group(required=True)
    targets.add_argument(
        "--target-sqlite",
        type=Path,
        help="Isolated SQLite target for tests only; must not be the source or project database.",
    )
    targets.add_argument(
        "--target-url-env",
        default="MIGRATION_TARGET_DATABASE_URL",
        help="Environment variable containing the explicit PostgreSQL target URL.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Read-only plan (default).")
    mode.add_argument("--apply", action="store_true", help="Insert only approved plan records.")
    parser.add_argument("--media-manifest", type=Path)
    parser.add_argument("--report-file", type=Path)
    parser.add_argument("--approved-plan-sha256")
    parser.add_argument("--allow-production-writes", action="store_true")
    parser.add_argument(
        "--confirm-production-writes",
        metavar="TARGET_PHRASE",
        help="Must exactly match the target identity printed by a prior dry run.",
    )
    parser.add_argument("--backup-manifest", type=Path)
    parser.add_argument("--backup-max-age-hours", type=int, default=24)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    source_path = args.source.expanduser().resolve()
    if not source_path.is_file():
        raise MigrationSafetyError(f"Source SQLite file does not exist: {source_path}")

    target_sqlite = args.target_sqlite.expanduser().resolve() if args.target_sqlite else None
    if target_sqlite is not None:
        project_database = Path(__file__).resolve().parents[1] / "db.sqlite3"
        if target_sqlite in {source_path, project_database.resolve()}:
            raise MigrationSafetyError("The source and project databases cannot be migration targets.")
        if args.allow_production_writes or args.confirm_production_writes:
            raise MigrationSafetyError("Production-write flags are invalid for an SQLite test target.")

    _configure_django(target_sqlite, args.target_url_env)

    from django.db import connection, transaction

    target_identity = {
        "vendor": connection.vendor,
        "database": str(connection.settings_dict.get("NAME", "")),
        "host": str(connection.settings_dict.get("HOST", "")),
    }
    _validate_apply_options(args, target_identity)

    try:
        with transaction.atomic():
            if args.apply:
                _lock_import_tables()
            elif connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
            planner = MigrationPlanner(source_path, args.media_manifest)
            try:
                plan = planner.build()
            finally:
                planner.close()

            plan_hash = _plan_digest(plan)
            if args.apply and plan_hash != args.approved_plan_sha256.lower():
                raise MigrationSafetyError(
                    "The live plan differs from the reviewed dry-run hash; no rows were changed."
                )

            if args.apply:
                if args.report_file is None:
                    raise MigrationSafetyError("--apply requires --report-file.")
                _save_prepared_report(plan, args.report_file)
                _apply_operations(plan)
    except MigrationSafetyError:
        raise

    _write_report(
        plan,
        args.report_file,
        "apply" if args.apply else "dry-run",
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except MigrationSafetyError as exc:
        print(f"Migration stopped safely: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
