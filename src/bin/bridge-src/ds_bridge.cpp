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
#include "dualscreen_shm.h"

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

using bananads::Shm;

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
		std::fprintf(stderr, "ds_bridge: plane %u crtc=%u possible=0x%x\n",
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
		std::fprintf(stderr, "ds_bridge: cannot read DSI connector ids from sysfs\n");
		return false;
	}
	drmModeResPtr res = drmModeGetResources(fd);
	if (!res) {
		std::fprintf(stderr, "ds_bridge: drmModeGetResources: %s\n", std::strerror(errno));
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
		std::fprintf(stderr, "ds_bridge: panels not found (top=%u/%u bottom=%u/%u)\n",
			top.conn, top.plane, bottom.conn, bottom.plane);
		return false;
	}
	std::fprintf(stderr, "ds_bridge: top DSI-2 %ux%u conn=%u crtc=%u plane=%u; bottom DSI-1 %ux%u conn=%u crtc=%u plane=%u\n",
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
		std::fprintf(stderr, "ds_bridge: CREATE_DUMB: %s\n", std::strerror(errno));
		return false;
	}
	d.handle = creq.handle;
	d.pitch = creq.pitch;
	d.size = creq.size;
	uint32_t handles[4] = { creq.handle, 0, 0, 0 };
	uint32_t pitches[4] = { creq.pitch, 0, 0, 0 };
	uint32_t offsets[4] = { 0, 0, 0, 0 };
	if (drmModeAddFB2(fd, w, h, DRM_FORMAT_XRGB8888, handles, pitches, offsets, &d.fb, 0) < 0) {
		std::fprintf(stderr, "ds_bridge: AddFB2: %s\n", std::strerror(errno));
		drm_mode_destroy_dumb dreq{}; dreq.handle = d.handle;
		drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &dreq);
		d.handle = 0;
		return false;
	}
	drm_mode_map_dumb mreq{};
	mreq.handle = d.handle;
	if (drmIoctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &mreq) < 0) {
		std::fprintf(stderr, "ds_bridge: MAP_DUMB: %s\n", std::strerror(errno));
		return false;
	}
	void* p = mmap(nullptr, d.size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, mreq.offset);
	if (p == MAP_FAILED) {
		std::fprintf(stderr, "ds_bridge: mmap dumb: %s\n", std::strerror(errno));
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
				std::fprintf(stderr, "ds_bridge: touch %s (%s)\n", path, nm.c_str());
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

// --- BananaOS graphical profile shell (bottom screen) ---------------------
// Layout canvas is 640x480 for both panels (RG DS 1x, RG DS Plus 1.6x).
// The card interior in the shell is transparent; the live 320x240 RPG Maker
// menu frame is drawn there first and the shell is composited on top.
constexpr int SKIN_W = 640;
constexpr int SKIN_H = 480;
constexpr size_t SKIN_BYTES = static_cast<size_t>(SKIN_W) * SKIN_H * 4;
constexpr int CARD_X = 57, CARD_Y = 34, CARD_W = 526, CARD_H = 403;
constexpr int INNER_X = CARD_X + 3, INNER_Y = CARD_Y + 8;
constexpr int INNER_W = CARD_W - 6, INNER_H = CARD_H - 13;

static bool load_skin(const char* path, std::vector<uint8_t>& out) {
	FILE* f = std::fopen(path, "rb");
	if (!f) return false;
	if (std::fseek(f, 0, SEEK_END) != 0) { std::fclose(f); return false; }
	long n = std::ftell(f);
	if (n != static_cast<long>(SKIN_BYTES)) { std::fclose(f); return false; }
	std::rewind(f);
	out.resize(SKIN_BYTES);
	size_t got = std::fread(out.data(), 1, SKIN_BYTES, f);
	std::fclose(f);
	if (got != SKIN_BYTES) { out.clear(); return false; }
	std::fprintf(stderr, "ds_bridge: skin %s\n", path);
	return true;
}

static std::string read_accent() {
	FILE* f = std::fopen("/data/banana/settings.conf", "r");
	if (!f) return "yellow";
	static const char* kNames[] = {
		"yellow", "orange", "blue", "red", "green", "purple", "pink"
	};
	std::string accent = "yellow";
	char line[512];
	while (std::fgets(line, sizeof line, f)) {
		char* p = line;
		while (*p == ' ' || *p == '\t') ++p;
		if (std::strncmp(p, "accent", 6) != 0) continue;
		p += 6;
		while (*p == ' ' || *p == '\t') ++p;
		if (*p != '=') continue;
		++p;
		while (*p == ' ' || *p == '\t') ++p;
		std::string v(p);
		while (!v.empty() && (v.back() == '\n' || v.back() == '\r' || v.back() == ' ')) v.pop_back();
		for (const char* k : kNames) {
			if (v == k) { accent = v; break; }
		}
		break;
	}
	std::fclose(f);
	return accent;
}

// Composite a 640x480 RGBA shell onto the XRGB8888 dumb framebuffer using
// nearest-neighbour sampling; fully transparent pixels keep the live menu.
static void blit_shell(const std::vector<uint8_t>& shell, uint8_t* dst, int dw, int dh) {
	const uint8_t* s = shell.data();
	for (int y = 0; y < dh; ++y) {
		const int sy = y * SKIN_H / dh;
		const uint8_t* srow = s + static_cast<size_t>(sy) * SKIN_W * 4;
		uint8_t* drow = dst + static_cast<size_t>(y) * dw * 4;
		for (int x = 0; x < dw; ++x) {
			const int sx = x * SKIN_W / dw;
			const uint8_t* px = srow + static_cast<size_t>(sx) * 4;
			const uint8_t a = px[3];
			if (!a) continue;
			uint8_t* d = drow + static_cast<size_t>(x) * 4;
			if (a == 255) {
				d[0] = px[2]; d[1] = px[1]; d[2] = px[0];
			} else {
				const int ia = 255 - a;
				d[0] = static_cast<uint8_t>((px[2] * a + d[0] * ia) / 255);
				d[1] = static_cast<uint8_t>((px[1] * a + d[1] * ia) / 255);
				d[2] = static_cast<uint8_t>((px[0] * a + d[2] * ia) / 255);
			}
		}
	}
}

// P1: composite the core-rendered info strip (320x16 RGBA) into the shell's
// top bar: scaled to 640x32 skin pixels, i.e. the full-width top bar band.
// Transparent background lets the shell show through.
static void blit_info(const uint8_t* strip, uint8_t* dst, int dw, int dh) {
	const int band_h = dh * 32 / SKIN_H;
	for (int y = 0; y < band_h && y < dh; ++y) {
		const uint8_t* srow = strip + static_cast<size_t>(y * bananads::INFO_H / band_h) *
			bananads::INFO_W * 4;
		uint8_t* drow = dst + static_cast<size_t>(y) * dw * 4;
		for (int x = 0; x < dw; ++x) {
			const uint8_t* px = srow + static_cast<size_t>(x * bananads::INFO_W / dw) * 4;
			const uint8_t a = px[3];
			if (!a) continue;
			uint8_t* d = drow + static_cast<size_t>(x) * 4;
			if (a == 255) {
				d[0] = px[2]; d[1] = px[1]; d[2] = px[0];
			} else {
				const int ia = 255 - a;
				d[0] = static_cast<uint8_t>((px[2] * a + d[0] * ia) / 255);
				d[1] = static_cast<uint8_t>((px[1] * a + d[1] * ia) / 255);
				d[2] = static_cast<uint8_t>((px[0] * a + d[2] * ia) / 255);
			}
		}
	}
}

}  // namespace

int main(int argc, char** argv) {
	if (argc < 2) {
		std::fprintf(stderr, "usage: %s <retroarch> [args...]\n", argv[0]);
		return 2;
	}
	std::signal(SIGTERM, on_sig);
	std::signal(SIGINT, on_sig);

	int fd = ::open("/dev/dri/card0", O_RDWR | O_CLOEXEC);
	if (fd < 0) {
		std::fprintf(stderr, "ds_bridge: open card0: %s\n", std::strerror(errno));
		return 2;
	}
	if (drmSetMaster(fd) != 0) {
		std::fprintf(stderr, "ds_bridge: drmSetMaster: %s (menu still owns the display)\n", std::strerror(errno));
		::close(fd);
		return 2;
	}
	Panel top, bottom;
	if (!find_panels(fd, top, bottom)) {
		drmDropMaster(fd);
		::close(fd);
		return 2;
	}

	Dumb topbuf[2], buf[2];
	if (!make_dumb(fd, top.w, top.h, topbuf[0]) || !make_dumb(fd, top.w, top.h, topbuf[1]) ||
		!make_dumb(fd, bottom.w, bottom.h, buf[0]) || !make_dumb(fd, bottom.w, bottom.h, buf[1])) {
		free_dumb(fd, topbuf[0]);
		free_dumb(fd, topbuf[1]);
		free_dumb(fd, buf[0]);
		free_dumb(fd, buf[1]);
		drmDropMaster(fd);
		::close(fd);
		return 2;
	}
	for (auto& b : topbuf) std::memset(b.map, 0, b.size);
	for (auto& b : buf) std::memset(b.map, 0, b.size);
	std::fprintf(stderr, "ds_bridge: dumb fbs top %u/%u bottom %u/%u, setting crtcs %u/%u\n",
		topbuf[0].fb, topbuf[1].fb, buf[0].fb, buf[1].fb, top.crtc, bottom.crtc);
	if (drmModeSetCrtc(fd, top.crtc, topbuf[0].fb, 0, 0, &top.conn, 1, &top.mode) != 0) {
		std::fprintf(stderr, "ds_bridge: SetCrtc top: %s\n", std::strerror(errno));
		return 2;
	}
	if (drmModeSetCrtc(fd, bottom.crtc, buf[0].fb, 0, 0, &bottom.conn, 1, &bottom.mode) != 0) {
		std::fprintf(stderr, "ds_bridge: SetCrtc bottom: %s\n", std::strerror(errno));
		return 2;
	}
	std::fprintf(stderr, "ds_bridge: both crtcs set; forking retroarch (video_driver=null)\n");

	pid_t ra = fork();
	if (ra < 0) {
		std::fprintf(stderr, "ds_bridge: fork: %s\n", std::strerror(errno));
		return 2;
	}
	if (ra == 0) {
		execv(argv[1], &argv[1]);
		std::fprintf(stderr, "ds_bridge: execv %s: %s\n", argv[1], std::strerror(errno));
		::_exit(127);
	}

	std::vector<uint8_t> skin_game, skin_menu;
	const bool has_skin_game = load_skin(
		"/data/store/apps/easyrpg/assets/ds-skin/shell_game.rgba", skin_game);
	if (has_skin_game) {
		std::string skin_menu_path =
			"/data/store/apps/easyrpg/assets/ds-skin/shell_menu_" + read_accent() + ".rgba";
		if (!load_skin(skin_menu_path.c_str(), skin_menu)) {
			load_skin("/data/store/apps/easyrpg/assets/ds-skin/shell_menu_yellow.rgba", skin_menu);
		}
	}
	const bool has_skin = has_skin_game && !skin_menu.empty();
	if (!has_skin) {
		std::fprintf(stderr, "ds_bridge: skin unavailable, using plain full-panel blit\n");
	}

	// P1 idle state: while the core has not published any frame yet (RetroArch
	// still loading), show the per-game cover card pre-rendered by
	// bin/make-idle-skin.py instead of an empty shell card.
	std::vector<uint8_t> idle_shell;
	const bool has_idle = load_skin("/dev/shm/easyrpg-idle.rgba", idle_shell);
	if (has_idle) {
		std::fprintf(stderr, "ds_bridge: idle cover card active\n");
	}

	int touch_fd = open_touch();
	TouchAxis ax = axis_info(touch_fd, ABS_X);
	TouchAxis ay = axis_info(touch_fd, ABS_Y);
	int cur_x = -1, cur_y = -1;
	bool down = false;
	bool moved = false;
	uint32_t last_seq = 0;
	int front = 1;
	uint32_t last_top_seq = 0;
	int top_front = 1;
	uint64_t last_draw = 0;
	bool live_bottom = false;
	bool idle_shown = false;
	uint32_t last_info_seq = 0;

	while (!g_stop) {
		int status = 0;
		pid_t w = waitpid(ra, &status, WNOHANG);
		if (w == ra || w < 0) break;

		// Read touch events (non-blocking, shared evdev stream, no grab).
		if (touch_fd >= 0) {
			uint8_t raw[24 * 32];
			ssize_t n = ::read(touch_fd, raw, sizeof raw);
			while (n >= static_cast<ssize_t>(sizeof(struct input_event))) {
				for (ssize_t off = 0; off + 24 <= n; off += 24) {
					struct input_event ev{};
					std::memcpy(&ev, raw + off, sizeof ev);
					if (ev.type == EV_ABS && ev.code == ABS_X) cur_x = ev.value;
					else if (ev.type == EV_ABS && ev.code == ABS_Y) cur_y = ev.value;
					else if (ev.type == EV_KEY && ev.code == BTN_TOUCH) {
						if (ev.value && !down) moved = true;
						down = (ev.value != 0);
					} else if (ev.type == EV_SYN && ev.code == SYN_REPORT && cur_x >= 0 && cur_y >= 0) {
						int sx = ax.valid ? (cur_x - ax.min) * static_cast<int>(bottom.w) / (ax.max - ax.min)
						                  : cur_x * static_cast<int>(bottom.w) / 1024;
						int sy = ay.valid ? (cur_y - ay.min) * static_cast<int>(bottom.h) / (ay.max - ay.min)
						                  : cur_y * static_cast<int>(bottom.h) / 768;
						if (sx < 0) sx = 0;
						if (sy < 0) sy = 0;
						if (sx >= static_cast<int>(bottom.w)) sx = static_cast<int>(bottom.w) - 1;
						if (sy >= static_cast<int>(bottom.h)) sy = static_cast<int>(bottom.h) - 1;
						uint8_t type = down ? (moved ? 1 /* TouchDown */ : 2 /* TouchMove */)
						                    : 3 /* TouchUp */;
						if (has_skin) {
							// Inverse-map from the physical panel to the 640x480
							// shell canvas, then to the 320x240 core menu card.
							int lx = sx * SKIN_W / static_cast<int>(bottom.w);
							int ly = sy * SKIN_H / static_cast<int>(bottom.h);
							int mx = -1, my = -1;
							if (lx >= INNER_X && lx < INNER_X + INNER_W &&
								ly >= INNER_Y && ly < INNER_Y + INNER_H) {
								mx = (lx - INNER_X) * bananads::W / INNER_W;
								my = (ly - INNER_Y) * bananads::H / INNER_H;
							}
							Shm::Instance().Touch(mx, my, bananads::W, bananads::H, type);
						} else {
							Shm::Instance().Touch(sx, sy, static_cast<int>(bottom.w), static_cast<int>(bottom.h), type);
						}
						moved = false;
					}
				}
				n = ::read(touch_fd, raw, sizeof raw);
			}
		}

		uint64_t t = now_ms();
		if (t - last_draw >= 33) {
			last_draw = t;
			// Top panel: gameplay frame from the core (frozen during sub-menus).
			Shm& top_shm = Shm::TopInstance();
			if (top_shm.Ready() && top_shm.Seq() != last_top_seq) {
				last_top_seq = top_shm.Seq();
				int back = top_front ^ 1;
				std::memset(topbuf[back].map, 0, topbuf[back].size);
				top_shm.Blit(reinterpret_cast<uint32_t*>(topbuf[back].map),
					static_cast<int>(top.w), static_cast<int>(top.h));
				if (drmModeSetCrtc(fd, top.crtc, topbuf[back].fb, 0, 0,
						&top.conn, 1, &top.mode) == 0) {
					top_front = back;
				}
			}
		// Bottom panel: idle cover card until the core publishes its first
		// menu frame, then the persistent RPG Maker menu / sub-menu / battle
		// info plus the info strip in the shell's top bar.
		Shm& shm = Shm::Instance();
		const bool menu_live = shm.Ready() && shm.Seq() > 0;
		if (menu_live) {
			live_bottom = true;
		} else if (has_idle && !idle_shown && !live_bottom) {
			int back = front ^ 1;
			std::memset(buf[back].map, 0, buf[back].size);
			blit_shell(idle_shell, buf[back].map,
				static_cast<int>(bottom.w), static_cast<int>(bottom.h));
			if (drmModeSetCrtc(fd, bottom.crtc, buf[back].fb, 0, 0,
					&bottom.conn, 1, &bottom.mode) == 0) {
				front = back;
			}
			idle_shown = true;
		}
		if (live_bottom && shm.Ready() && shm.Seq() != last_seq) {
			last_seq = shm.Seq();
			int back = front ^ 1;
			std::memset(buf[back].map, 0, buf[back].size);
			if (has_skin) {
				// Draw the live core frame inside the BananaOS card, then
				// composite the shell (accent follows settings.conf).
				const int dw = static_cast<int>(bottom.w);
				const int dh = static_cast<int>(bottom.h);
				const int ix = INNER_X * dw / SKIN_W;
				const int iy = INNER_Y * dh / SKIN_H;
				const int iw = INNER_W * dw / SKIN_W;
				const int ih = INNER_H * dh / SKIN_H;
				if (shm.Seq() > 0) {
					shm.BlitInto(reinterpret_cast<uint32_t*>(buf[back].map),
						dw, dh, ix, iy, iw, ih);
				}
				blit_shell(shm.State() >= 2 ? skin_menu : skin_game,
					buf[back].map, dw, dh);
				// Info strip on top of the shell's top bar (core-rendered).
				uint32_t iseq = shm.InfoSeq();
				if (iseq && iseq != last_info_seq) {
					last_info_seq = iseq;
					blit_info(shm.Info(), buf[back].map, dw, dh);
				}
			} else {
				shm.Blit(reinterpret_cast<uint32_t*>(buf[back].map),
					static_cast<int>(bottom.w), static_cast<int>(bottom.h));
			}
			if (drmModeSetCrtc(fd, bottom.crtc, buf[back].fb, 0, 0,
					&bottom.conn, 1, &bottom.mode) == 0) {
				front = back;
			}
		}
		}

		struct pollfd pf{};
		pf.fd = touch_fd;
		pf.events = POLLIN;
		int timeout = touch_fd >= 0 ? 10 : 30;
		if (::poll(&pf, touch_fd >= 0 ? 1 : 0, timeout) < 0 && errno != EINTR) break;
	}

	// Tear down cleanly so banana-ui can take both panels back.
	kill(ra, SIGTERM);
	for (int i = 0; i < 20; ++i) {
		int status = 0;
		if (waitpid(ra, &status, WNOHANG) == ra) break;
		usleep(50000);
	}
	kill(ra, SIGKILL);
	waitpid(ra, nullptr, 0);
	if (touch_fd >= 0) ::close(touch_fd);
	if (top.saved_fb) drmModeSetCrtc(fd, top.crtc, top.saved_fb, 0, 0, &top.conn, 1, &top.mode);
	if (bottom.saved_fb) drmModeSetCrtc(fd, bottom.crtc, bottom.saved_fb, 0, 0, &bottom.conn, 1, &bottom.mode);
	free_dumb(fd, topbuf[0]);
	free_dumb(fd, topbuf[1]);
	free_dumb(fd, buf[0]);
	free_dumb(fd, buf[1]);
	drmDropMaster(fd);
	::close(fd);
	return 0;
}
