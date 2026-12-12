// Hearthwall - learn a word wall's word by hand, in Skyrim Special Edition.
// Copyright (C) 2026 evodube. GPL-3.0 (LICENSE.txt).
#include "Audio.h"

#include "Config.h"

// CommonLib targets Windows 7; XAudio2 2.8+ needs 8 or later in its header. The DLL is loaded by hand (see Init).
#pragma push_macro("_WIN32_WINNT")
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#include <xaudio2.h>
#pragma pop_macro("_WIN32_WINNT")

namespace Audio
{
	namespace
	{
		struct Clip
		{
			std::vector<std::uint8_t>  fmt;   // a WAVEFORMATEX (with cbSize) and what follows it
			std::vector<std::uint8_t>  data;  // the samples (PCM) or packets (xWMA)
			std::vector<UINT32>        dpds;  // xWMA: decoded bytes after each packet
			bool                       wma = false;
			const WAVEFORMATEX*        Format() const { return reinterpret_cast<const WAVEFORMATEX*>(fmt.data()); }
		};

		struct Voice
		{
			IXAudio2SourceVoice* sv = nullptr;
			std::string          loop;          // a loop's name ("" = a one-shot)
			Bus                  bus = Bus::Fx;
			float                vol = 0.0f, target = 0.0f, tcVol = 0.1f;
			float                rate = 1.0f, targetRate = 1.0f, tcRate = 0.08f;
			double               startAt = 0.0;  // not started before this (seconds on our clock)
			double               fadeAt = 0.0;   // a one-shot's length: fades from here
			bool                 started = false, stopping = false;
		};

		IXAudio2*               g_xa = nullptr;
		IXAudio2MasteringVoice* g_master = nullptr;
		bool                    g_tried = false, g_ok = false;
		std::recursive_mutex    g_mtx;
		std::unordered_map<std::string, Clip> g_clips;
		std::vector<Voice>      g_voices;
		std::atomic<bool>       g_thread{ false };

		double Now()
		{
			static const auto t0 = std::chrono::steady_clock::now();
			return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
		}

		float BusLevel(Bus a_bus)
		{
			const auto& c = Config::Get();
			if (!c.soundOn) {
				return 0.0f;
			}
			switch (a_bus) {
			case Bus::Ui:
				return c.master * c.menu;
			case Bus::Ambience:
				return c.master * c.ambienceVolume;
			case Bus::Voice:
				return c.master * c.voice;
			default:
				return c.master * c.effects;
			}
		}

		std::string Key(std::string a_path)
		{
			for (auto& c : a_path) {
				c = c == '/' ? '\\' : static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
			}
			return a_path;
		}

		// RIFF WAVE (PCM) or RIFF XWMA, maybe inside a .fuz (FUZE header, lip data, then the xWMA)
		bool Parse(const std::uint8_t* a_b, std::size_t a_n, Clip& a_out)
		{
			if (a_n >= 12 && std::memcmp(a_b, "FUZE", 4) == 0) {
				std::uint32_t lip = 0;
				std::memcpy(&lip, a_b + 8, 4);
				if (12ull + lip >= a_n) {
					return false;
				}
				a_b += 12 + lip;
				a_n -= 12 + lip;
			}
			if (a_n < 12 || std::memcmp(a_b, "RIFF", 4) != 0) {
				return false;
			}
			const bool wave = std::memcmp(a_b + 8, "WAVE", 4) == 0, xwma = std::memcmp(a_b + 8, "XWMA", 4) == 0;
			if (!wave && !xwma) {
				return false;
			}
			std::size_t p = 12;
			while (p + 8 <= a_n) {
				std::uint32_t len = 0;
				std::memcpy(&len, a_b + p + 4, 4);
				const std::size_t body = p + 8, have = (std::min<std::size_t>)(len, a_n - body);
				if (std::memcmp(a_b + p, "fmt ", 4) == 0 && have >= 16) {
					a_out.fmt.assign(a_b + body, a_b + body + have);
					if (a_out.fmt.size() < sizeof(WAVEFORMATEX)) {
						a_out.fmt.resize(sizeof(WAVEFORMATEX), 0);  // a 16-byte PCM fmt: cbSize = 0
					}
				} else if (std::memcmp(a_b + p, "dpds", 4) == 0) {
					a_out.dpds.resize(have / 4);
					std::memcpy(a_out.dpds.data(), a_b + body, a_out.dpds.size() * 4);
				} else if (std::memcmp(a_b + p, "data", 4) == 0) {
					a_out.data.assign(a_b + body, a_b + body + have);
				}
				p = body + len + (len & 1);
			}
			if (a_out.fmt.empty() || a_out.data.empty()) {
				return false;
			}
			const auto tag = a_out.Format()->wFormatTag;
			a_out.wma = tag == 0x0161 || tag == 0x0162;  // WAVE_FORMAT_WMAUDIO2 / WMAUDIO3
			if (a_out.wma) {
				return !a_out.dpds.empty();
			}
			return tag == WAVE_FORMAT_PCM || tag == WAVE_FORMAT_EXTENSIBLE || tag == 0x0003 /*IEEE float*/ || tag == 0x0002 /*MS ADPCM*/;
		}

		void Apply(Voice& a_v)
		{
			if (a_v.sv) {
				a_v.sv->SetVolume((std::max)(0.0f, a_v.vol) * BusLevel(a_v.bus));
				a_v.sv->SetFrequencyRatio(std::clamp(a_v.rate, 0.25f, 4.0f));
			}
		}

		bool Submit(Voice& a_v, const Clip& a_c, bool a_loop)
		{
			if (FAILED(g_xa->CreateSourceVoice(&a_v.sv, a_c.Format(), 0, 4.0f)) || !a_v.sv) {
				a_v.sv = nullptr;
				return false;
			}
			XAUDIO2_BUFFER buf{};
			buf.AudioBytes = static_cast<UINT32>(a_c.data.size());
			buf.pAudioData = a_c.data.data();
			buf.Flags = XAUDIO2_END_OF_STREAM;
			if (a_loop) {
				buf.LoopCount = XAUDIO2_LOOP_INFINITE;  // (xWMA: only the whole file loops, which is what this asks)
			}
			HRESULT hr;
			if (a_c.wma) {
				XAUDIO2_BUFFER_WMA wma{};
				wma.pDecodedPacketCumulativeBytes = a_c.dpds.data();
				wma.PacketCount = static_cast<UINT32>(a_c.dpds.size());
				hr = a_v.sv->SubmitSourceBuffer(&buf, &wma);
			} else {
				hr = a_v.sv->SubmitSourceBuffer(&buf);
			}
			if (FAILED(hr)) {
				a_v.sv->DestroyVoice();
				a_v.sv = nullptr;
				return false;
			}
			Apply(a_v);
			return true;
		}

		float Ease(float a_cur, float a_target, float a_tc, float a_dt)
		{
			if (a_tc <= 0.001f) {
				return a_target;
			}
			return a_target + (a_cur - a_target) * std::exp(-a_dt / a_tc);
		}

		// 60 times a second: start what's due, ease levels and pitches, fade out what's ending, free what's done
		void Tick()
		{
			double last = Now();
			while (g_thread) {
				std::this_thread::sleep_for(16ms);
				const double t = Now();
				const float  dt = static_cast<float>(t - last);
				last = t;
				std::lock_guard lk(g_mtx);
				for (auto& v : g_voices) {
					if (!v.sv) {
						continue;
					}
					if (!v.started) {
						if (t < v.startAt) {
							continue;
						}
						v.started = true;
						v.sv->Start(0);
					}
					if (!v.loop.empty() || v.stopping || v.fadeAt > 0.0) {
						if (v.fadeAt > 0.0 && t >= v.fadeAt && !v.stopping) {
							v.stopping = true;
							v.target = 0.0f;
							v.tcVol = 0.18f;
						}
						v.vol = Ease(v.vol, v.target, v.tcVol, dt);
					}
					v.rate = Ease(v.rate, v.targetRate, v.tcRate, dt);
					Apply(v);
					bool done = v.stopping && v.vol < 0.002f;
					if (!done && v.loop.empty()) {
						XAUDIO2_VOICE_STATE st{};
						v.sv->GetState(&st, XAUDIO2_VOICE_NOSAMPLESPLAYED);
						done = st.BuffersQueued == 0;
					}
					if (done) {
						v.sv->DestroyVoice();
						v.sv = nullptr;
					}
				}
				std::erase_if(g_voices, [](const Voice& v) { return !v.sv; });
			}
		}

		Voice* FindLoop(const std::string& a_name)
		{
			for (auto& v : g_voices) {
				if (v.sv && v.loop == a_name && !v.stopping) {
					return &v;
				}
			}
			return nullptr;
		}
	}

	bool Init()
	{
		std::lock_guard lk(g_mtx);
		if (g_tried) {
			return g_ok;
		}
		g_tried = true;
		::CoInitializeEx(nullptr, COINIT_MULTITHREADED);
		// XAudio2 2.9 ships with Windows 10 and 11 and plays xWMA (the shout lines); 2.8 (Windows 8) plays the rest
		using create_t = HRESULT(__stdcall*)(IXAudio2**, UINT32, UINT32);
		create_t create = nullptr;
		for (const char* dll : { "xaudio2_9.dll", "xaudio2_8.dll" }) {
			if (HMODULE h = ::LoadLibraryA(dll)) {
				create = reinterpret_cast<create_t>(::GetProcAddress(h, "XAudio2Create"));
				if (create) {
					spdlog::info("Sounds: using {}", dll);
					break;
				}
			}
		}
		if (!create || FAILED(create(&g_xa, 0, XAUDIO2_DEFAULT_PROCESSOR)) || !g_xa) {
			spdlog::warn("Sounds: XAudio2 couldn't start - the wall will be silent");
			return false;
		}
		if (FAILED(g_xa->CreateMasteringVoice(&g_master)) || !g_master) {
			spdlog::warn("Sounds: no audio device - the wall will be silent");
			return false;
		}
		g_ok = true;
		g_thread = true;
		std::thread(Tick).detach();
		return true;
	}

	bool Load(const std::string& a_path)
	{
		const auto key = Key(a_path);
		{
			std::lock_guard lk(g_mtx);
			if (g_clips.contains(key)) {
				return true;
			}
		}
		RE::BSResourceNiBinaryStream st(key.c_str());
		if (!st.good() || !st.stream) {
			spdlog::info("Sounds: the game has no {}", key);
			return false;
		}
		const std::uint32_t       total = st.stream->totalSize;
		std::vector<std::uint8_t> b(total);
		if (total == 0 || !st.read(b.data(), total)) {
			spdlog::warn("Sounds: couldn't read {} ({} bytes)", key, total);
			return false;
		}
		Clip c;
		if (!Parse(b.data(), b.size(), c)) {
			spdlog::warn("Sounds: {} isn't a sound we can play", key);
			return false;
		}
		std::lock_guard lk(g_mtx);
		g_clips.emplace(key, std::move(c));
		return true;
	}

	bool Loaded(const std::string& a_path)
	{
		std::lock_guard lk(g_mtx);
		return g_clips.contains(Key(a_path));
	}

	void Play(const std::string& a_path, float a_volume, Bus a_bus, float a_rate, float a_delay, float a_length)
	{
		std::lock_guard lk(g_mtx);
		if (!g_ok) {
			return;
		}
		const auto it = g_clips.find(Key(a_path));
		if (it == g_clips.end()) {
			return;
		}
		Voice v;
		v.bus = a_bus;
		v.vol = v.target = a_volume;
		v.rate = v.targetRate = a_rate;
		v.startAt = Now() + (std::max)(0.0f, a_delay);
		v.fadeAt = a_length > 0.0f ? v.startAt + a_length : 0.0;
		if (Submit(v, it->second, false)) {
			g_voices.push_back(v);
		}
	}

	void LoopStart(const std::string& a_name, const std::string& a_path, float a_volume, Bus a_bus, float a_rate, float a_tc)
	{
		std::lock_guard lk(g_mtx);
		if (!g_ok) {
			return;
		}
		LoopStop(a_name, 0.15f);
		const auto it = g_clips.find(Key(a_path));
		if (it == g_clips.end()) {
			return;
		}
		Voice v;
		v.loop = a_name;
		v.bus = a_bus;
		v.vol = 0.0f;
		v.target = a_volume;
		v.tcVol = a_tc;
		v.rate = v.targetRate = a_rate;
		v.startAt = Now();
		if (Submit(v, it->second, true)) {
			g_voices.push_back(v);
		}
	}

	void LoopLevel(const std::string& a_name, float a_volume, float a_tc)
	{
		std::lock_guard lk(g_mtx);
		if (auto* v = FindLoop(a_name)) {
			v->target = (std::max)(0.0f, a_volume);
			v->tcVol = a_tc;
		}
	}

	void LoopRate(const std::string& a_name, float a_rate, float a_tc)
	{
		std::lock_guard lk(g_mtx);
		if (auto* v = FindLoop(a_name)) {
			v->targetRate = a_rate;
			v->tcRate = a_tc;
		}
	}

	void LoopStop(const std::string& a_name, float a_tc)
	{
		std::lock_guard lk(g_mtx);
		for (auto& v : g_voices) {
			if (v.sv && v.loop == a_name && !v.stopping) {
				v.stopping = true;
				v.target = 0.0f;
				v.tcVol = (std::max)(0.01f, a_tc);
			}
		}
	}

	void StopAll(float a_tc)
	{
		std::lock_guard lk(g_mtx);
		for (auto& v : g_voices) {
			if (v.sv && !v.stopping) {
				v.stopping = true;
				v.target = 0.0f;
				v.tcVol = (std::max)(0.01f, a_tc);
				if (!v.started) {
					v.vol = 0.0f;  // never heard
				}
			}
		}
	}
}
