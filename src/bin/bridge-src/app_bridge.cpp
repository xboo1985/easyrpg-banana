/*
 * EasyRPG BananaOS app-side dual-screen bridge.
 *
 * Pure app component: no /usr/bin/banana-ui patch, no system partition change.
 * - Takes DRM master on /dev/dri/card0 after the menu lets go and owns BOTH
 *   panels directly with dumb framebuffers + SetCrtc (no DRM lease).
 * - Top panel (DSI-2) shows /dev/shm/easyrpg-top (gameplay frame);
 *   bottom panel (DSI-1) shows /dev/shm/easyrpg-menu (genuine RPG Maker menu),
 *   both scaled to the panel's native resolution.
 * - Starts RetroArch with video_driver="null" so the emulator never touches
 *   /dev/dri/card0: no concurrent GBM/DRM swaps, no lease dependency.
 * - Reads GT911 evdev touch (shared, no EVIOCGRAB) and writes back into the
 *   SHM touch protocol consumed by the EasyRPG core.
 *
 * Build: aarch64-linux-gnu-g++ -O2 -std=c++17 ds_bridge.cpp -ldrm
 */
#include "appds_shm.h"

#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>

#include <dirent.h>
#include <fcntl.h>
#include <linux/input.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include <xf86drm.h>
#include <xf86drmMode.h>
#include <drm_fourcc.h>

namespace {

// App UI bridge: no core SHM dependency.

struct Panel {
	uint32_t conn = 0;
	uint32_t crtc = 0;
	uint32_t plane = 0;
	uint32_t crtc_idx = 0;
	drmModeModeInfo mode{};
	uint32_t w = 0;
	uint32_t h = 0;
	uint32_t saved_fb = 0;
};

struct Dumb {
	uint32_t fb = 0;
	uint32_t handle = 0;
	uint32_t pitch = 0;
	uint64_t size = 0;
	uint8_t* map = nullptr;
};

static volatile sig_atomic_t g_stop = 0;
static void on_sig(int) { g_stop = 1; }

static uint64_t now_ms() {
	struct timespec ts{};
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return static_cast<uint64_t>(ts.tv_sec) * 1000 + ts.tv_nsec / 1000000;
}

static uint32_t primary_plane(int fd, int crtc_id, int crtc_index) {
	drmModePlaneResPtr res = drmModeGetPlaneResources(fd);
	if (!res) return 0;
	uint32_t exact = 0, free_match = 0;
	for (uint32_t i = 0; i < res->count_planes; ++i) {
		drmModePlanePtr p = drmModeGetPlane(fd, res->planes[i]);
		if (!p) continue;
		std::fprintf(stderr, "app_bridge: plane %u crtc=%u possible=0x%x\n",
			p->plane_id, p->crtc_id, p->possible_crtcs);
		if (p->crtc_id == static_cast<uint32_t>(crtc_id)) exact = p->plane_id;
		else if (p->crtc_id == 0 && (p->possible_crtcs & (1u << crtc_index))) {
			if (!free_match) free_match = p->plane_id;
		}
		drmModeFreePlane(p);
	}
	drmModeFreePlaneResources(res);
	return exact ? exact : free_match;
}

static uint32_t sysfs_connector_id(int n) {
	char path[160];
	std::snprintf(path, sizeof path, "/sys/class/drm/card0-DSI-%d/connector_id", n);
	FILE* f = std::fopen(path, "r");
	if (!f) return 0;
	unsigned int id = 0;
	if (std::fscanf(f, "%u", &id) != 1) id = 0;
	std::fclose(f);
	return id;
}

static bool find_panels(int fd, Panel& top, Panel& bottom) {
	const uint32_t top_id = sysfs_connector_id(2);
	const uint32_t bottom_id = sysfs_connector_id(1);
	if (!top_id || !bottom_id) {
		std::fprintf(stderr, "app_bridge: cannot read DSI connector ids from sysfs\n");
		return false;
	}
	drmModeResPtr res = drmModeGetResources(fd);
	if (!res) {
		std::fprintf(stderr, "app_bridge: drmModeGetResources: %s\n", std::strerror(errno));
		return false;
	}
	for (int i = 0; i < res->count_connectors; ++i) {
		drmModeConnectorPtr c = drmModeGetConnector(fd, res->connectors[i]);
		if (!c) continue;
		const int which = (c->connector_id == top_id) ? 2 : (c->connector_id == bottom_id) ? 1 : 0;
		if (c->connection == DRM_MODE_CONNECTED && c->count_modes > 0 && which > 0) {
			drmModeEncoderPtr enc = drmModeGetEncoder(fd, c->encoder_id);
			uint32_t crtc_id = enc ? enc->crtc_id : 0;
			if (enc) drmModeFreeEncoder(enc);
			if (!crtc_id) {
				for (int k = 0; k < c->count_encoders && !crtc_id; ++k) {
					drmModeEncoderPtr e = drmModeGetEncoder(fd, c->encoders[k]);
					if (e) {
						crtc_id = e->crtc_id;
						drmModeFreeEncoder(e);
					}
				}
			}
			int crtc_idx = -1;
			for (int k = 0; k < res->count_crtcs; ++k) {
				if (res->crtcs[k] == crtc_id) { crtc_idx = k; break; }
			}
			if (crtc_id && crtc_idx >= 0) {
				Panel& p = (which == 2) ? top : bottom;
				p.conn = c->connector_id;
				p.crtc = crtc_id;
				p.crtc_idx = static_cast<uint32_t>(crtc_idx);
				p.mode = c->modes[0];
				p.w = p.mode.hdisplay;
				p.h = p.mode.vdisplay;
				p.plane = primary_plane(fd, p.crtc, crtc_idx);
				drmModeCrtcPtr cur = drmModeGetCrtc(fd, crtc_id);
				if (cur) { p.saved_fb = cur->buffer_id; drmModeFreeCrtc(cur); }
			}
		}
		drmModeFreeConnector(c);
	}
	drmModeFreeResources(res);
	if (!top.conn || !bottom.conn || !top.plane || !bottom.plane) {
		std::fprintf(stderr, "app_bridge: panels not found (top=%u/%u bottom=%u/%u)\n",
			top.conn, top.plane, bottom.conn, bottom.plane);
		return false;
	}
	std::fprintf(stderr, "app_bridge: top DSI-2 %ux%u conn=%u crtc=%u plane=%u; bottom DSI-1 %ux%u conn=%u crtc=%u plane=%u\n",
		top.w, top.h, top.conn, top.crtc, top.plane,
		bottom.w, bottom.h, bottom.conn, bottom.crtc, bottom.plane);
	return true;
}

static bool make_dumb(int fd, uint32_t w, uint32_t h, Dumb& d) {
	d = Dumb{};
	drm_mode_create_dumb creq{};
	creq.width = w;
	creq.height = h;
	creq.bpp = 32;
	if (drmIoctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &creq) < 0) {
		std::fprintf(stderr, "app_bridge: CREATE_DUMB: %s\n", std::strerror(errno));
		return false;
	}
	d.handle = creq.handle;
	d.pitch = creq.pitch;
	d.size = creq.size;
	uint32_t handles[4] = { creq.handle, 0, 0, 0 };
	uint32_t pitches[4] = { creq.pitch, 0, 0, 0 };
	uint32_t offsets[4] = { 0, 0, 0, 0 };
	if (drmModeAddFB2(fd, w, h, DRM_FORMAT_XRGB8888, handles, pitches, offsets, &d.fb, 0) < 0) {
		std::fprintf(stderr, "app_bridge: AddFB2: %s\n", std::strerror(errno));
		drm_mode_destroy_dumb dreq{}; dreq.handle = d.handle;
		drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &dreq);
		d.handle = 0;
		return false;
	}
	drm_mode_map_dumb mreq{};
	mreq.handle = d.handle;
	if (drmIoctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &mreq) < 0) {
		std::fprintf(stderr, "app_bridge: MAP_DUMB: %s\n", std::strerror(errno));
		return false;
	}
	void* p = mmap(nullptr, d.size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, mreq.offset);
	if (p == MAP_FAILED) {
		std::fprintf(stderr, "app_bridge: mmap dumb: %s\n", std::strerror(errno));
		return false;
	}
	d.map = static_cast<uint8_t*>(p);
	return true;
}

static void free_dumb(int fd, Dumb& d) {
	if (d.map) { munmap(d.map, d.size); d.map = nullptr; }
	if (d.fb) { drmModeRmFB(fd, d.fb); d.fb = 0; }
	if (d.handle) {
		drm_mode_destroy_dumb req{}; req.handle = d.handle;
		drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &req);
		d.handle = 0;
	}
}

static int open_touch() {
	DIR* dir = opendir("/sys/class/input");
	if (!dir) return -1;
	struct dirent* de = nullptr;
	while ((de = readdir(dir)) != nullptr) {
		if (std::strncmp(de->d_name, "event", 5) != 0) continue;
		char path[256];
		std::snprintf(path, sizeof path, "/sys/class/input/%s/device/name", de->d_name);
		FILE* f = std::fopen(path, "r");
		if (!f) continue;
		char name[128]{};
		if (!std::fgets(name, sizeof name, f)) { std::fclose(f); continue; }
		std::fclose(f);
		std::string nm(name);
		if (nm.find("Goodix") != std::string::npos || nm.find("touchscreen") != std::string::npos ||
			nm.find("TouchScreen") != std::string::npos) {
			std::snprintf(path, sizeof path, "/dev/input/%s", de->d_name);
			int fd = ::open(path, O_RDONLY | O_NONBLOCK);
			if (fd >= 0) {
				std::fprintf(stderr, "app_bridge: touch %s (%s)\n", path, nm.c_str());
				closedir(dir);
				return fd;
			}
		}
	}
	closedir(dir);
	return -1;
}

struct TouchAxis {
	int min = 0;
	int max = 0;
	bool valid = false;
};

static TouchAxis axis_info(int fd, int axis) {
	input_absinfo info{};
	TouchAxis r;
	if (ioctl(fd, EVIOCGABS(axis), &info) == 0) {
		r.min = info.minimum;
		r.max = info.maximum;
		r.valid = (info.maximum > info.minimum);
	}
	return r;
}
}  // namespace

// --- App UI SHM: 640x480 RGBA8888 double-buffered canvases ---------------
struct AppShm {
	uint8_t* map = nullptr;
	appds::Header* hdr = nullptr;
	uint8_t* pixels = nullptr;

	bool open_existing(const char* path) {
		int fd = ::open(path, O_RDWR | O_CLOEXEC);
		if (fd < 0) {
			std::fprintf(stderr, "app_bridge: open %s: %s\n", path, std::strerror(errno));
			return false;
		}
		struct stat st{};
		if (::fstat(fd, &st) != 0 || static_cast<size_t>(st.st_size) != appds::SIZE) {
			std::fprintf(stderr, "app_bridge: bad size for %s\n", path);
			::close(fd);
			return false;
		}
		void* p = mmap(nullptr, appds::SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
		::close(fd);
		if (p == MAP_FAILED) {
			std::fprintf(stderr, "app_bridge: mmap %s: %s\n", path, std::strerror(errno));
			return false;
		}
		map = static_cast<uint8_t*>(p);
		hdr = reinterpret_cast<appds::Header*>(map);
		pixels = map + appds::HEADER;
		std::fprintf(stderr, "app_bridge: attached %s\n", path);
		return hdr->magic == appds::MAGIC;
	}
	void close() {
		if (map) { munmap(map, appds::SIZE); map = nullptr; hdr = nullptr; pixels = nullptr; }
	}
	uint32_t Seq() const { return __atomic_load_n(&hdr->seq, __ATOMIC_ACQUIRE); }
};

// Nearest-neighbour blit of the 640x480 canvas to the panel's native size.
static void blit_canvas(const uint8_t* frame, uint8_t* dst, int dw, int dh) {
	for (int y = 0; y < dh; ++y) {
		const uint8_t* srow = frame + static_cast<size_t>(y * appds::H / dh) * appds::W * 4;
		uint8_t* drow = dst + static_cast<size_t>(y) * dw * 4;
		for (int x = 0; x < dw; ++x) {
			const uint8_t* px = srow + static_cast<size_t>(x * appds::W / dw) * 4;
			uint8_t* d = drow + static_cast<size_t>(x) * 4;
			d[0] = px[2]; d[1] = px[1]; d[2] = px[0]; d[3] = 0;
		}
	}
}

// CRC-32 (IEEE, reflected) of a frame buffer; matches Python zlib.crc32.
static uint32_t crc32_calc(const uint8_t* p, size_t n) {
	static uint32_t table[256];
	static bool ready = false;
	if (!ready) {
		for (uint32_t i = 0; i < 256; ++i) {
			uint32_t c = i;
			for (int k = 0; k < 8; ++k)
				c = (c & 1) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
			table[i] = c;
		}
		ready = true;
	}
	uint32_t c = 0xFFFFFFFFu;
	for (size_t i = 0; i < n; ++i)
		c = table[(c ^ p[i]) & 0xFFu] ^ (c >> 8);
	return c ^ 0xFFFFFFFFu;
}

// Consume one canvas update: validates magic + frame CRC (header pad offset
// 36, written by the producer just before seq). On mismatch the CRTC is not
// flipped, so the previous good frame stays on the panel (no black/garbage
// flash). frame_crc == 0 means a legacy producer without validation; those
// frames are accepted as-is for forward/backward compatibility.
struct FrameGuard {
	uint32_t rejected = 0;
};

static bool accept_frame(const AppShm& shm, uint32_t seq, FrameGuard& g) {
	if (shm.hdr->magic != appds::MAGIC) {
		if (g.rejected++ < 5)
			std::fprintf(stderr, "app_bridge: bad magic 0x%08x, keeping last frame\n",
				shm.hdr->magic);
		return false;
	}
	uint32_t fi = shm.hdr->frame_index;
	uint32_t want = shm.hdr->frame_crc;
	if (shm.Seq() != seq)  // producer raced ahead; retry next tick
		return false;
	const uint8_t* frame = shm.pixels +
		static_cast<size_t>(fi & 1u) * appds::FRAME_BYTES;
	if (want != 0 && crc32_calc(frame, appds::FRAME_BYTES) != want) {
		if (g.rejected++ < 5)
			std::fprintf(stderr, "app_bridge: frame crc mismatch (want 0x%08x), keeping last frame\n",
				want);
		return false;
	}
	return true;
}

int main() {
	std::signal(SIGTERM, on_sig);
	std::signal(SIGINT, on_sig);

	int fd = ::open("/dev/dri/card0", O_RDWR | O_CLOEXEC);
	if (fd < 0) {
		std::fprintf(stderr, "app_bridge: open card0: %s\n", std::strerror(errno));
		return 2;
	}
	if (drmSetMaster(fd) != 0) {
		std::fprintf(stderr, "app_bridge: drmSetMaster: %s\n", std::strerror(errno));
		::close(fd);
		return 2;
	}
	Panel top, bottom;
	if (!find_panels(fd, top, bottom)) {
		drmDropMaster(fd);
		::close(fd);
		return 2;
	}
	Dumb topbuf[2]{}, buf[2]{};
	for (int i = 0; i < 2; ++i) {
		if (!make_dumb(fd, top.w, top.h, topbuf[i]) ||
			!make_dumb(fd, bottom.w, bottom.h, buf[i])) {
			std::fprintf(stderr, "app_bridge: make_dumb failed\n");
			for (int k = 0; k < 2; ++k) { free_dumb(fd, topbuf[k]); free_dumb(fd, buf[k]); }
			drmDropMaster(fd);
			::close(fd);
			return 2;
		}
	}
	int top_front = 0, front = 0;
	if (drmModeSetCrtc(fd, top.crtc, topbuf[0].fb, 0, 0, &top.conn, 1, &top.mode) != 0 ||
		drmModeSetCrtc(fd, bottom.crtc, buf[0].fb, 0, 0, &bottom.conn, 1, &bottom.mode) != 0) {
		std::fprintf(stderr, "app_bridge: initial SetCrtc failed\n");
		for (int k = 0; k < 2; ++k) { free_dumb(fd, topbuf[k]); free_dumb(fd, buf[k]); }
		drmDropMaster(fd);
		::close(fd);
		return 2;
	}
	AppShm top_shm, bottom_shm;
	if (!top_shm.open_existing("/dev/shm/easyrpg-app-top") ||
		!bottom_shm.open_existing("/dev/shm/easyrpg-app-bottom")) {
		for (int k = 0; k < 2; ++k) { free_dumb(fd, topbuf[k]); free_dumb(fd, buf[k]); }
		drmDropMaster(fd);
		::close(fd);
		return 2;
	}
	top_shm.hdr->flags |= 1u;
	bottom_shm.hdr->flags |= 1u;
	int touch_fd = open_touch();
	TouchAxis ax{}, ay{};
	if (touch_fd >= 0) { ax = axis_info(touch_fd, ABS_MT_POSITION_X); ay = axis_info(touch_fd, ABS_MT_POSITION_Y); }
	uint64_t last_draw = 0;
	uint32_t last_top_seq = 0, last_bottom_seq = 0;
	FrameGuard gtop, gbot;
	int cur_x = -1, cur_y = -1, down = 0, moved = 0;

	while (!g_stop) {
		if (touch_fd >= 0) {
			struct pollfd pf{};
			pf.fd = touch_fd; pf.events = POLLIN;
			if (::poll(&pf, 1, 10) > 0) {
				input_event raw[16];
				ssize_t n = ::read(touch_fd, raw, sizeof raw);
				while (n >= static_cast<ssize_t>(sizeof(input_event))) {
					for (size_t i = 0; i < static_cast<size_t>(n) / sizeof(input_event); ++i) {
						const input_event& ev = raw[i];
						if (ev.type == EV_ABS && ev.code == ABS_MT_POSITION_X) cur_x = ev.value;
						else if (ev.type == EV_ABS && ev.code == ABS_MT_POSITION_Y) cur_y = ev.value;
						else if (ev.type == EV_KEY && ev.code == BTN_TOUCH) {
							down = ev.value;
							if (down) moved = 1;
						} else if (ev.type == EV_SYN && ev.code == SYN_REPORT && cur_x >= 0 && cur_y >= 0) {
							int sx = ax.valid ? (cur_x - ax.min) * appds::W / (ax.max - ax.min)
							                  : cur_x * appds::W / 1024;
							int sy = ay.valid ? (cur_y - ay.min) * appds::H / (ay.max - ay.min)
							                  : cur_y * appds::H / 768;
							if (sx < 0) sx = 0;
							if (sy < 0) sy = 0;
							if (sx >= appds::W) sx = appds::W - 1;
							if (sy >= appds::H) sy = appds::H - 1;
							appds::Header* h = bottom_shm.hdr;
							h->touch_x = static_cast<int16_t>(sx);
							h->touch_y = static_cast<int16_t>(sy);
							h->touch_type = down ? (moved ? 1 : 2) : 3;
							__atomic_fetch_add(&h->cmd_seq_write, 1u, __ATOMIC_RELEASE);
							moved = 0;
						}
					}
					n = ::read(touch_fd, raw, sizeof raw);
				}
			}
		}

		uint64_t t = now_ms();
		if (t - last_draw >= 16) {
			last_draw = t;
			uint32_t ts = top_shm.Seq();
			if (ts && ts != last_top_seq && accept_frame(top_shm, ts, gtop)) {
				last_top_seq = ts;
				int back = top_front ^ 1;
				const uint8_t* frame = top_shm.pixels +
					static_cast<size_t>((top_shm.hdr->frame_index & 1u)) * appds::FRAME_BYTES;
				blit_canvas(frame, topbuf[back].map, top.w, top.h);
				if (drmModeSetCrtc(fd, top.crtc, topbuf[back].fb, 0, 0, &top.conn, 1, &top.mode) == 0)
					top_front = back;
			}
			uint32_t bs = bottom_shm.Seq();
			if (bs && bs != last_bottom_seq && accept_frame(bottom_shm, bs, gbot)) {
				last_bottom_seq = bs;
				int back = front ^ 1;
				const uint8_t* frame = bottom_shm.pixels +
					static_cast<size_t>((bottom_shm.hdr->frame_index & 1u)) * appds::FRAME_BYTES;
				blit_canvas(frame, buf[back].map, bottom.w, bottom.h);
				if (drmModeSetCrtc(fd, bottom.crtc, buf[back].fb, 0, 0, &bottom.conn, 1, &bottom.mode) == 0)
					front = back;
			}
		}
	}

	if (touch_fd >= 0) ::close(touch_fd);
	top_shm.hdr->flags &= ~1u;
	bottom_shm.hdr->flags &= ~1u;
	top_shm.close();
	bottom_shm.close();
	if (top.saved_fb) drmModeSetCrtc(fd, top.crtc, top.saved_fb, 0, 0, &top.conn, 1, &top.mode);
	if (bottom.saved_fb) drmModeSetCrtc(fd, bottom.crtc, bottom.saved_fb, 0, 0, &bottom.conn, 1, &bottom.mode);
	for (int k = 0; k < 2; ++k) { free_dumb(fd, topbuf[k]); free_dumb(fd, buf[k]); }
	drmDropMaster(fd);
	::close(fd);
	return 0;
}
