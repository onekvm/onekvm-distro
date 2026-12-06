/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

volatile struct onekvm_ghash_shm *const ghash_shm =
	(volatile struct onekvm_ghash_shm *)ONEKVM_GHASH_SHM_PHYS;

#define GHASH_CACHE_ENTRIES 4U
#define GHASH_NIBBLE_VALUES 16U

struct ghash_cache {
	uint8_t hash_subkey[16];
	uint64_t table[GHASH_NIBBLE_VALUES][2];
	uint32_t age;
	uint32_t valid;
};

static struct ghash_cache ghash_caches[GHASH_CACHE_ENTRIES];
static uint32_t ghash_cache_age;
static uint64_t ghash_reduce4[GHASH_NIBBLE_VALUES];

static uint64_t load_be64(const uint8_t *bytes)
{
	uint64_t value = 0;
	unsigned int i;

	for (i = 0; i < 8; i++)
		value = (value << 8) | bytes[i];
	return value;
}

static void store_be64(uint8_t *bytes, uint64_t value)
{
	int i;

	for (i = 7; i >= 0; i--) {
		bytes[i] = (uint8_t)value;
		value >>= 8;
	}
}

static void ghash_build_table(struct ghash_cache *cache,
			      const uint8_t *hash_subkey)
{
	uint64_t v_high = load_be64(hash_subkey);
	uint64_t v_low = load_be64(hash_subkey + 8);
	unsigned int bit;

	memset_u8((uint8_t *)cache->table, 0, sizeof(cache->table));
	for (bit = 0; bit < 4; bit++) {
		unsigned int value_bit = 1U << (3U - (bit & 3U));
		unsigned int value;
		uint64_t reduce_mask = 0ULL - (v_low & 1ULL);

		for (value = 1; value < GHASH_NIBBLE_VALUES; value++) {
			if (value & value_bit) {
				cache->table[value][0] ^= v_high;
				cache->table[value][1] ^= v_low;
			}
		}
		v_low = (v_low >> 1) | (v_high << 63);
		v_high = (v_high >> 1) ^
			(0xe100000000000000ULL & reduce_mask);
	}
	memcpy_u8(cache->hash_subkey, hash_subkey,
		  sizeof(cache->hash_subkey));
	cache->valid = 1;
}

static struct ghash_cache *ghash_get_cache(const uint8_t *hash_subkey)
{
	struct ghash_cache *oldest = &ghash_caches[0];
	unsigned int i;

	for (i = 0; i < GHASH_CACHE_ENTRIES; i++) {
		struct ghash_cache *cache = &ghash_caches[i];

		if (cache->valid &&
		    memcmp_u8(cache->hash_subkey, hash_subkey, 16) == 0) {
			cache->age = ++ghash_cache_age;
			return cache;
		}
		if (!cache->valid || cache->age < oldest->age)
			oldest = cache;
	}
	ghash_build_table(oldest, hash_subkey);
	oldest->age = ++ghash_cache_age;
	return oldest;
}

static void ghash_shift4(uint64_t *high, uint64_t *low)
{
	unsigned int remainder = *low & 0x0f;

	*low = (*low >> 4) | (*high << 60);
	*high = (*high >> 4) ^ ghash_reduce4[remainder];
}

/* Multiply X by H from least to most significant nibble (Horner form). */
static void ghash_multiply(uint8_t *x, const struct ghash_cache *cache)
{
	uint64_t z_high = 0;
	uint64_t z_low = 0;
	int i;

	for (i = 15; i >= 0; i--) {
		unsigned int high = x[i] >> 4;
		unsigned int low = x[i] & 0x0f;

		ghash_shift4(&z_high, &z_low);
		z_high ^= cache->table[low][0];
		z_low ^= cache->table[low][1];
		ghash_shift4(&z_high, &z_low);
		z_high ^= cache->table[high][0];
		z_low ^= cache->table[high][1];
	}
	store_be64(x, z_high);
	store_be64(x + 8, z_low);
}

static void ghash_block(uint8_t *state, const uint8_t *block,
			const struct ghash_cache *cache)
{
	unsigned int i;

	for (i = 0; i < 16; i++)
		state[i] ^= block[i];
	ghash_multiply(state, cache);
}

static void ghash_bytes(uint8_t *state, const uint8_t *bytes,
			uint32_t length, const struct ghash_cache *cache)
{
	uint8_t block[16];

	while (length) {
		unsigned int count = length > sizeof(block) ? sizeof(block) : length;

		memset_u8(block, 0, sizeof(block));
		memcpy_u8(block, bytes, count);
		ghash_block(state, block, cache);
		bytes += count;
		length -= count;
	}
}

static void ghash_one(const struct ghash_cache *cache, const uint8_t *aad,
		      uint32_t aad_length, const uint8_t *data,
		      uint32_t data_length, uint8_t *tag)
{
	uint8_t lengths[16];

	memset_u8(tag, 0, 16);
	ghash_bytes(tag, aad, aad_length, cache);
	ghash_bytes(tag, data, data_length, cache);
	store_be64(lengths, (uint64_t)aad_length * 8U);
	store_be64(lengths + 8, (uint64_t)data_length * 8U);
	ghash_block(tag, lengths, cache);
}

static int ghash_selftest(void)
{
	static const uint8_t h[16] = {
		0x66, 0xe9, 0x4b, 0xd4, 0xef, 0x8a, 0x2c, 0x3b,
		0x88, 0x4c, 0xfa, 0x59, 0xca, 0x34, 0x2b, 0x2e,
	};
	static const uint8_t ciphertext[16] = {
		0x03, 0x88, 0xda, 0xce, 0x60, 0xb6, 0xa3, 0x92,
		0xf3, 0x28, 0xc2, 0xb9, 0x71, 0xb2, 0xfe, 0x78,
	};
	static const uint8_t expected[16] = {
		0xf3, 0x8c, 0xbb, 0x1a, 0xd6, 0x92, 0x23, 0xdc,
		0xc3, 0x45, 0x7a, 0xe5, 0xb6, 0xb0, 0xf8, 0x85,
	};
	uint8_t tag[16];
	struct ghash_cache *cache;

	cache = ghash_get_cache(h);
	ghash_one(cache, NULL, 0, ciphertext, sizeof(ciphertext), tag);
	return memcmp_u8(tag, expected, sizeof(tag)) ? -1 : 0;
}

static void ghash_init_reduce4(void)
{
	unsigned int value;

	for (value = 0; value < GHASH_NIBBLE_VALUES; value++) {
		uint64_t high = 0;
		uint64_t low = value;
		unsigned int bit;

		for (bit = 0; bit < 4; bit++) {
			uint64_t reduce_mask = 0ULL - (low & 1ULL);

			low = (low >> 1) | (high << 63);
			high = (high >> 1) ^
				(0xe100000000000000ULL & reduce_mask);
		}
		ghash_reduce4[value] = high;
	}
}

void ghash_init(void)
{
	memset_u8((uint8_t *)ghash_shm, 0, sizeof(*ghash_shm));
	ghash_init_reduce4();
	ghash_shm->magic = ONEKVM_GHASH_SHM_MAGIC;
	ghash_shm->version = ONEKVM_GHASH_SHM_VERSION;
	ghash_shm->size = sizeof(*ghash_shm);
	ghash_shm->slot_count = ONEKVM_GHASH_RING_SLOTS;
	if (ghash_selftest() == 0) {
		ghash_shm->flags = ONEKVM_GHASH_FLAG_READY;
		uart_puts("ghash: ring ready\n");
	} else {
		ghash_shm->errors = 1;
		uart_puts("ghash: selftest fail\n");
	}
	c906_dcache_clean_range((uintptr_t)ghash_shm, sizeof(*ghash_shm));
}

#define GHASH_PAYLOAD_MIN 0x80000000UL
#define GHASH_PAYLOAD_MAX 0x8FE00000UL

static const uint8_t *ghash_payload_ptr(volatile struct onekvm_ghash_slot *slot,
					uint32_t payload_used)
{
	uint32_t phys = slot->payload_phys;

	if (!phys)
		return (const uint8_t *)slot->payload;
	if (phys < GHASH_PAYLOAD_MIN ||
	    payload_used > GHASH_PAYLOAD_MAX - phys)
		return 0;
	return (const uint8_t *)(uintptr_t)phys;
}

static int ghash_process_slot(volatile struct onekvm_ghash_slot *slot)
{
	uint8_t hash_subkey[16];
	struct ghash_cache *cache;
	const uint8_t *payload;
	uint32_t seq;
	uint32_t count;
	uint32_t payload_used;
	unsigned int i;
	int status = 0;

	c906_dcache_invalidate_range((uintptr_t)slot, ONEKVM_GHASH_SLOT_HDR);
	seq = slot->seq;
	count = slot->count;
	payload_used = slot->payload_used;
	if (count == 0 || count > ONEKVM_GHASH_MAX_REQUESTS ||
	    payload_used > ONEKVM_GHASH_SLOT_PAYLOAD)
		return -1;
	payload = ghash_payload_ptr(slot, payload_used);
	if (!payload)
		return -3;
	if (payload_used)
		c906_dcache_invalidate_range((uintptr_t)payload, payload_used);
	memcpy_u8(hash_subkey, (const uint8_t *)slot->hash_subkey,
		  sizeof(hash_subkey));
	cache = ghash_get_cache(hash_subkey);
	for (i = 0; i < count; i++) {
		volatile struct onekvm_ghash_request *request =
			&slot->requests[i];
		uint32_t aad_offset = request->aad_offset;
		uint32_t aad_length = request->aad_length;
		uint32_t data_offset = request->data_offset;
		uint32_t data_length = request->data_length;

		if (aad_offset > payload_used ||
		    aad_length > payload_used - aad_offset ||
		    data_offset > payload_used ||
		    data_length > payload_used - data_offset) {
			status = -2;
			break;
		}
		ghash_one(cache, payload + aad_offset, aad_length,
			  payload + data_offset, data_length,
			  (uint8_t *)request->tag);
	}
	c906_dcache_invalidate_range((uintptr_t)slot, 16);
	if (slot->seq != seq || slot->state != ONEKVM_GHASH_SLOT_READY)
		return -4;
	if (!status)
		c906_dcache_clean_range((uintptr_t)slot->requests,
					 count * sizeof(slot->requests[0]));
	return status;
}

int ghash_poll(void)
{
	unsigned int i;
	int did = 0;

	for (i = 0; i < ONEKVM_GHASH_RING_SLOTS; i++) {
		volatile struct onekvm_ghash_slot *slot = &ghash_shm->slots[i];
		uint64_t started;
		int status;

		c906_dcache_invalidate_range((uintptr_t)&slot->state,
					      sizeof(slot->state));
		if (slot->state != ONEKVM_GHASH_SLOT_READY)
			continue;
		started = rdtime64();
		status = ghash_process_slot(slot);
		if (status == -4)
			continue;
		ghash_shm->jobs++;
		ghash_shm->packets += status ? 0 : slot->count;
		ghash_shm->ticks += rdtime64() - started;
		if (status)
			ghash_shm->errors++;
		slot->status = status;
		slot->state = ONEKVM_GHASH_SLOT_DONE;
		c906_dcache_clean_range((uintptr_t)slot, ONEKVM_GHASH_SLOT_HDR);
		c906_dcache_clean_range((uintptr_t)&ghash_shm->jobs, 32);
		ghash_notify_linux();
		did = 1;
	}
	return did;
}
