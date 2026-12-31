/*
 * Shared-memory channel between the EasyRPG app UI (Python/SDL) and the
 * pure-app dual-screen bridge. Two independent 640x480 canvas panels
 * (one layout for RG DS 1x and RG DS Plus 1.6x, per graphical profile).
 *
 * Python owns/creates the SHM files; the bridge only maps them, blits the
 * active frame to the matching DSI panel, and writes bottom-panel touch
 * events back into the header (640x480 canvas coordinates).
 */
#ifndef EP_APPDS_SHM_H
#define EP_APPDS_SHM_H

#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

namespace appds {

constexpr int W = 640;
constexpr int H = 480;
constexpr uint32_t MAGIC = 0x45525055u;  // "ERPU"
constexpr size_t HEADER = 64;
constexpr size_t FRAME_BYTES = static_cast<size_t>(W) * H * 4;
constexpr size_t SIZE = HEADER + FRAME_BYTES * 2;

struct Header {
	uint32_t magic;
	uint32_t version;
	uint32_t seq;            // incremented after a frame buffer is ready
	uint32_t state;          // 0
	uint32_t frame_index;    // last written buffer (0/1)
	uint32_t cmd_seq_write;  // incremented by bridge on touch
	uint32_t cmd_seq_ack;    // incremented by app after reading touch
	int16_t touch_x;         // 0..640
	int16_t touch_y;         // 0..480
	uint8_t touch_type;      // 1 down, 2 move, 3 up
	uint8_t flags;
	uint8_t pad[2];          // reserved, keep offsets stable
	uint32_t frame_crc;      // CRC-32 of the active frame; written by the
	                         // producer just before frame_index/seq are
	                         // published (offset 36; zero = legacy producer
	                         // without validation, consumer accepts as-is)
	uint8_t pad2[24];
};

}  // namespace appds
#endif
