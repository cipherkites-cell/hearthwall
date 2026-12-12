// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#pragma once

// The player's own recording of a shout word: the line the game plays when you shout it (VoicePowers, or DLC2Init for
// Dragonborn's shouts), in your character's voice: sound\voice\<plugin>\<voice type>\<line>.fuz, from the game's own
// Skyrim - Voices_en0.bsa (or a voice mod's loose files).
namespace Voice
{
	struct Word
	{
		RE::TESShout* shout = nullptr;
		int           index = -1;  // 0, 1, 2: the shout's first, second or third word
	};

	// Main thread. The shout a word belongs to (any plugin's).
	Word FindShout(RE::TESWordOfPower* a_word);
	// Main thread. The .fuz path for the player's voice, or "" when the shout isn't one the game voices (a mod's).
	std::string PathFor(const Word& a_word);
}
