// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#pragma once

// Two pages drawn by Magelight UI (an SKSE plugin, required): the wall itself (Data\Magelight\Hearthwall\views\wall,
// the same page as the browser preview, built from preview\wordwall.html), held open with the game paused, and the small
// "read the wall" prompt (views\prompt), a click-through HUD view. Without Magelight, word walls teach as the game does.
namespace WebUi
{
	void Startup();    // kDataLoaded
	bool Available();  // Magelight is there and the wall page was made
	bool IsOpen();     // open, or opening

	// Main thread. a_start: the hwStart payload ({wall, codex, opts}).
	bool Open(std::string a_start);
	void Close();

	// Main thread. The prompt: shown with this JSON ({key, text, sub}), or hidden.
	void Prompt(bool a_show, const std::string& a_json = {});
	void Tick();  // main thread, ~10 times a second: finishes the prompt's fade
}
