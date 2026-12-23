"""Keeps the documentation honest. Each test compares a document with the code it describes,
so a renamed table, a new setting, or a new app shows up as a failing test, not as a wrong guide."""

import re
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.test import SimpleTestCase

ROOT = Path(settings.BASE_DIR)
DOCS = ROOT / "docs"

# Phases that are deliberately not built yet. Any other phase row must have a status.
NOT_BUILT = {6}  # JWT authentication: not installed; the API uses device keys and sessions


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class EnvironmentDocumentationTests(SimpleTestCase):
    def test_env_example_lists_every_setting_the_code_reads(self):
        code = read("smec/settings.py")
        used = set(re.findall(r'(?:environ\.get|environ\[|env_bool|env_list|env_str|getenv)\(\s*"([A-Z_0-9]+)"', code))
        documented = set(re.findall(r"^#?\s*([A-Z_0-9]+)=", read(".env.example"), re.M))
        self.assertGreater(len(used), 20)
        self.assertEqual(sorted(used - documented), [])


class SchemaDocumentationTests(SimpleTestCase):
    def test_schema_tables_and_columns_exist_in_the_models(self):
        tables = {}
        for model in apps.get_models():
            names = {f.column for f in model._meta.concrete_fields} | {f.name for f in model._meta.concrete_fields}
            tables[model._meta.db_table] = names
        text = read("docs/DATABASE_SCHEMA.md")
        problems = []
        for section in re.split(r"^### ", text, flags=re.M)[1:]:
            match = re.match(r"`?([a-z_]+)`?", section.splitlines()[0])
            if not match:
                continue
            table = match.group(1)
            if table not in tables:
                problems.append(f"table {table} is not in the code")
                continue
            for column in re.findall(r"^\| `?([a-z_]+)`? \|", section, re.M):
                if column not in tables[table]:
                    problems.append(f"{table}.{column} is not in the code")
        self.assertEqual(problems, [])

    def test_every_model_table_is_in_the_schema_document(self):
        text = read("docs/DATABASE_SCHEMA.md")
        missing = [
            m._meta.db_table for m in apps.get_models()
            if m._meta.app_label in {c.label for c in apps.get_app_configs() if str(c.path).startswith(str(ROOT))}
            and m._meta.db_table not in text
        ]
        self.assertEqual(missing, [])


class ProjectStructureDocumentationTests(SimpleTestCase):
    def test_readme_lists_every_project_app(self):
        readme = read("README.md")
        local = [c.name for c in apps.get_app_configs() if str(c.path).startswith(str(ROOT))]
        missing = [name for name in local if f"{name}/" not in readme]
        self.assertEqual(missing, [])

    def test_readme_mentions_the_deployment_folder(self):
        self.assertIn("deploy/", read("README.md"))


class ProgressDocumentationTests(SimpleTestCase):
    def test_every_phase_has_a_status(self):
        rows = dict(re.findall(r"^\| (\d+) \| .*? \| ([^|]+?) \|", read("docs/DEVELOPMENT_PROGRESS.md"), re.M))
        self.assertEqual(sorted(int(k) for k in rows), list(range(0, 23)))
        not_built = {int(k) for k, status in rows.items() if status.strip() == "belum dimulai"}
        self.assertEqual(not_built, NOT_BUILT)


class TetunReviewTests(SimpleTestCase):
    """Every Tetun translation is a draft until a native speaker reads it. Each one must say so."""

    def test_every_translated_tetun_entry_is_marked_for_review(self):
        text = read("locale/tet/LC_MESSAGES/django.po")
        missing = []
        for block in text.split("\n\n"):
            if 'msgid "' not in block or 'msgid ""' in block and "msgid_plural" in block:
                continue
            msgstr = re.search(r'^msgstr "(.*)"$', block, re.M)
            if not msgstr or not msgstr.group(1) or "#, fuzzy" in block or "msgid \"\"\n" in block:
                continue
            if "REVIEW:" not in block:
                missing.append(re.search(r'^msgid "(.*)"$', block, re.M).group(1)[:50])
        self.assertEqual(missing[:10], [], f"{len(missing)} Tetun entries without a REVIEW note")
