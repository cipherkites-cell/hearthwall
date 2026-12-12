// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#pragma once

// The wall's sounds through our own XAudio2 voices: they keep playing while the wall's page holds the game paused.
// Every sound is one of the game's own files, read from its archives by path (sound\fx\...wav, and the player's shout
// lines, sound\voice\...fuz, whose xWMA XAudio2 2.9 plays as it is). Nothing of Bethesda's ships with Hearthwall.
namespace Audio
{
	enum class Bus
	{
		Fx,
		Ui,
		Ambience,
		Voice
	};

	bool Init();
	// Main thread: read a file in (once). False if the game has no such file or it isn't a format we play.
	bool Load(const std::string& a_path);
	bool Loaded(const std::string& a_path);

	// Any thread (only files already loaded play).
	// a_delay: seconds before it starts; a_length: seconds it plays before fading out (0 = to its end)
	void Play(const std::string& a_path, float a_volume, Bus a_bus, float a_rate = 1.0f, float a_delay = 0.0f, float a_length = 0.0f);
	// a named loop: started (fading in over about a_tc seconds), its level and pitch eased, stopped (fading out)
	void LoopStart(const std::string& a_name, const std::string& a_path, float a_volume, Bus a_bus, float a_rate, float a_tc);
	void LoopLevel(const std::string& a_name, float a_volume, float a_tc);
	void LoopRate(const std::string& a_name, float a_rate, float a_tc);
	void LoopStop(const std::string& a_name, float a_tc);
	void StopAll(float a_tc = 0.25f);
}
