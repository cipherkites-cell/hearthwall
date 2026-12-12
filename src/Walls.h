// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#pragma once

// The word walls around the player. A wall teaches through its trigger's script (WordWallTriggerScript and the DLC
// copies): once you're inside its learning radius and look at the word, it learns it for you. Hearthwall gets there just
// before: when you come within reach of a wall's word it holds the word (sets the script's wordLearned, which stops the
// script's own loop), shows "read the wall", and opens the wall's page on Activate. If you read it, it does what the
// script would have done (the flash, the wall's "Learned" animation, Game.TeachWord, the shout's global, the quest
// stage); if you walk away, it lets go and the wall is as it was. A save made while a word is held saves it let go.
namespace Walls
{
	void Startup();  // kDataLoaded: the watcher, the Activate and menu listeners

	void OnPage(const nlohmann::json& a_msg);  // game thread: the wall page's sounds, codex and "learned"
	void OnClosed();                           // game thread: the page has let go of the game

	void OnSaveGame();    // kSaveGame (before the game writes): held words are let go in the save
	void OnGameLoaded();  // kPostLoadGame, kNewGame

	// the co-save (Codex.cpp)
	std::vector<RE::FormID> HeldTriggers();
	void                    FixAfterLoad(std::vector<RE::FormID> a_triggers);
	void                    Revert();
}
