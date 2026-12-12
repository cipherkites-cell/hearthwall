// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#include "Voice.h"

namespace Voice
{
	namespace
	{
		struct Line
		{
			const char*   shoutPlugin;
			std::uint32_t shoutID;  // local form ID in that plugin
			const char*   folder;   // sound\voice\<folder>\...
			const char*   prefix;   // the dialogue quest's line prefix
			const char*   topics[3];
			std::uint32_t infos[3];
		};

		// the 27 shouts with a word wall or a teacher: each word's INFO record in the shout topics (read from the masters
		// by tools/esmshouts.py: which line a voice type gets is the same file name in every voice type's folder)
		constexpr Line kLines[] = {
#include "VoiceTable.inl"
		};

		// the voice types a player character can have (the VoicesPlayer form list): two voices per group of races
		constexpr std::string_view kPlayerVoices[] = { "maleeventoned", "maleelfhaughty", "maleorc", "maleargonian", "malekhajiit", "femaleeventoned",
			"femaleelfhaughty", "femaleorc", "femaleargonian", "femalekhajiit" };

		std::string Lower(std::string a_s)
		{
			for (auto& c : a_s) {
				c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
			}
			return a_s;
		}

		bool Exists(const std::string& a_path)
		{
			RE::BSResourceNiBinaryStream st(a_path.c_str());
			return st.good() && st.stream && st.stream->totalSize > 0;
		}

		std::string PlayerVoiceFolder(bool& a_female)
		{
			auto* player = RE::PlayerCharacter::GetSingleton();
			auto* npc = player ? player->GetActorBase() : nullptr;
			a_female = npc && npc->IsFemale();
			RE::BGSVoiceType* vt = npc ? npc->voiceType : nullptr;
			if (!vt) {
				if (auto* race = player ? player->GetRace() : nullptr) {
					vt = race->defaultVoiceTypes[a_female ? RE::SEXES::kFemale : RE::SEXES::kMale];
				}
			}
			std::string id = vt ? Lower(vt->formEditorID.c_str()) : std::string();
			// a vampire race, or a custom race, may name its own voice: the shout lines only exist for the player voices
			if (std::find(std::begin(kPlayerVoices), std::end(kPlayerVoices), id) == std::end(kPlayerVoices)) {
				spdlog::info("Voice: '{}' isn't a player voice: using {}", id, a_female ? "femaleeventoned" : "maleeventoned");
				id = a_female ? "femaleeventoned" : "maleeventoned";
			}
			return id;
		}
	}

	Word FindShout(RE::TESWordOfPower* a_word)
	{
		Word w;
		auto* dh = RE::TESDataHandler::GetSingleton();
		if (!a_word || !dh) {
			return w;
		}
		for (auto* shout : dh->GetFormArray<RE::TESShout>()) {
			if (!shout) {
				continue;
			}
			for (int i = 0; i < 3; ++i) {
				if (shout->variations[i].word == a_word) {
					w.shout = shout;
					w.index = i;
					// a shout with a full name beats one without (a mod's copy for an NPC, say)
					const char* name = shout->GetName();
					if (name && *name) {
						return w;
					}
				}
			}
		}
		return w;
	}

	std::string PathFor(const Word& a_word)
	{
		if (!a_word.shout || a_word.index < 0 || a_word.index > 2) {
			return {};
		}
		const auto* file = a_word.shout->GetFile(0);
		if (!file) {
			return {};
		}
		const std::string plugin = Lower(std::string(file->GetFilename()));
		const auto        local = a_word.shout->GetLocalFormID();
		const Line*       line = nullptr;
		for (const auto& l : kLines) {
			if (l.shoutID == local && Lower(l.shoutPlugin) == plugin) {
				line = &l;
				break;
			}
		}
		if (!line) {
			spdlog::info("Voice: {} ({} {:06X}) isn't one of the game's voiced shouts", a_word.shout->GetName(), plugin, local);
			return {};
		}
		bool       female = false;
		const auto folder = PlayerVoiceFolder(female);
		auto       path = [&](const std::string& a_voice) {
            return fmt::format("sound\\voice\\{}\\{}\\{}_{}_{:08x}_1.fuz", line->folder, a_voice, line->prefix, line->topics[a_word.index],
                line->infos[a_word.index]);
		};
		std::string p = path(folder);
		if (!Exists(p)) {
			const std::string fallback = female ? "femaleeventoned" : "maleeventoned";
			spdlog::info("Voice: the game has no {} - trying {}", p, fallback);
			p = path(fallback);
			if (!Exists(p)) {
				spdlog::info("Voice: no {} either: the word won't be shouted", p);
				return {};
			}
		}
		return p;
	}
}
