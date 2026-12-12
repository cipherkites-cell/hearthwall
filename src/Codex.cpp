// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#include "Codex.h"

#include "Walls.h"

namespace Codex
{
	namespace
	{
		constexpr std::uint32_t kID = 'HWAL';
		constexpr std::uint32_t kCodex = 'CODX';  // the codex JSON
		constexpr std::uint32_t kHeld = 'HELD';   // triggers whose word was held at the save (let go on load)

		std::mutex  g_mtx;
		std::string g_codex = "[]";

		void OnSave(SKSE::SerializationInterface* a_s)
		{
			std::string codex = Get();
			if (a_s->OpenRecord(kCodex, 1)) {
				const auto n = static_cast<std::uint32_t>(codex.size());
				a_s->WriteRecordData(&n, sizeof(n));
				a_s->WriteRecordData(codex.data(), n);
			}
			const auto held = Walls::HeldTriggers();
			if (a_s->OpenRecord(kHeld, 1)) {
				const auto n = static_cast<std::uint32_t>(held.size());
				a_s->WriteRecordData(&n, sizeof(n));
				for (const auto id : held) {
					a_s->WriteRecordData(&id, sizeof(id));
				}
			}
		}

		void OnLoad(SKSE::SerializationInterface* a_s)
		{
			std::uint32_t type = 0, version = 0, length = 0;
			std::vector<RE::FormID> held;
			while (a_s->GetNextRecordInfo(type, version, length)) {
				if (type == kCodex && version == 1) {
					std::uint32_t n = 0;
					if (a_s->ReadRecordData(&n, sizeof(n)) == sizeof(n) && n <= length) {
						std::string s(n, '\0');
						if (a_s->ReadRecordData(s.data(), n) == n) {
							Set(std::move(s));
						}
					}
				} else if (type == kHeld && version == 1) {
					std::uint32_t n = 0;
					a_s->ReadRecordData(&n, sizeof(n));
					for (std::uint32_t i = 0; i < n && i < 64; ++i) {
						RE::FormID id = 0, now = 0;
						if (a_s->ReadRecordData(&id, sizeof(id)) == sizeof(id) && a_s->ResolveFormID(id, now)) {
							held.push_back(now);
						}
					}
				}
			}
			spdlog::info("Save loaded: {} bytes of codex", Get().size());
			Walls::FixAfterLoad(std::move(held));
		}

		void OnRevert(SKSE::SerializationInterface*)
		{
			Set("[]");
			Walls::Revert();
		}
	}

	void Register()
	{
		auto* s = SKSE::GetSerializationInterface();
		s->SetUniqueID(kID);
		s->SetSaveCallback(OnSave);
		s->SetLoadCallback(OnLoad);
		s->SetRevertCallback(OnRevert);
	}

	std::string Get()
	{
		std::lock_guard lk(g_mtx);
		return g_codex;
	}

	void Set(std::string a_json)
	{
		std::lock_guard lk(g_mtx);
		g_codex = a_json.empty() ? "[]" : std::move(a_json);
	}
}
