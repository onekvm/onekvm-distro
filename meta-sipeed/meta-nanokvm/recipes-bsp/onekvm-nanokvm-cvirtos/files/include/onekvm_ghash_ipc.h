/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef ONEKVM_GHASH_IPC_H
#define ONEKVM_GHASH_IPC_H

#include <stddef.h>
#include <stdint.h>

#define ONEKVM_GHASH_SHM_PHYS 0x8FFE0000UL
#define ONEKVM_GHASH_SHM_SIZE 0x00010000UL
#define ONEKVM_GHASH_SHM_MAGIC 0x54524847U /* 'GHRT' */
#define ONEKVM_GHASH_SHM_VERSION 2U
#define ONEKVM_GHASH_MAX_REQUESTS 32U
#define ONEKVM_GHASH_RING_SLOTS 4U
#define ONEKVM_GHASH_FLAG_READY (1U << 0)

#define ONEKVM_GHASH_SLOT_EMPTY 0U
#define ONEKVM_GHASH_SLOT_READY 1U
#define ONEKVM_GHASH_SLOT_DONE 2U

struct onekvm_ghash_request {
	uint32_t aad_offset;
	uint32_t aad_length;
	uint32_t data_offset;
	uint32_t data_length;
	uint8_t tag[16];
};

#define ONEKVM_GHASH_RING_HDR 128U
#define ONEKVM_GHASH_SLOT_SIZE \
	((ONEKVM_GHASH_SHM_SIZE - ONEKVM_GHASH_RING_HDR) / \
	 ONEKVM_GHASH_RING_SLOTS)
#define ONEKVM_GHASH_SLOT_HDR 1072U
#define ONEKVM_GHASH_SLOT_PAYLOAD \
	(ONEKVM_GHASH_SLOT_SIZE - ONEKVM_GHASH_SLOT_HDR)

struct onekvm_ghash_slot {
	uint32_t seq;
	uint32_t state;
	int32_t status;
	uint32_t count;
	uint32_t payload_used;
	uint8_t hash_subkey[16];
	uint32_t payload_phys;
	uint32_t reserved[2];
	struct onekvm_ghash_request requests[ONEKVM_GHASH_MAX_REQUESTS];
	uint8_t payload[ONEKVM_GHASH_SLOT_PAYLOAD];
};

struct onekvm_ghash_shm {
	uint32_t magic;
	uint32_t version;
	uint32_t size;
	uint32_t flags;
	uint32_t prod;
	uint32_t cons;
	uint32_t done;
	uint32_t slot_count;
	uint64_t jobs;
	uint64_t packets;
	uint64_t ticks;
	uint64_t errors;
	uint32_t reserved[16];
	struct onekvm_ghash_slot slots[ONEKVM_GHASH_RING_SLOTS];
};

typedef char onekvm_ghash_request_size_must_be_32[
	sizeof(struct onekvm_ghash_request) == 32 ? 1 : -1];
typedef char onekvm_ghash_slot_size_must_match[
	sizeof(struct onekvm_ghash_slot) == ONEKVM_GHASH_SLOT_SIZE ? 1 : -1];
typedef char onekvm_ghash_header_size_must_match[
	offsetof(struct onekvm_ghash_shm, slots) ==
		ONEKVM_GHASH_RING_HDR ? 1 : -1];
typedef char onekvm_ghash_shm_size_must_match[
	sizeof(struct onekvm_ghash_shm) == ONEKVM_GHASH_SHM_SIZE ? 1 : -1];

#endif
