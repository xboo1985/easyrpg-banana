/*
 * banana-ui client for the EasyRPG dual-screen shared memory channel.
 * Zero-decoration blit of the genuine RPG Maker menu frame onto the second panel.
 */
#ifndef EP_BANANA_DUALSCREEN_SHM_H
#define EP_BANANA_DUALSCREEN_SHM_H

#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

namespace bananads {

constexpr int W = 320;
constexpr int H = 240;
constexpr size_t HEADER = 64;
constexpr size_t FRAME_BYTES = static_cast<size_t>(W) * H * 4;
constexpr size_t SIZE = HEADER + FRAME_BYTES * 2;
// Menu SHM carries an extra 320x16 RGBA info strip (map name / steps / play
// time rendered by the core) appended after the frames. Header pad fields:
constexpr int INFO_W = 320;
constexpr int INFO_H = 16;
constexpr size_t INFO_BYTES = static_cast<size_t>(INFO_W) * INFO_H * 4;
constexpr size_t MENU_SIZE = SIZE + INFO_BYTES;
constexpr size_t PAD_INFO_SEQ = 40;    // uint32, bumped when strip changed
constexpr size_t PAD_SCENE_TYPE = 44;  // uint32, active Scene type

struct Header {
	uint32_t magic;
	uint32_t version;
	uint32_t seq;
	uint32_t state;
	uint32_t frame_index;
	uint32_t cmd_seq_write;
	uint32_t cmd_seq_ack;
	int16_t touch_x;
	int16_t touch_y;
	uint8_t touch_type;
	uint8_t flags;
	uint8_t pad[30];
};

class Shm {
public:
	static Shm& Instance() {
		static Shm inst("/dev/shm/easyrpg-menu", MENU_SIZE);
		return inst;
	}
	static Shm& TopInstance() {
		static Shm inst("/dev/shm/easyrpg-top", SIZE);
		return inst;
	}
	explicit Shm(const char* path, size_t size = SIZE) : path_(path), size_(size) {}

	bool Ready() {
		EnsureOpen();
		return fd_ >= 0 && map_ != nullptr && hdr_ != nullptr &&
			hdr_->magic == 0x45524453u && hdr_->version == 1;
	}
	uint32_t Seq() const {
		return __atomic_load_n(&hdr_->seq, __ATOMIC_ACQUIRE);
	}
	uint32_t State() const {
		return hdr_->state;
	}
	uint32_t InfoSeq() const {
		uint32_t v = 0;
		if (hdr_) {
			std::memcpy(&v, reinterpret_cast<const uint8_t*>(hdr_) + PAD_INFO_SEQ, 4);
		}
		return v;
	}
	const uint8_t* Info() const {
		return reinterpret_cast<const uint8_t*>(hdr_) + HEADER + FRAME_BYTES * 2;
	}

	void Blit(uint32_t* dst, int dw, int dh) {
		if (!Ready() || !dst || dw <= 0 || dh <= 0) return;
		uint32_t seq = Seq();
		if (!seq) return;
		const uint8_t* frame = pixels_ + static_cast<size_t>(seq & 1u) * FRAME_BYTES;
		// Fill the whole bottom panel at the model's native resolution:
		// RG DS 640x480 = exact 2x, RG DS Plus 1024x768 = 3.2x (both 4:3).
		// Nearest-neighbour keeps the RPG Maker menu pixels sharp; no black margin.
		for (int y = 0; y < dh; ++y) {
			const uint8_t* row = frame + static_cast<size_t>(y * H / dh) * W * 4;
			uint32_t* drow = dst + static_cast<size_t>(y) * dw;
			for (int x = 0; x < dw; ++x) {
				uint32_t p = 0;
				std::memcpy(&p, row + static_cast<size_t>(x * W / dw) * 4, 4);
				drow[x] = 0xff000000u | p;
			}
		}
	}

	// Nearest-neighbour blit of the current frame into a sub-rectangle of the
	// destination panel. Used by the BananaOS-style shell to place the live
	// RPG Maker menu inside the bottom-screen card without touching the core.
	void BlitInto(uint32_t* dst, int dw, int dh, int x, int y, int w, int h) {
		if (!Ready() || !dst || dw <= 0 || dh <= 0 || w <= 0 || h <= 0) return;
		uint32_t seq = Seq();
		if (!seq) return;
		const uint8_t* frame = pixels_ + static_cast<size_t>(seq & 1u) * FRAME_BYTES;
		for (int ry = 0; ry < h; ++ry) {
			int dy = y + ry;
			if (dy < 0 || dy >= dh) continue;
			const uint8_t* row = frame + static_cast<size_t>(ry * H / h) * W * 4;
			uint32_t* drow = dst + static_cast<size_t>(dy) * dw;
			for (int rx = 0; rx < w; ++rx) {
				int dx = x + rx;
				if (dx < 0 || dx >= dw) continue;
				uint32_t p = 0;
				std::memcpy(&p, row + static_cast<size_t>(rx * W / w) * 4, 4);
				drow[dx] = 0xff000000u | p;
			}
		}
	}

	void Touch(int sx, int sy, int dw, int dh, uint8_t type) {
		if (!Ready() || dw <= 0 || dh <= 0) return;
		hdr_->touch_x = static_cast<int16_t>(sx * W / dw);
		hdr_->touch_y = static_cast<int16_t>(sy * H / dh);
		hdr_->touch_type = type;
		__atomic_fetch_add(&hdr_->cmd_seq_write, 1u, __ATOMIC_RELEASE);
	}

private:
	void EnsureOpen() {
		struct stat cur{}, held{};
		if (::stat(path_, &cur) != 0) {
			Close();
			return;
		}
		if (fd_ >= 0 && ::fstat(fd_, &held) == 0 &&
			held.st_dev == cur.st_dev && held.st_ino == cur.st_ino) {
			return;
		}
		Close();
		fd_ = ::open(path_, O_RDWR, 0);
		if (fd_ < 0) return;
		void* p = ::mmap(nullptr, size_, PROT_READ | PROT_WRITE, MAP_SHARED, fd_, 0);
		if (p == MAP_FAILED) {
			::close(fd_);
			fd_ = -1;
			return;
		}
		map_ = p;
		hdr_ = static_cast<Header*>(p);
		pixels_ = static_cast<uint8_t*>(p) + HEADER;
	}
	void Close() {
		if (map_) { ::munmap(map_, size_); map_ = nullptr; }
		if (fd_ >= 0) { ::close(fd_); fd_ = -1; }
		hdr_ = nullptr;
		pixels_ = nullptr;
	}
	~Shm() { Close(); }
	Shm() = default;
	Shm(const Shm&) = delete;
	Shm& operator=(const Shm&) = delete;

	const char* path_ = nullptr;
	size_t size_ = SIZE;
	int fd_ = -1;
	void* map_ = nullptr;
	Header* hdr_ = nullptr;
	uint8_t* pixels_ = nullptr;
};

}  // namespace bananads

#endif
