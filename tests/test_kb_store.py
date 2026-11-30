# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge-base half of the store (TASK-039, ADR-0023 What is stored)."""

import pytest

from src.dailyscout.store.base import ArticleStore


class _ThirdPartyStore(ArticleStore):
    def open(self, config):
        pass

    def has_delivered(self, link):
        return False

    def record_delivery(self, articles):
        pass

    def delivered_between(self, start, end):
        return []

    def prune(self, older_than):
        return 0

    def close(self):
        pass


class TestThirdPartyStores:
    def test_a_store_without_kb_support_still_constructs(self) -> None:
        _ThirdPartyStore()

    @pytest.mark.parametrize(
        "call",
        [
            lambda s: s.kb_pending(1),
            lambda s: s.kb_pending_count(),
            lambda s: s.kb_record_build("t", [], []),
            lambda s: s.kb_snapshot(),
        ],
    )
    def test_kb_methods_raise_naming_the_store(self, call) -> None:
        with pytest.raises(NotImplementedError, match="_ThirdPartyStore does not support"):
            call(_ThirdPartyStore())
