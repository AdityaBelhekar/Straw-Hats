"""Tests for the v0.2 Helm config schema (helm.yaml)."""
from __future__ import annotations

import yaml

from straw_hats.config.settings import (
    CaptainConfig,
    CouncilConfig,
    ProviderConfig,
    StrawHatsSettings,
    save_config,
)


class TestDefaults:
    def test_v2_top_level_defaults(self) -> None:
        s = StrawHatsSettings()
        assert s.version == "0.2"
        assert s.theme == "skeleton"

    def test_new_blocks_present(self) -> None:
        s = StrawHatsSettings()
        # Council + cost defaults mirror SHIP_PRD_V2 §8.7 / §10.4
        assert s.council.top_n == 4
        assert s.council.vote_weighting == "capability"
        assert s.council.max_cost_per_council == 2.00
        assert s.cost.per_council_cap == 2.00
        assert s.memory.council_memory is True
        assert s.security.encrypted_keystore is True
        assert s.execution.backend == "local"


class TestCaptainResolution:
    def test_pinned_captain_wins(self) -> None:
        s = StrawHatsSettings(
            captain=CaptainConfig(mode="pinned", pinned="claude-opus-4-8")
        )
        assert s.resolved_captain_model == "claude-opus-4-8"

    def test_falls_back_to_crew_default(self) -> None:
        s = StrawHatsSettings()  # crew.captain_model default
        assert s.resolved_captain_model == "gpt-4o-mini"

    def test_falls_back_to_first_provider_model(self) -> None:
        s = StrawHatsSettings(providers=[])
        s.crew.captain_model = ""
        s.providers = [ProviderConfig(name="p", models=["m-1", "m-2"])]
        assert s.resolved_captain_model == "m-1"

    def test_none_when_no_model_configured(self) -> None:
        s = StrawHatsSettings(providers=[])
        s.crew.captain_model = ""
        assert s.resolved_captain_model is None


class TestSaveLoad:
    def test_save_roundtrip(self, tmp_path) -> None:
        s = StrawHatsSettings(
            providers=[ProviderConfig(name="anthropic", models=["claude-opus-4-8"])],
            council=CouncilConfig(top_n=6, debate_rounds=2),
        )
        target = tmp_path / "helm.yaml"
        save_config(s, target)

        data = yaml.safe_load(target.read_text(encoding="utf-8"))
        assert data["version"] == "0.2"
        assert data["council"]["top_n"] == 6

        reloaded = StrawHatsSettings(**data)
        assert reloaded.council.top_n == 6
        assert reloaded.council.debate_rounds == 2
        assert reloaded.providers[0].name == "anthropic"

    def test_save_excludes_base_dir(self, tmp_path) -> None:
        target = tmp_path / "helm.yaml"
        save_config(StrawHatsSettings(), target)
        data = yaml.safe_load(target.read_text(encoding="utf-8"))
        assert "base_dir" not in data
