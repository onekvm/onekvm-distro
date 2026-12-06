# VirGL and LLVM-free softpipe cover the emulated GPU and software rendering.
PACKAGECONFIG:remove:class-target:onekvm-qemux86-64 = "amd intel nouveau svga libclc gallium-llvm video-codecs"
