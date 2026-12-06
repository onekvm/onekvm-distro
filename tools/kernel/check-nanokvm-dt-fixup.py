#!/usr/bin/env python3
"""Host regression check; the kernel and DTB must already be built by Make."""
from pathlib import Path
import argparse, ctypes, json, struct, subprocess, tempfile
parser=argparse.ArgumentParser(description="Exercise the real early NanoKVM FDT fixup against a built DTB")
parser.add_argument('--kernel-source',type=Path,required=True)
parser.add_argument('--dtb',type=Path,required=True)
parser.add_argument('--libfdt-prefix',type=Path,required=True)
parser.add_argument('--output-json',type=Path)
args=parser.parse_args()
tmp=tempfile.TemporaryDirectory(prefix='nanokvm-dt-test-')
T=Path(tmp.name)
N=args.libfdt_prefix.resolve()
S=args.kernel_source.resolve()
source=(S/'arch/riscv/kernel/setup.c').read_text()
start=source.index('#define ONEKVM_OLED_SHM_PHYS')
end=source.index('\n/*',source.index('return true;',source.index('Alpha C906L variant')))
code=source[start:end]
shim='''#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <libfdt.h>
#define __init
#define __iomem
#define pr_info(...) ((void)0)
#define pr_warn(...) ((void)0)
typedef uint32_t u32;
struct property { const char *name; void *value; int length; };
static void *initial_boot_params;
static uint32_t marker[8];
static void *early_ioremap(unsigned long p, unsigned long n) { return marker; }
static void early_iounmap(void *p, unsigned long n) {}
static uint32_t readl(void *p) { return *(uint32_t *)p; }
'''
bridge='''int run_fixup(void *dt, uint32_t magic, uint32_t variant, uint32_t flags) {
 memset(marker, 0, sizeof(marker)); marker[0]=magic; marker[4]=variant; marker[7]=flags;
 initial_boot_params=dt; return onekvm_nanokvm_dt_fixup();
}
'''
(T/'dt-fixup-test.c').write_text(shim+code+bridge)
subprocess.run(['cc','-shared','-fPIC','-I'+str(N/'include'),str(T/'dt-fixup-test.c'),str(N/'lib/libfdt.a'),'-o',str(T/'dt-fixup-test.so')],check=True)
lib=ctypes.CDLL(str(T/'dt-fixup-test.so'));lib.run_fixup.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_uint32]
lib.fdt_path_offset.argtypes=[ctypes.c_void_p,ctypes.c_char_p];lib.fdt_getprop.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_char_p,ctypes.POINTER(ctypes.c_int)];lib.fdt_getprop.restype=ctypes.c_void_p
base=args.dtb.read_bytes()
def prop(dt,node,name):
 off=lib.fdt_path_offset(dt,node.encode());assert off>=0,node
 n=ctypes.c_int();p=lib.fdt_getprop(dt,off,name.encode(),ctypes.byref(n))
 return ctypes.string_at(p,n.value) if p else None
dt=ctypes.create_string_buffer(base,len(base))
for node,address,size in [('/pinctrl@30010d0',0x030010d0,0x18),('/pinctrl@300104c',0x0300104c,4)]:
 assert prop(dt,node,'compatible')==b'pinctrl-single\0'
 assert prop(dt,node,'pinctrl-single,function-mask')==struct.pack('>I',7)
 assert prop(dt,node,'reg')==struct.pack('>4I',0,address,0,size)
assert prop(dt,'/pinctrl@30010d0/wifi-sdio-pins','pinctrl-single,pins')==struct.pack('>12I',0,0,4,0,8,0,12,0,16,0,20,0)
assert prop(dt,'/pinctrl@300104c/wifi-reset-pin','pinctrl-single,pins')==struct.pack('>2I',0,3)
assert prop(dt,'/wifi-pwrseq','reset-gpios')[-8:]==struct.pack('>2I',26,1)
results=[]
for label,magic,variant,flags,expected,changed in [('pcie',0x44454c4f,1,3,'okay',True),('beta',0x44454c4f,2,3,'disabled',False),('alpha',0x44454c4f,3,2,'disabled',True),('lite',0x44454c4f,0,0,'disabled',False),('unknown',0x44454c4f,99,2,'disabled',False),('not-ready',0x44454c4f,1,0,'disabled',False),('bad-marker',0,1,3,'disabled',False)]:
 dt=ctypes.create_string_buffer(base,len(base));ret=lib.run_fixup(dt,magic,variant,flags);assert bool(ret)==changed,(label,ret)
 status=prop(dt,'/wifi-sd@4320000','status').split(b'\0')[0].decode();power=prop(dt,'/wifi-pwrseq','status').split(b'\0')[0].decode();assert status==power==expected,(label,status,power)
 assert prop(dt,'/wifi-sd@4320000','status').rstrip(b'\0')==expected.encode()
 assert prop(dt,'/wifi-pwrseq','status').rstrip(b'\0')==expected.encode()
 assert prop(dt,'/wifi-sd@4320000','non-removable') is None
 assert prop(dt,'/wifi-sd@4320000','broken-cd')==b''
 if label=='alpha':
  assert prop(dt,'/i2c5@gpio','status')==b'fail\0'
  assert prop(dt,'/i2c@04010000','status')==b'fail\0'
  assert prop(dt,'/clock-controller','onekvm,rtos-i2c1')==b'\0\0\0\1'
 else:assert prop(dt,'/clock-controller','onekvm,rtos-i2c1')==b'\0\0\0\0'
 results.append({'variant':label,'sdio':status,'pwrseq':power,'passed':True})
if args.output_json: args.output_json.write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results))
tmp.cleanup()
