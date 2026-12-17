"""Tests for independently configured database connections."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from validation_tools import connection


class ConnectionTests(unittest.TestCase):
    def test_source_engine_uses_autocommit_for_preflight(self):
        created = {}
        fake_sqlalchemy = SimpleNamespace(
            engine=SimpleNamespace(
                URL=SimpleNamespace(create=lambda **kwargs: kwargs)
            ),
            create_engine=lambda url, **kwargs: created.update(
                url=url, options=kwargs
            ),
        )
        fake_config = SimpleNamespace(User="user", Password="secret", Server="host")

        with patch.object(
            connection, "require_sqlalchemy", return_value=fake_sqlalchemy
        ), patch.object(
            connection, "_load_motools", return_value=(None, fake_config)
        ):
            connection.connect_source_engine()

        self.assertEqual(created["url"]["database"], connection.SOURCE_DATABASE)
        self.assertEqual(
            created["options"]["isolation_level"],
            "AUTOCOMMIT",
        )


if __name__ == "__main__":
    unittest.main()
