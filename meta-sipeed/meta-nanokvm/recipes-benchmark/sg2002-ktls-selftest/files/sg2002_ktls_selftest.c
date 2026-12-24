// SPDX-License-Identifier: GPL-2.0-only
/* Explicitly loaded on a test board. No network or application keys involved. */
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#include <crypto/aead.h>
#include <crypto/aes.h>
#include <crypto/hash.h>
#include <crypto/skcipher.h>
#include <linux/module.h>
#include <linux/random.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <linux/unaligned.h>

/* Include partial blocks, TLS 1.2/1.3 lengths, the default DMA threshold
 * (65 bytes), page boundaries, and the 32 KiB transfer limit.
 */
#define MAX_LEN 32769
static const unsigned int sizes[] __initconst = {
	0, 1, 7, 8, 13, 15, 16, 17, 31, 32, 33, 47, 48, 49, 63, 64, 65,
	79, 80, 81, 127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024,
	1025, 1400, 2047, 2048, 2049, 4081, 4095, 4096, 4097, 8191, 8192,
	8193, 16367, 16383, 16384, 16385, 16400, 16401, 32767, 32768, MAX_LEN
};

static int __init check_digest(struct crypto_shash *ref, struct crypto_shash *test,
			       const u8 *data, unsigned int len, unsigned int step)
{
	SHASH_DESC_ON_STACK(desc, test);
	u8 expected[16], actual[16];
	unsigned int pos = 0;
	int err;

	err = crypto_shash_tfm_digest(ref, data, len, expected);
	if (err)
		return err;
	desc->tfm = test;
	err = crypto_shash_init(desc);
	while (!err && pos < len) {
		unsigned int n = min(len - pos, step);

		err = crypto_shash_update(desc, data + pos, n);
		pos += n;
	}
	if (!err)
		err = crypto_shash_final(desc, actual);
	shash_desc_zero(desc);
	if (err)
		return err;
	return memcmp(actual, expected, sizeof(actual)) ? -EBADMSG : 0;
}

static int __init check_ghash(const u8 *data)
{
	static const unsigned int steps[] = { MAX_LEN, 19, 4079 };
	struct crypto_shash *ref, *test, *copy;
	unsigned int i, j, offset, count = 0;
	u8 key[16];
	int err = 0;

	ref = crypto_alloc_shash("ghash-generic", 0, 0);
	if (IS_ERR(ref))
		return PTR_ERR(ref);
	test = crypto_alloc_shash("ghash-sg2002-cryptodma", 0, 0);
	if (IS_ERR(test)) {
		err = PTR_ERR(test);
		goto free_ref;
	}

	for (i = 0; i < ARRAY_SIZE(steps); i++) {
		get_random_bytes(key, sizeof(key));
		err = crypto_shash_setkey(ref, key, sizeof(key));
		if (!err)
			err = crypto_shash_setkey(test, key, sizeof(key));
		if (err)
			goto free_test;
		for (j = 0; j < ARRAY_SIZE(sizes); j++) {
			for (offset = 0; offset < 16; offset++) {
				err = check_digest(ref, test, data + offset, sizes[j], steps[i]);
				if (err) {
					pr_err("GHASH length %u offset %u step %u\n",
					       sizes[j], offset, steps[i]);
					goto free_test;
				}
				count++;
			}
			cond_resched();
		}

		/* Rekey one transform, then free it before using the other.
		 * Exercise both release orders with independent tables.
		 */
		copy = crypto_clone_shash(test);
		if (IS_ERR(copy)) {
			err = PTR_ERR(copy);
			goto free_test;
		}
		if (i & 1)
			swap(copy, test);
		err = check_digest(ref, copy, data + 7, 16385, 17);
		get_random_bytes(key, sizeof(key));
		if (!err)
			err = crypto_shash_setkey(copy, key, sizeof(key));
		crypto_free_shash(copy);
		if (!err)
			err = check_digest(ref, test, data + 1, 16401, 11);
		if (err)
			goto free_test;
	}
	pr_info("GHASH %u digests and %zu independent clones passed\n",
		count, ARRAY_SIZE(steps));
free_test:
	crypto_free_shash(test);
free_ref:
	memzero_explicit(key, sizeof(key));
	crypto_free_shash(ref);
	return err;
}

/* Use different source and destination fragment boundaries. */
static void __init split(struct scatterlist *sg, u8 *p, unsigned int len,
			 unsigned int first)
{
	unsigned int n = min(len, first);
	unsigned int next = min(len - n, 4079U);

	sg_init_table(sg, 1 + (len > n) + (len > n + next));
	sg_set_buf(sg, p, n);
	if (len > n)
		sg_set_buf(sg + 1, p + n, next);
	if (len > n + next)
		sg_set_buf(sg + 2, p + n + next, len - n - next);
}

static int __init roundtrip(struct skcipher_request *ref, struct skcipher_request *req,
			    u8 *src, u8 *dst, u8 *expected, unsigned int len,
			    unsigned int pass)
{
	struct scatterlist in[3], out[3], plain, cipher;
	u8 iv[16], original[16], end[16];
	int err;

	get_random_bytes(original, sizeof(original));
	if (pass == 1)
		put_unaligned_be32(U32_MAX - 1, original + 12);
	else if (pass == 2)
		put_unaligned_be64(U64_MAX, original + 8);
	else if (pass == 3)
		memset(original, 0xff, sizeof(original));
	memcpy(end, original, sizeof(end));
	sg_init_one(&plain, src, len);
	sg_init_one(&cipher, expected, len);
	skcipher_request_set_crypt(ref, &plain, &cipher, len, end);
	err = crypto_skcipher_encrypt(ref);
	if (err)
		return err;

	split(in, src, len, 13);
	split(out, dst, len, 5);
	dst[-1] = dst[len] = 0x5a;
	/* The first pass also covers requests that cannot sleep. */
	skcipher_request_set_callback(req, pass ? CRYPTO_TFM_REQ_MAY_SLEEP : 0, NULL, NULL);
	memcpy(iv, original, sizeof(iv));
	skcipher_request_set_crypt(req, in, out, len, iv);
	err = crypto_skcipher_encrypt(req);
	if (err)
		return err;
	if (memcmp(iv, end, sizeof(iv)) || memcmp(dst, expected, len) ||
	    dst[-1] != 0x5a || dst[len] != 0x5a)
		return -EBADMSG;

	/* Shared logical scatterlist. The device must still use separate DMA pages. */
	memcpy(iv, original, sizeof(iv));
	skcipher_request_set_crypt(req, out, out, len, iv);
	err = crypto_skcipher_decrypt(req);
	if (err)
		return err;
	if (memcmp(iv, end, sizeof(iv)) || memcmp(dst, src, len) ||
	    dst[-1] != 0x5a || dst[len] != 0x5a)
		return -EBADMSG;
	return 0;
}

static int __init check_ctr(u8 *data, u8 *out, u8 *expected)
{
	struct crypto_skcipher *ref, *test;
	struct skcipher_request *a, *b;
	unsigned int len, i, j, count = 0;
	u8 key[AES_MAX_KEY_SIZE];
	int err = -ENOMEM;

	ref = crypto_alloc_skcipher("ctr(aes)", 0, CRYPTO_ALG_ASYNC);
	if (IS_ERR(ref))
		return PTR_ERR(ref);
	test = crypto_alloc_skcipher("ctr-sg2002-tls", 0, CRYPTO_ALG_ASYNC);
	if (IS_ERR(test)) {
		err = PTR_ERR(test);
		goto free_ref;
	}
	a = skcipher_request_alloc(ref, GFP_KERNEL);
	b = skcipher_request_alloc(test, GFP_KERNEL);
	if (!a || !b)
		goto free_requests;
	skcipher_request_set_callback(a, CRYPTO_TFM_REQ_MAY_SLEEP, NULL, NULL);

	for (len = AES_MIN_KEY_SIZE; len <= AES_MAX_KEY_SIZE; len += 8) {
		get_random_bytes(key, len);
		err = crypto_skcipher_setkey(ref, key, len);
		if (!err)
			err = crypto_skcipher_setkey(test, key, len);
		if (err)
			goto free_requests;
		for (i = 0; i < 4; i++) {
			for (j = 0; j < ARRAY_SIZE(sizes); j++) {
				unsigned int offset = 1 + (i + j) % 16;

				err = roundtrip(a, b, data + offset, out + offset, expected,
						sizes[j], i);
				if (err) {
					pr_err("CTR length %u offset %u key size %u pass %u\n",
					       sizes[j], offset, len, i);
					goto free_requests;
				}
				count++;
				cond_resched();
			}
		}
	}
	pr_info("CTR %u round trips passed\n", count);
free_requests:
	memzero_explicit(key, sizeof(key));
	skcipher_request_free(a);
	skcipher_request_free(b);
	crypto_free_skcipher(test);
free_ref:
	crypto_free_skcipher(ref);
	return err;
}

/* McGrew and Viega, GCM specification, test case 4. AAD + payload + tag
 * fit in the same request. The payload exceeds the default DMA threshold
 * once the GCM template prepends its mask block.
 */
static int __init check_gcm(u8 *buf)
{
	static const u8 key[] = "\xfe\xff\xe9\x92\x86\x65\x73\x1c\x6d\x6a\x8f\x94\x67\x30\x83\x08";
	static const u8 nonce[] = "\xca\xfe\xba\xbe\xfa\xce\xdb\xad\xde\xca\xf8\x88";
	static const u8 aad[] = "\xfe\xed\xfa\xce\xde\xad\xbe\xef\xfe\xed"
				"\xfa\xce\xde\xad\xbe\xef\xab\xad\xda\xd2";
	static const u8 plaintext[] =
		"\xd9\x31\x32\x25\xf8\x84\x06\xe5\xa5\x59\x09\xc5\xaf\xf5\x26\x9a"
		"\x86\xa7\xa9\x53\x15\x34\xf7\xda\x2e\x4c\x30\x3d\x8a\x31\x8a\x72"
		"\x1c\x3c\x0c\x95\x95\x68\x09\x53\x2f\xcf\x0e\x24\x49\xa6\xb5\x25"
		"\xb1\x6a\xed\xf5\xaa\x0d\xe6\x57\xba\x63\x7b\x39";
	static const u8 ciphertext[] =
		"\x42\x83\x1e\xc2\x21\x77\x74\x24\x4b\x72\x21\xb7\x84\xd0\xd4\x9c"
		"\xe3\xaa\x21\x2f\x2c\x02\xa4\xe0\x35\xc1\x7e\x23\x29\xac\xa1\x2e"
		"\x21\xd5\x14\xb2\x54\x66\x93\x1c\x7d\x8f\x6a\x5a\xac\x84\xaa\x05"
		"\x1b\xa3\x0b\x39\x6a\x0a\xac\x97\x3d\x58\xe0\x91"
		"\x5b\xc9\x4f\xbc\x32\x21\xa5\xdb\x94\xfa\xe9\x5a\xe7\x12\x1a\x47";
	const unsigned int assoc = sizeof(aad) - 1;
	const unsigned int len = sizeof(plaintext) - 1;
	struct aead_request *req;
	struct crypto_aead *tfm;
	struct scatterlist sg;
	u8 iv[sizeof(nonce) - 1];
	int err;

	tfm = crypto_alloc_aead("gcm(onekvm)", 0, CRYPTO_ALG_ASYNC);
	if (IS_ERR(tfm))
		return PTR_ERR(tfm);
	if (strcmp(crypto_aead_driver_name(tfm),
		   "gcm_base(ctr-sg2002-tls,ghash-sg2002-cryptodma)")) {
		pr_err("Unexpected GCM provider %s\n", crypto_aead_driver_name(tfm));
		err = -ENODEV;
		goto out;
	}
	err = crypto_aead_setkey(tfm, key, sizeof(key) - 1);
	if (!err)
		err = crypto_aead_setauthsize(tfm, 16);
	if (err)
		goto out;
	req = aead_request_alloc(tfm, GFP_KERNEL);
	if (!req) {
		err = -ENOMEM;
		goto out;
	}
	memcpy(buf, aad, assoc);
	memcpy(buf + assoc, plaintext, len);
	sg_init_one(&sg, buf, assoc + sizeof(ciphertext) - 1);
	aead_request_set_callback(req, CRYPTO_TFM_REQ_MAY_SLEEP, NULL, NULL);
	aead_request_set_ad(req, assoc);
	memcpy(iv, nonce, sizeof(iv));
	aead_request_set_crypt(req, &sg, &sg, len, iv);
	err = crypto_aead_encrypt(req);
	if (!err && (memcmp(buf, aad, assoc) ||
		     memcmp(buf + assoc, ciphertext, sizeof(ciphertext) - 1)))
		err = -EBADMSG;
	if (!err) {
		memcpy(iv, nonce, sizeof(iv));
		aead_request_set_crypt(req, &sg, &sg, len + 16, iv);
		err = crypto_aead_decrypt(req);
	}
	if (!err && (memcmp(buf, aad, assoc) || memcmp(buf + assoc, plaintext, len)))
		err = -EBADMSG;
	if (!err) {
		/* The same public test vector with an invalid authentication tag. */
		memcpy(buf + assoc, ciphertext, sizeof(ciphertext) - 1);
		buf[assoc + len] ^= 1;
		memcpy(iv, nonce, sizeof(iv));
		err = crypto_aead_decrypt(req);
		if (err == -EBADMSG)
			err = 0;
		else if (!err)
			err = -EBADMSG;
	}
	if (!err)
		pr_info("GCM known answer and tag rejection passed using %s\n",
			crypto_aead_driver_name(tfm));
	aead_request_free(req);
out:
	crypto_free_aead(tfm);
	return err;
}

static int __init sg2002_ktls_test_init(void)
{
	u8 *data = kmalloc(MAX_LEN + 32, GFP_KERNEL);
	u8 *out = kmalloc(MAX_LEN + 32, GFP_KERNEL);
	u8 *expected = kmalloc(MAX_LEN, GFP_KERNEL);
	int err = -ENOMEM;

	if (data && out && expected) {
		get_random_bytes(data, MAX_LEN + 32);
		err = check_ghash(data);
		if (!err)
			err = check_ctr(data, out, expected);
		if (!err)
			err = check_gcm(out);
	}
	kfree_sensitive(expected);
	kfree_sensitive(out);
	kfree_sensitive(data);
	if (err)
		pr_err("self-test failed: %d\n", err);
	return err;
}

static void __exit sg2002_ktls_test_exit(void)
{
}

module_init(sg2002_ktls_test_init);
module_exit(sg2002_ktls_test_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("On-demand SG2002 kTLS Crypto API interoperability checks");
