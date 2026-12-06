# The simulated host only needs the encoder library, not ffmpeg input.
PACKAGECONFIG:remove:qemux86-64 = "ffmpeg"
