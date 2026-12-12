// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#pragma once

// The runes your character has read, kept in the save's SKSE co-save: the wall page's codex ([[rune, level], ...] as
// JSON). Runes read once are filled in on the next wall.
namespace Codex
{
	void        Register();  // plugin load: the co-save callbacks
	std::string Get();       // "[]" when none
	void        Set(std::string a_json);
}
