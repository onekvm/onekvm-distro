// SPDX-License-Identifier: GPL-2.0-only
#include <linux/atomic.h>
#include <linux/bitops.h>
#include <linux/fs.h>
#include <linux/gpio.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/gpio/machine.h>
#include <linux/io.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/compiler.h>
#include <asm/processor.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/uaccess.h>
#include <linux/version.h>

#include "onekvm_oled_ipc.h"

static void __iomem *shm_iomem;
static struct onekvm_oled_shm *shm;
static struct gpio_desc *oled_pins[3];
static DEFINE_MUTEX(oled_lock);
static u32 next_seq = 1;
static u8 last_frame[ONEKVM_OLED_MAX_FRAME];
static size_t last_frame_len;
static bool have_last_frame;

static const char *variant_name(uint32_t variant)
{
	switch (variant) {
	case ONEKVM_OLED_VARIANT_PCIE:
		return "pcie";
	case ONEKVM_OLED_VARIANT_CUBE_GPIO:
		return "cube-gpio";
	case ONEKVM_OLED_VARIANT_CUBE_I2C1:
		return "cube-i2c1";
	default:
		return "none";
	}
}

static int match_gpioa(struct gpio_chip *chip, void *data)
{
	return chip->label && !strcmp(chip->label, data);
}

static void claim_oled_gpios(void)
{
	static const unsigned int offsets[] = {
		ONEKVM_OLED_GPIOA_SCL_BIT,
		ONEKVM_OLED_GPIOA_EN_BIT,
		ONEKVM_OLED_GPIOA_SDA_BIT,
	};
	struct gpio_chip *chip;
#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 13, 0)
	struct gpio_device *gdev;
#endif
	int i;

	if (!(readl(&shm->flags) & ONEKVM_OLED_FLAG_GPIO_OWNED))
		return;
	if (oled_pins[0])
		return;

#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 13, 0)
	gdev = gpio_device_find_by_label("3020000.gpio");
	chip = gdev ? gpio_device_get_chip(gdev) : NULL;
#else
	chip = gpiochip_find("3020000.gpio", match_gpioa);
#endif
	if (!chip) {
		pr_warn("onekvm-oled: GPIOA chip not found\n");
	#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 13, 0)
		gpio_device_put(gdev);
	#endif
		return;
	}
	for (i = 0; i < 3; i++) {
		oled_pins[i] = gpiochip_request_own_desc(chip, offsets[i],
							 "onekvm-oled-rtos",
							 GPIO_ACTIVE_HIGH, 0);
		if (IS_ERR(oled_pins[i])) {
			pr_warn("onekvm-oled: hog offset %u failed: %ld\n",
				offsets[i], PTR_ERR(oled_pins[i]));
			oled_pins[i] = NULL;
		}
	}
#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 13, 0)
	gpio_device_put(gdev);
#endif
}

static void shm_lock(void)
{
	unsigned int spins = 100000;

	while (spins-- && readl(&shm->lock) != 0)
		cpu_relax();
	writel(ONEKVM_OLED_LOCK_LINUX, &shm->lock);
}

static void shm_unlock(void)
{
	writel(0, &shm->lock);
}

static void post_cmd(u32 cmd, const u8 *frame, size_t len)
{
	u32 seq;

	mutex_lock(&oled_lock);
	if (cmd == ONEKVM_OLED_CMD_FRAME && frame && have_last_frame &&
	    len == last_frame_len && !memcmp(last_frame, frame, len)) {
		mutex_unlock(&oled_lock);
		return;
	}
	shm_lock();
	if (frame && len) {
		if (len > ONEKVM_OLED_MAX_FRAME)
			len = ONEKVM_OLED_MAX_FRAME;
		memcpy_toio(shm->frame, frame, len);
		if (len < ONEKVM_OLED_MAX_FRAME)
			memset_io(shm->frame + len, 0,
				  ONEKVM_OLED_MAX_FRAME - len);
	}
	writel(cmd, &shm->cmd);
	seq = next_seq++;
	if (seq == 0)
		seq = next_seq++;
	wmb();
	writel(seq, &shm->seq);
	if (cmd == ONEKVM_OLED_CMD_FRAME && frame && len) {
		memcpy(last_frame, frame, len);
		if (len < ONEKVM_OLED_MAX_FRAME)
			memset(last_frame + len, 0,
			       ONEKVM_OLED_MAX_FRAME - len);
		last_frame_len = len;
		have_last_frame = true;
	} else {
		have_last_frame = false;
	}
	shm_unlock();
	mutex_unlock(&oled_lock);
}

static ssize_t onekvm_oled_write(struct file *file, const char __user *buf,
				 size_t count, loff_t *ppos)
{
	uint8_t frame[ONEKVM_OLED_MAX_FRAME];

	(void)file;
	(void)ppos;
	if (!shm || readl(&shm->variant) == ONEKVM_OLED_VARIANT_NONE)
		return -ENODEV;
	if (count == 0 || count > ONEKVM_OLED_MAX_FRAME)
		return -EINVAL;
	if (copy_from_user(frame, buf, count))
		return -EFAULT;
	post_cmd(ONEKVM_OLED_CMD_FRAME, frame, count);
	return (ssize_t)count;
}

static long onekvm_oled_ioctl(struct file *file, unsigned int cmd,
			      unsigned long arg)
{
	(void)file;
	(void)arg;
	if (!shm)
		return -ENODEV;
	switch (cmd) {
	case _IO('O', ONEKVM_OLED_CMD_BOOT):
		post_cmd(ONEKVM_OLED_CMD_BOOT, NULL, 0);
		return 0;
	case _IO('O', ONEKVM_OLED_CMD_INSTALL):
		post_cmd(ONEKVM_OLED_CMD_INSTALL, NULL, 0);
		return 0;
	case _IO('O', ONEKVM_OLED_CMD_RECOVERY):
		post_cmd(ONEKVM_OLED_CMD_RECOVERY, NULL, 0);
		return 0;
	case _IO('O', ONEKVM_OLED_CMD_OFF):
		post_cmd(ONEKVM_OLED_CMD_OFF, NULL, 0);
		return 0;
	default:
		return -ENOTTY;
	}
}

static ssize_t variant_show(struct device *dev, struct device_attribute *attr,
			    char *buf)
{
	(void)dev;
	(void)attr;
	if (!shm)
		return sprintf(buf, "none\n");
	return sprintf(buf, "%s\n", variant_name(readl(&shm->variant)));
}
static DEVICE_ATTR_RO(variant);

static struct attribute *onekvm_oled_attrs[] = {
	&dev_attr_variant.attr,
	NULL,
};
ATTRIBUTE_GROUPS(onekvm_oled);

static const struct file_operations onekvm_oled_fops = {
	.owner = THIS_MODULE,
	.write = onekvm_oled_write,
	.unlocked_ioctl = onekvm_oled_ioctl,
};

static struct miscdevice onekvm_oled_misc = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "onekvm-oled",
	.fops = &onekvm_oled_fops,
	.groups = onekvm_oled_groups,
};

static int __init onekvm_oled_init(void)
{
	int ret;

	shm_iomem = ioremap(ONEKVM_OLED_SHM_PHYS, ONEKVM_OLED_SHM_SIZE);
	if (!shm_iomem)
		return -ENOMEM;
	shm = shm_iomem;
	if (readl(&shm->magic) != ONEKVM_OLED_SHM_MAGIC) {
		pr_info("onekvm-oled: C906L firmware not present\n");
		iounmap(shm_iomem);
		shm_iomem = NULL;
		shm = NULL;
		return 0;
	}
	claim_oled_gpios();
	ret = misc_register(&onekvm_oled_misc);
	if (ret) {
		iounmap(shm_iomem);
		return ret;
	}
	pr_info("onekvm-oled: variant=%s flags=%x\n",
		variant_name(readl(&shm->variant)), readl(&shm->flags));
	return 0;
}

static void __exit onekvm_oled_exit(void)
{
	int i;

	if (onekvm_oled_misc.this_device)
		misc_deregister(&onekvm_oled_misc);
	for (i = 0; i < 3; i++) {
		if (oled_pins[i])
			gpiochip_free_own_desc(oled_pins[i]);
	}
	if (shm_iomem)
		iounmap(shm_iomem);
}

module_init(onekvm_oled_init);
module_exit(onekvm_oled_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("OneKVM RTOS OLED front-end");
